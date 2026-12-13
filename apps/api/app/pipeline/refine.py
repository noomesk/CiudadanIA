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
from app.schemas.caso import Caso
from app.schemas.models import Door, Extraction, RouteDecision, Source

log = logging.getLogger(__name__)
_ERRORS = (psycopg.Error, PoolTimeout, httpx.HTTPError, KeyError, ValueError)
_tasks: set[asyncio.Task] = set()


def enabled() -> bool:
    s = get_settings()
    return bool(s.db_backend == "postgres" and s.database_url and s.voyage_api_key)


def verified(p: Procedure) -> bool:
    if p.caso is not None:  # ya pasó la verificación de enrich al guardarse
        return is_official(p.url)
    return bool(p.entidad and p.nombre and p.orden == "NACIONAL" and p.estado == "PUBLICADO" and is_official(p.url))


def embed(text: str, kind: str, timeout: float) -> str:
    return postgres.vector_literal(VoyageEmbeddings().embed([text], kind, timeout=timeout)[0])


def from_case(case_id: str, version: int, caso: Caso) -> Procedure:
    """Un caso enriquecido se presenta como un trámite para que Jev confirme si sirve."""
    first = caso.autoridades[0]
    caso = caso.model_copy(update={"id_caso": case_id, "version": version})
    return Procedure(id=case_id, nombre=caso.tema, entidad=first.nombre, url=first.evidencia_url, caso=caso,
                     proposito=" ".join(filter(None, [first.para_que_sirve, caso.criterio_remision]))[:500])


def _row(row: dict) -> Procedure | None:
    try:
        sim = float(row["sim"]) if row.get("sim") is not None else None
        if str(row["id"]).startswith("caso:"):
            return from_case(row["id"], row["version"], Caso(**row["datos"])).model_copy(update={"similitud": sim})
        return Procedure(**{**row["datos"], "similitud": sim})
    except (ValueError, TypeError, IndexError) as exc:
        log.warning("Entrada %s ilegible: %s", row.get("id"), type(exc).__name__)
        return None


def _find(query: str) -> list[Procedure]:
    return [p for row in postgres.similar_cases(embed(query, "query", 2)) if (p := _row(row))]


def _save(p: Procedure) -> None:
    postgres.save_case(f"suit:{p.id}", p.model_dump_json(exclude={"caso"}), "croma:suit/procedures-search",
                       embed(f"{p.nombre}\n{p.proposito}", "document", 10))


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


def apply_case(decision: RouteDecision, caso: Caso) -> RouteDecision:
    """Un caso enriquecido: sus autoridades verificadas son las puertas y sus normas, las de SIDN."""
    first, rest = caso.autoridades[0], caso.autoridades[1:]
    # Solo lo comprobado por código. El criterio de remisión y los requisitos los redactó el modelo:
    # quedan guardados para la curaduría (spec 06), no se muestran.
    notas = [f"{_readable(a.nombre)}: {a.para_que_sirve}" for a in caso.autoridades]
    return decision.model_copy(update={
        "submateria": caso.tema, "rama": caso.rama or "Trámite oficial", "certeza": "media",
        "primera_puerta": [Door(codigo="CASO", nombre=_readable(first.nombre))],
        "otras_puertas": [Door(codigo="CASO", nombre=_readable(a.nombre)) for a in rest] + decision.primera_puerta + decision.otras_puertas,
        "normas": [a.norma_aplicable for a in caso.autoridades if a.norma_aplicable],
        "notas": notas, "remitir_a_persona": None,
        "estado_validacion": f"verificado_auto (fuentes oficiales vía Croma, versión {caso.version})",
        "reglas_aplicadas": ["caso_enriquecido"],
        "tramite": Source(titulo=f"Entrada verificada · {caso.tema}", ref=f"casos_verificados {caso.id_caso} v{caso.version}",
                          url=first.evidencia_url),
    })


def apply(decision: RouteDecision, case: Procedure | None) -> RouteDecision:
    """Fuera de la taxonomía, la puerta es la entidad dueña del trámite oficial."""
    if case is None or decision.submateria_id != "FUERA_DE_ALCANCE":
        return decision
    if case.caso is not None:
        return apply_case(decision, case.caso)
    return decision.model_copy(update={
        "submateria": case.nombre.rstrip(". "), "rama": "Trámite oficial", "certeza": "media",
        "primera_puerta": [Door(codigo="SUIT", nombre=_readable(case.entidad))],
        "otras_puertas": decision.primera_puerta + decision.otras_puertas,
        "remitir_a_persona": None, "estado_validacion": "verificado_auto (registro oficial SUIT)",
        "reglas_aplicadas": ["entrada_verificada_suit"],
    })
