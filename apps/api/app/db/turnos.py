"""Preguntas y respuestas redactadas en Postgres (tabla turnos, 7 días) para revisar la calidad en /monitor.

Solo texto ya pasado por anonymize.scrub. Se borra todo lo que tenga más de RETENCION_DIAS al arrancar y
cada hora. Si Postgres no responde no pasa nada: la persona ya tiene su respuesta.
"""
from __future__ import annotations

import asyncio
import logging

import psycopg
from psycopg_pool import PoolTimeout

from app.config import get_settings
from app.observability.anonymize import scrub, scrub_keeping

log = logging.getLogger(__name__)
RETENCION_DIAS = 7
_tasks: set[asyncio.Task] = set()
_ERRORS = (psycopg.Error, PoolTimeout, OSError)


def enabled() -> bool:
    s = get_settings()
    return s.db_backend == "postgres" and bool(s.database_url)


def _insert(row: dict) -> None:
    from app.db.postgres import get_pool

    cols = ("sesion", "via", "submateria_id", "certeza", "tipo", "puertas", "pregunta", "respuesta", "ms")
    with get_pool().connection() as conn:
        conn.execute(f"insert into turnos ({', '.join(cols)}) values ({', '.join(['%s'] * len(cols))})",
                     tuple(row[c] for c in cols))


def row(sesion: str, via: str, card, pregunta: str, respuesta: str, ms: int) -> dict:
    return {
        "sesion": sesion, "via": via if via in ("texto", "nota_voz", "voz_tiempo_real") else "texto",
        "submateria_id": (card.submateria_id if card else "")[:40], "certeza": (card.certeza if card else "")[:10],
        "tipo": (card.tipo if card else "")[:30], "puertas": [d.codigo for d in card.primera_puerta] if card else [],
        "pregunta": scrub(pregunta)[:4000],
        "respuesta": (scrub_keeping(respuesta, card.model_dump_json()) if card else scrub(respuesta))[:8000], "ms": ms,
    }


def save_in_background(data: dict) -> None:
    if not enabled():
        return

    async def save() -> None:
        try:
            await asyncio.to_thread(_insert, data)
        except _ERRORS as exc:
            log.warning("Turno no guardado: %s", type(exc).__name__)

    task = asyncio.create_task(save())
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


def purge() -> int:
    from app.db.postgres import get_pool

    with get_pool().connection() as conn:
        n = conn.execute("delete from turnos where creado < now() - make_interval(days => %s)",
                         (RETENCION_DIAS,)).rowcount
        n += conn.execute("delete from regresion_prompts where creado < now() - make_interval(days => %s)",
                          (RETENCION_DIAS,)).rowcount
        return n


async def purge_every_hour() -> None:
    while True:
        try:
            if n := await asyncio.to_thread(purge):
                log.info("turnos borrados por antigüedad: %d", n)
        except _ERRORS as exc:
            log.warning("No se pudieron borrar turnos viejos: %s", type(exc).__name__)
        await asyncio.sleep(3600)


def recent(limit: int = 30) -> list[dict]:
    from app.db.postgres import get_pool

    with get_pool().connection() as conn:
        return conn.execute(
            "select creado, via, submateria_id, certeza, tipo, puertas, pregunta, respuesta, ms "
            "from turnos order by creado desc limit %s", (max(1, min(limit, 100)),)).fetchall()
