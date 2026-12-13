"""Ciclo de refinamiento (specs 03 R4 y 05 R4).

Si la taxonomía no cubre el problema: primero se buscan entradas ya verificadas; si no hay, Croma consulta
el registro oficial de trámites (SUIT) y lo que pase la verificación queda guardado para la próxima persona.
La verificación es código, no el LLM: enlace https de gov.co, trámite publicado y entidad nacional con nombre.
Nunca se guarda nada de lo que contó la persona, solo la ficha pública del trámite.
"""
from __future__ import annotations

import asyncio
import logging

import httpx
import psycopg
from psycopg_pool import PoolTimeout

from app.config import get_settings
from app.db import postgres
from app.integrations.croma import Procedure, is_official
from app.observability import usage
from app.rag.embeddings import VoyageEmbeddings
from app.schemas.models import Door, Extraction, RouteDecision

log = logging.getLogger(__name__)
_ERRORS = (psycopg.Error, PoolTimeout, httpx.HTTPError, KeyError, ValueError)
_tasks: set[asyncio.Task] = set()


def enabled() -> bool:
    s = get_settings()
    return bool(s.db_backend == "postgres" and s.database_url and s.voyage_api_key)


def verified(p: Procedure) -> bool:
    return bool(p.entidad and p.nombre and p.orden == "NACIONAL" and p.estado == "PUBLICADO" and is_official(p.url))


def _embed(text: str, kind: str, timeout: float) -> str:
    return postgres.vector_literal(VoyageEmbeddings().embed([text], kind, timeout=timeout)[0])


def _find(query: str) -> list[Procedure]:
    return [Procedure(**d) for d in postgres.similar_cases(_embed(query, "query", 2))]


def _save(p: Procedure) -> None:
    postgres.save_case(f"suit:{p.id}", p.model_dump_json(), "croma:suit/procedures-search",
                       _embed(f"{p.nombre}\n{p.proposito}", "document", 10))


async def find(ext: Extraction) -> list[Procedure]:
    """Entradas guardadas parecidas. Que sirvan de verdad lo decide Jev después."""
    if not enabled() or not ext.hechos:
        return []
    try:
        found = await asyncio.to_thread(_find, " ".join([ext.busqueda, *ext.hechos]))
    except _ERRORS as exc:
        log.warning("Entradas verificadas no disponibles: %s", type(exc).__name__)
        usage.fallback("postgres")
        return []
    usage.ok("postgres")
    return found


async def _save_quietly(p: Procedure) -> None:
    try:
        await asyncio.to_thread(_save, p)
    except _ERRORS as exc:
        log.warning("No se guardó la entrada verificada: %s", type(exc).__name__)


def save_in_background(p: Procedure) -> None:
    """Fuera del tiempo de respuesta."""
    if enabled() and verified(p):
        task = asyncio.create_task(_save_quietly(p))
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)


def _readable(name: str) -> str:
    """SUIT escribe las entidades en mayúsculas sostenidas, difíciles de leer."""
    small = {"de", "del", "la", "las", "los", "el", "y", "e", "para", "en"}
    return " ".join(w if w in small else w.capitalize() for w in name.lower().split()) if name.isupper() and " " in name else name


def apply(decision: RouteDecision, case: Procedure | None) -> RouteDecision:
    """Fuera de la taxonomía, la puerta es la entidad dueña del trámite oficial."""
    if case is None or decision.submateria_id != "FUERA_DE_ALCANCE":
        return decision
    return decision.model_copy(update={
        "submateria": case.nombre.rstrip(". "), "rama": "Trámite oficial", "certeza": "media",
        "primera_puerta": [Door(codigo="SUIT", nombre=_readable(case.entidad))],
        "otras_puertas": decision.primera_puerta + decision.otras_puertas,
        "remitir_a_persona": None, "estado_validacion": "verificado_auto (registro oficial SUIT)",
        "reglas_aplicadas": ["entrada_verificada_suit"],
    })
