"""Curaduría automática (spec 06): cada turno se revisa después de responder, sin personas en el medio.

1. Revisión por código (siempre, gratis): dato personal que quedó en la respuesta, o una frase con una
   norma o un teléfono que la tarjeta no respalda. Si encuentra algo grave, no se llama al modelo.
2. Revisión con Sonnet (muestreo: todas las respuestas `nueva_verificada` y `mas_cercano`, y una parte de
   las `coincidencia`), con el checklist de app/llm/prompts/curaduria.md.
3. Acciones con los hallazgos graves:
   - de fuente sobre una entrada automática de la base (`casos_verificados`, verificado_auto): se retira
     y, si era un caso enriquecido, se vuelve a buscar en fuentes oficiales (spec 05);
   - de fuente sobre la taxonomía del equipo de Derecho: no se toca (es la fuente), queda para revisarla;
   - de redacción (juicio, asesoría, dato personal, lenguaje): el turno redactado va al set de regresión.
Los hallazgos medios y bajos solo se registran. Todo corre en segundo plano y nunca frena a la persona.
"""
from __future__ import annotations

import asyncio
import logging
import random
import re
import time
from datetime import UTC, datetime

import psycopg
from psycopg_pool import PoolTimeout

from app.config import get_settings
from app.llm.client import LLMClient, LLMError
from app.observability import meter
from app.observability import anonymize
from app.observability.anonymize import scrub
from app.pipeline import verify_log
from app.schemas.curaduria import FUENTE, REDACCION, Hallazgo
from app.schemas.models import RouteCard

log = logging.getLogger(__name__)
_SENTENCES = re.compile(r"(?<=[.!?])\s+|\n+")
_tasks: set[asyncio.Task] = set()
_ERRORS = (psycopg.Error, PoolTimeout, OSError)


def sampled(tipo: str, rate: float | None = None) -> bool:
    """Lo nuevo y lo aproximado se revisa siempre; lo que salió de la base, en muestra."""
    if tipo in ("nueva_verificada", "mas_cercano"):
        return True
    rate = get_settings().curaduria_muestreo if rate is None else rate
    return random.random() < rate


def personal_data(card: RouteCard, respuesta: str) -> bool:
    """Un correo, teléfono o número de documento que NO viene de la tarjeta (las sedes y los centros de
    conciliación tienen teléfonos y correos públicos), o un nombre presentado ("me llamo …")."""
    official = card.model_dump_json()
    digits = re.sub(r"\D", "", official)
    for rx in (anonymize.EMAIL, anonymize.PHONE, anonymize.ID):
        for m in rx.finditer(respuesta):
            value = m.group(0).rstrip(".,;:")
            if rx is anonymize.EMAIL:
                if value.lower() not in official.lower():
                    return True
            elif re.sub(r"\D", "", value) not in digits:
                return True
    return bool(anonymize.NAME.search(respuesta))


def by_code(card: RouteCard, respuesta: str) -> list[Hallazgo]:
    """Lo que el código comprueba sin opinar."""
    found: list[Hallazgo] = []
    if personal_data(card, respuesta):
        found.append(Hallazgo(tipo="pii", severidad="alta",
                              detalle="La respuesta contiene un correo, teléfono personal, cédula o nombre presentado."))
    bad = [s for s in _SENTENCES.split(respuesta) if s.strip() and not verify_log.verify_sentence(s, card)]
    if bad:
        found.append(Hallazgo(tipo="cita_invalida", severidad="alta",
                              detalle=f"{len(bad)} frase(s) con una norma o un teléfono que la tarjeta no respalda."))
    return found


def case_in_base(card: RouteCard, case_id: str | None) -> str | None:
    """El id en casos_verificados de la entrada automática que armó esta tarjeta, si la hubo."""
    if not case_id:
        return None
    return case_id if case_id.startswith(("caso:", "suit:")) else f"suit:{case_id}"


def _action(h: Hallazgo, base_id: str | None) -> str:
    if h.severidad != "alta":
        return "registrado"
    if h.tipo in FUENTE:
        return ("retirado_y_reenriquecido" if base_id.startswith("caso:") else "retirado") if base_id else "revisar_fuente"
    if h.tipo in REDACCION:
        return "regresion"
    return "registrado"


def _save(rows: list[dict], regression: dict | None, retire: str | None) -> None:
    from app.db.postgres import get_pool

    cols = ("sesion", "submateria_id", "tipo_respuesta", "caso_id", "origen", "tipo", "severidad", "detalle", "accion")
    with get_pool().connection() as conn, conn.transaction():
        for r in rows:
            conn.execute(f"insert into curaduria_hallazgos ({', '.join(cols)}) values ({', '.join(['%s'] * len(cols))})",
                         tuple(r[c] for c in cols))
        if regression:
            conn.execute("insert into regresion_prompts (submateria_id, tipo, detalle, pregunta, respuesta) "
                         "values (%(submateria_id)s, %(tipo)s, %(detalle)s, %(pregunta)s, %(respuesta)s)", regression)
        if retire:
            # El id se libera (sufijo con la hora) para que el nuevo enriquecimiento pueda guardar el tema otra vez.
            conn.execute("update casos_verificados set estado = 'retirado', "
                         "id = id || ':retirado:' || to_char(now(), 'YYYYMMDDHH24MISS') "
                         "where id = %s and estado = 'verificado_auto'", (retire,))


async def review(llm: LLMClient, card: RouteCard, relato: str, respuesta: str, sesion: str,
                 case_id: str | None = None, reenrich=None) -> list[dict]:
    """Revisa un turno y aplica las acciones. Devuelve las filas de hallazgos (sin datos personales)."""
    m, t0 = meter.start(), time.monotonic()
    found = by_code(card, respuesta)
    n_code = len(found)
    if not any(h.severidad == "alta" for h in found):
        turno = {"relato": scrub(relato), "tarjeta": card.model_dump(exclude={"aviso"}, exclude_none=True),
                 "respuesta": scrub(respuesta), "tipo": card.tipo}
        try:
            found += (await llm.review_turn(turno)).hallazgos
        except LLMError as exc:
            log.warning("Curaduría sin revisor: %s", exc)
    base_id = case_in_base(card, case_id)
    rows = [{"sesion": sesion, "submateria_id": card.submateria_id[:40], "tipo_respuesta": card.tipo, "caso_id": base_id,
             "origen": "codigo" if i < n_code else "revisor", "tipo": h.tipo, "severidad": h.severidad,
             "detalle": scrub(h.detalle)[:300], "accion": _action(h, base_id)} for i, h in enumerate(found)]
    retire = base_id if any(r["accion"].startswith("retirado") for r in rows) else None
    redaction = next((r for r in rows if r["accion"] == "regresion"), None)
    regression = {"submateria_id": card.submateria_id[:40], "tipo": redaction["tipo"], "detalle": redaction["detalle"],
                  "pregunta": scrub(relato)[:4000], "respuesta": scrub(respuesta)[:8000]} if redaction else None
    if rows and _enabled():
        try:
            await asyncio.to_thread(_save, rows, regression, retire)
        except _ERRORS as exc:
            log.warning("Hallazgos de curaduría no guardados: %s", type(exc).__name__)
            retire = None
    if retire and retire.startswith("caso:") and reenrich:
        reenrich()
    verify_log.log_event({
        "ts": datetime.now(UTC).isoformat(), "session_hash": sesion, "channel": "fondo", "mode": "curaduria",
        "llm_provider": getattr(llm, "name", ""), "submateria_id": card.submateria_id, "tipo": card.tipo,
        "resultado": max((r["severidad"] for r in rows), key=["baja", "media", "alta"].index, default="sin_hallazgos"),
        "error_code": "", "latency_ms": {"total": int((time.monotonic() - t0) * 1000)}, **m.fields(),
    })
    return rows


def _enabled() -> bool:
    s = get_settings()
    return s.db_backend == "postgres" and bool(s.database_url)


def in_background(llm: LLMClient, card: RouteCard, relato: str, respuesta: str, sesion: str,
                  case_id: str | None = None, reenrich=None) -> None:
    if not get_settings().curaduria or not sampled(card.tipo):
        return
    task = asyncio.create_task(review(llm, card, relato, respuesta, sesion, case_id, reenrich))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
