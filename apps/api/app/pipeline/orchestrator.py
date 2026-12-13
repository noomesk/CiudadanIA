"""Orquestador: encadena los 8 pasos y emite eventos del protocolo (SSE y WebSocket).

Orden de eventos: [clarifying_question] -> route_card -> token* -> done
(o route_card de emergencia -> token* -> done, o error -> done).
"""
from __future__ import annotations

import asyncio
import re
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone

from pydantic import BaseModel

from app.config import get_settings
from app.db.local_store import LocalStore, get_store
from app.llm.client import LLMClient, LLMError, get_llm
from app.observability.anonymize import hash_session
from app.integrations.croma import Procedure
from app.pipeline import clarify, compose, contrast, extract, locate, retrieve, route, triage, verify_log
from app.rag.retriever import Doc, Retriever, get_retriever
from app.rules.engine import default_rules, rescue
from app.schemas.models import Extraction, RouteCard, RouteDecision, Source
from app.schemas.ws import LLM_FAILURE_MESSAGE, ClarifyingQuestion, DoneMsg, ErrorMsg, RouteCardMsg, TokenMsg

_SENTENCE_END = re.compile(r"((?<=[.!?])[ \t]+|\n+)")


@dataclass
class PipelineInput:
    text: str
    codigo_dane: str | None = None
    lat: float | None = None
    lon: float | None = None
    answers: list[str] = field(default_factory=list)
    session_token: str | None = None
    channel: str = "sse"
    mode: str = "text"


@dataclass
class Deps:
    store: LocalStore
    llm: LLMClient
    retriever: Retriever

    @classmethod
    def default(cls) -> "Deps":
        return cls(store=get_store(), llm=get_llm(), retriever=get_retriever())


@dataclass
class Evidence:
    ext: Extraction  # con la confianza ya ajustada por Jev
    found: retrieve.Retrieved
    fit: float | None = None
    guides: list[Doc] = field(default_factory=list)
    procedures: list[Procedure] = field(default_factory=list)


async def gather_evidence(deps: Deps, ext: Extraction, relato: str) -> Evidence:
    """Busca guías (en un hilo: Voyage y Postgres son síncronos) y las contrasta con Jev.
    Si el tema no encaja, suma guías de LegalApp y trámites de SUIT confirmados."""
    ext = rescue(ext, relato)
    found = await asyncio.to_thread(retrieve.run, deps.retriever, deps.store, ext, relato, 6)
    fit = await contrast.check(ext, deps.store.submaterias.get(ext.submateria_id), found)
    ev = Evidence(ext=contrast.cap_confidence(ext, fit), found=found, fit=fit)
    if contrast.needs_official(ext, fit):
        docs = await asyncio.to_thread(retrieve.guides, deps.retriever, ext)
        ev.guides, ev.procedures = await contrast.official(ext, docs)
    return ev


def assemble_card(decision: RouteDecision, ev: Evidence, office) -> RouteCard:
    found, guides, procedures = ev.found, ev.guides, ev.procedures
    notas = decision.notas + [
        f"LegalApp (MinJusticia) tiene la guía «{d.title}». Autoridades que menciona: {d.autoridad}."
        for d in guides if d.autoridad] + [
        f"En el registro nacional de trámites (SUIT) aparece «{p.nombre}», de {p.entidad}. Puede servirle."
        for p in procedures]
    seen = {d.id for d in found.docs}
    found = replace(found, docs=found.docs + [d for d in guides if d.id not in seen])
    if decision.tramite:
        found.sources = [s for s in found.sources if s.ref != retrieve.SUIT_REF] + [decision.tramite]
    suit = [Source(titulo=f"Trámite oficial · {p.nombre} ({p.entidad})", ref=f"Croma/SUIT {p.id}", url=p.url)
            for p in procedures]
    return RouteCard(
        submateria_id=decision.submateria_id, submateria=decision.submateria, rama=decision.rama,
        certeza=decision.certeza, paso_previo=decision.paso_previo,
        conciliacion_previa=decision.conciliacion_previa, primera_puerta=decision.primera_puerta,
        otras_puertas=decision.otras_puertas, si_no_hay_acuerdo=decision.si_no_hay_acuerdo,
        que_llevar=decision.que_llevar or found.que_llevar, normas=decision.normas, notas=notas,
        requisito_previo=decision.requisito_previo, plazo=decision.plazo, abogado=decision.abogado,
        preguntas=decision.preguntas[:3],
        fuentes=found.all_sources() + suit + [Source(titulo="Reglas aplicadas: " + ", ".join(decision.reglas_aplicadas),
                                        ref="apps/api/app/rules/*.yaml")],
        sede=office, remitir_a_persona=decision.remitir_a_persona, estado_validacion=decision.estado_validacion,
    )


async def _stream_verified(chunks: AsyncIterator[str], card: RouteCard, stats: dict) -> AsyncIterator[str]:
    """Agrupa por frases y descarta las que citan normas o teléfonos que no están en la tarjeta."""
    buf = ""
    async for chunk in chunks:
        buf += chunk
        # split con grupo de captura conserva los separadores: [frase, sep, frase, sep, resto]
        parts = _SENTENCE_END.split(buf)
        if len(parts) < 3:
            continue
        buf = parts[-1]
        for i in range(0, len(parts) - 1, 2):
            sentence, sep = parts[i], parts[i + 1]
            if not sentence.strip() or verify_log.verify_sentence(sentence, card):
                yield sentence + sep
            else:
                stats["verify_dropped"] += 1
    if buf.strip():
        if verify_log.verify_sentence(buf, card):
            yield buf
        else:
            stats["verify_dropped"] += 1


async def run(inp: PipelineInput, deps: Deps | None = None) -> AsyncIterator[BaseModel]:
    deps = deps or Deps.default()
    s = get_settings()
    t0 = time.perf_counter()
    lat: dict[str, int] = {}

    def mark(step: str, start: float) -> float:
        now = time.perf_counter()
        lat[step] = int((now - start) * 1000)
        return now

    event: dict = {
        "ts": datetime.now(timezone.utc).isoformat(), "session_hash": hash_session(inp.session_token),
        "channel": inp.channel, "mode": inp.mode, "llm_provider": deps.llm.name,
        "has_location": inp.lat is not None or bool(inp.codigo_dane), "codigo_dane": inp.codigo_dane or "",
        "rules_version": default_rules().version, "verify_dropped": 0, "error_code": "",
    }
    stats = {"verify_dropped": 0}

    # 1 · Triage
    t = time.perf_counter()
    tri = triage.run(inp.text)
    t = mark("triage", t)
    event.update(triage_triggered=tri.triggered, triage_reasons=tri.reasons)
    if tri.triggered and s.triage_stops_flow:
        card = triage.emergency_card(deps.store, tri)
        if inp.codigo_dane or inp.lat is not None:
            dec = RouteDecision(submateria_id=card.submateria_id, submateria=card.submateria, rama=card.rama,
                                certeza="alta", paso_previo=None, conciliacion_previa="",
                                primera_puerta=card.primera_puerta, otras_puertas=card.otras_puertas,
                                si_no_hay_acuerdo=None, normas=card.normas, estado_validacion="")
            card.sede = locate.run(deps.store, dec, inp.codigo_dane, inp.lat, inp.lon)
        yield RouteCardMsg(card=card)
        yield TokenMsg(text=compose.template_text(card))
        event.update(submateria_id="EMERGENCIA", rama="Emergencia", certeza="alta", referred=True,
                     primary_doors=[d.codigo for d in card.primera_puerta], has_office=card.sede is not None,
                     clarify_count=0, rules_applied=["triage"])
        lat["total"] = int((time.perf_counter() - t0) * 1000)
        verify_log.log_event({**event, "latency_ms": lat})
        yield DoneMsg()
        return

    # 2 · Extracción (LLM rápido)
    try:
        ext = await extract.run(deps.llm, inp.text, inp.answers)
    except LLMError:
        yield ErrorMsg(code="llm_unavailable", message=LLM_FAILURE_MESSAGE, fallback="guided_mode")
        lat["total"] = int((time.perf_counter() - t0) * 1000)
        verify_log.log_event({**event, "error_code": "llm_unavailable", "latency_ms": lat})
        yield DoneMsg()
        return
    t = mark("extract", t)

    # 4 · Fuentes y contraste con Jev y Croma
    ev = await gather_evidence(deps, ext, inp.text)
    ext = ev.ext
    event.update(jev_fit=ev.fit, procedures_count=len(ev.procedures))
    t = mark("evidence", t)

    # 5 · Ruta (motor determinista) — va antes de clarify porque la certeza sale del motor
    decision = route.run(deps.store, ext, inp.text)
    t = mark("route", t)

    # 3 · Aclaración
    has_loc = inp.lat is not None or bool(inp.codigo_dane)
    questions = [] if inp.answers else clarify.run(ext, decision, s.clarify_confidence_threshold, has_loc)
    t = mark("clarify", t)
    if questions:
        yield ClarifyingQuestion(questions=questions)

    # 6 · Sede
    office = locate.run(deps.store, decision, inp.codigo_dane, inp.lat, inp.lon)
    t = mark("locate", t)

    card = assemble_card(decision, ev, office)
    yield RouteCardMsg(card=card)

    # 7 · Redacción + 8 · verificación por frase
    async for piece in _stream_verified(compose.run(deps.llm, card, inp.text), card, stats):
        yield TokenMsg(text=piece)
    mark("compose", t)

    event.update(
        submateria_id=card.submateria_id, rama=card.rama, certeza=card.certeza,
        primary_doors=[d.codigo for d in card.primera_puerta], referred=card.remitir_a_persona is not None,
        clarify_count=len(questions), has_office=office is not None, rules_applied=decision.reglas_aplicadas,
        verify_dropped=stats["verify_dropped"],
    )
    lat["total"] = int((time.perf_counter() - t0) * 1000)
    verify_log.log_event({**event, "latency_ms": lat})
    yield DoneMsg()
