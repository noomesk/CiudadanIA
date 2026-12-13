"""Orquestador: encadena los 8 pasos y emite eventos del protocolo (SSE y WebSocket).

Orden de eventos: status* -> [clarifying_question] -> route_card -> token* -> done
(o route_card de emergencia -> token* -> done, o error -> done).
"""
from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone

from pydantic import BaseModel

from app.config import get_settings
from app.db import directorio, entities, turnos
from app.db.local_store import LocalStore, get_store
from app.llm.client import LLMClient, LLMError, get_llm
from app.observability import campos, meter, usage
from app.observability.anonymize import hash_session
from app.integrations import croma
from app.integrations.croma import Procedure
from app.llm import fuentes_mcp
from app.pipeline import (
    clarify, compose, contrast, curate, enrich, entiapp, etapa, extract, locate, photo, primer_nivel, refine, retrieve,
    route, triage, verify_log,
)
from app.rag.retriever import Doc, LexicalRetriever, Retriever, get_retriever
from app.rules.engine import default_rules, rescue
from app.schemas.models import Door, Extraction, Photo, RouteCard, RouteDecision, Source
from app.utils.habla import HABLAS, detect as detect_habla
from app.schemas.ws import (
    LLM_FAILURE_MESSAGE, ClarifyingQuestion, DoneMsg, ErrorMsg, RouteCardMsg, StatusMsg, TokenMsg,
)

_SENTENCE_END = re.compile(r"((?<=[.!?])[ \t]+|\n+)")


log = logging.getLogger(__name__)

# Textos neutros de espera (spec 03 R7)
RECEIVED = StatusMsg(stage="recibido", text="Con mucho gusto. Ya estoy revisando su caso.")
READING = StatusMsg(stage="leyendo_foto", text="Estoy mirando el documento para entender de qué se trata.")
SEARCHING = StatusMsg(stage="buscando", text="Estoy buscando en las rutas de justicia del Ministerio de Justicia.")
WRITING = StatusMsg(stage="redactando", text="Listo, ya casi. Le explico en palabras sencillas.")
WAITING = [StatusMsg(stage="consultando_fuentes", text=t) for t in (
    "Un momento, por favor. Lo estoy buscando en fuentes oficiales.",
    "Estoy confirmando que la información venga de fuentes oficiales.",
    "Sigo con su consulta. Ya casi tengo a dónde puede acudir.",
)]


@dataclass
class PipelineInput:
    text: str
    foto: Photo | None = None
    codigo_dane: str | None = None
    lat: float | None = None
    lon: float | None = None
    answers: list[str] = field(default_factory=list)
    hechos: list[str] = field(default_factory=list)  # datos del caso "clave=valor" que manda el front
    session_token: str | None = None
    channel: str = "sse"
    mode: str = "text"
    via: str = "texto"

    @property
    def voice(self) -> bool:
        """La persona escucha la respuesta: empieza con una frase inmediata y sigue corta."""
        return self.mode == "voice" or self.via != "texto"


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
    case: Procedure | None = None  # entrada verificada que responde un tema fuera de la taxonomía
    tipo: str = "coincidencia"


async def gather_evidence(deps: Deps, ext: Extraction, relato: str) -> Evidence:
    """Busca guías (en un hilo: Voyage y Postgres son síncronos) y las contrasta con Jev.
    Si el tema no encaja, suma guías de LegalApp y trámites de SUIT confirmados."""
    ext = rescue(ext, relato)
    found = await asyncio.to_thread(retrieve.run, deps.retriever, deps.store, ext, relato, 6)
    fit = await contrast.check(ext, deps.store.submaterias.get(ext.submateria_id), found)
    ev = Evidence(ext=contrast.cap_confidence(ext, fit), found=found, fit=fit)
    if contrast.needs_official(ext, fit):
        docs = await asyncio.to_thread(retrieve.guides, deps.retriever, ext)
        # Primero lo que ya se verificó antes; Croma solo si eso no alcanza.
        ev.guides, ev.procedures = await contrast.official(ext, docs, await refine.find(ext))
        if not ev.procedures and (fresh := await croma.search_procedures(ext.busqueda)):
            _, ev.procedures = await contrast.official(ext, [], fresh)
            for p in ev.procedures:
                refine.save_in_background(p)
            ev.tipo = "nueva_verificada"
        # La base crece: si ningún caso guardado respondió, se arma uno con fuentes oficiales para la próxima vez.
        if not any(p.caso for p in ev.procedures):
            enrich.in_background(ev.ext, deps.llm, deps.store, [p for p in ev.procedures if p.caso is None])
        if ext.submateria_id == "FUERA_DE_ALCANCE":
            # Un caso enriquecido (varias puertas, normas de SIDN) gana sobre una ficha suelta de SUIT.
            ev.case = next((p for p in sorted(ev.procedures, key=lambda p: p.caso is None) if refine.verified(p)), None)
        if ev.case is None:
            ev.tipo = "mas_cercano"
    if ext.submateria_id == "ASESORIA":
        ev.tipo = "coincidencia"  # pidió ayuda gratuita y eso es lo que se le muestra: no es "lo más parecido a su caso"
    return ev


async def _waiting(task: asyncio.Task, every_s: float, limit_s: float) -> AsyncIterator[StatusMsg]:
    """Emite mensajes distintos mientras `task` trabaja. Al pasar `limit_s` la cancela."""
    end, i = time.monotonic() + limit_s, 0
    try:
        while (left := end - time.monotonic()) > 0:
            if (await asyncio.wait({task}, timeout=min(every_s, left)))[0]:
                return
            if i < len(WAITING):
                yield WAITING[i]
                i += 1
    finally:
        if not task.done():
            task.cancel()


def assemble_card(decision: RouteDecision, ev: Evidence, office) -> RouteCard:
    found, guides, procedures = ev.found, ev.guides, ev.procedures
    notas = decision.notas + [
        f"LegalApp (MinJusticia) tiene la guía «{d.title}». Autoridades que menciona: {d.autoridad}."
        for d in guides if d.autoridad] + [
        f"En el registro nacional de trámites (SUIT) aparece «{p.nombre}», de {p.entidad}. Puede servirle."
        for p in procedures if p.caso is None]
    seen = {d.id for d in found.docs}
    found = replace(found, docs=found.docs + [d for d in guides if d.id not in seen])
    if decision.tramite:
        found.sources = [s for s in found.sources if s.ref != retrieve.SUIT_REF] + [decision.tramite]
    suit = [Source(titulo=f"Trámite oficial · {p.nombre} ({p.entidad})", ref=f"Croma/SUIT {p.id}", url=p.url)
            for p in procedures if p.caso is None]
    return RouteCard(
        tipo=ev.tipo, submateria_id=decision.submateria_id, submateria=decision.submateria, rama=decision.rama,
        certeza=decision.certeza, paso_previo=decision.paso_previo,
        conciliacion_previa=decision.conciliacion_previa, primera_puerta=decision.primera_puerta,
        otras_puertas=decision.otras_puertas, si_no_hay_acuerdo=decision.si_no_hay_acuerdo,
        que_llevar=decision.que_llevar or found.que_llevar, normas=decision.normas, notas=notas,
        requisito_previo=decision.requisito_previo, plazo=decision.plazo, abogado=decision.abogado,
        preguntas=decision.preguntas[:3],
        fuentes=found.all_sources() + suit + [Source(titulo="Reglas aplicadas: " + ", ".join(decision.reglas_aplicadas),
                                        ref="apps/api/app/rules/*.yaml")],
        sede=office, remitir_a_persona=decision.remitir_a_persona, estado_validacion=decision.estado_validacion,
        jurisprudencia=found.jurisprudencia, etapa=decision.etapa,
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


async def run_safe(inp: PipelineInput, deps: Deps | None = None) -> AsyncIterator[BaseModel]:
    """Lo que usan WS y SSE: pase lo que pase, la conversación termina con `done`."""
    try:
        async for msg in run(inp, deps):
            yield msg
            if isinstance(msg, DoneMsg):
                return
    except Exception as exc:  # noqa: BLE001 - un error inesperado no deja al front esperando
        log.exception("Error inesperado en el flujo: %s", type(exc).__name__)
        yield ErrorMsg(code="internal", message=LLM_FAILURE_MESSAGE, fallback="guided_mode")
    yield DoneMsg()


SALUDO_Q = primer_nivel.PREGUNTA["saludo"]


def _sin_relato(relato: str) -> bool:
    """Verdadero si el mensaje no cuenta ningún problema (saludo, pedir ayuda sin decir para qué, ruido).
    La regla vive en app/pipeline/primer_nivel.py (regla 1); esto queda por compatibilidad."""
    return primer_nivel.decidir(relato).sin_ruta


async def run(inp: PipelineInput, deps: Deps | None = None) -> AsyncIterator[BaseModel]:
    deps = deps or Deps.default()
    s = get_settings()
    t0 = time.perf_counter()
    lat: dict[str, int] = {}

    def mark(step: str, start: float) -> float:
        now = time.perf_counter()
        lat[step] = int((now - start) * 1000)
        return now

    meter.start()  # tokens, costo y llamadas de este turno (verify_log los agrega al evento)
    event: dict = {
        "ts": datetime.now(timezone.utc).isoformat(), "session_hash": hash_session(inp.session_token),
        "channel": inp.channel, "mode": inp.mode, "via": inp.via, "llm_provider": deps.llm.name,
        "has_location": inp.lat is not None or bool(inp.codigo_dane), "codigo_dane": inp.codigo_dane or "",
        "rules_version": default_rules().version, "verify_dropped": 0, "error_code": "",
    }
    event.update(campos.ubicacion(inp.codigo_dane, inp.lat, inp.lon))  # métricas: municipio, nunca coordenadas
    stats = {"verify_dropped": 0}

    yield RECEIVED
    relato, document = inp.text, None

    # 0 · Foto: se lee y se descarta; de aquí en adelante solo viaja la descripción sin datos personales
    if inp.foto:
        event["foto"] = True
        yield READING
        try:
            photo.check(inp.foto)
            document = photo.clean(await asyncio.wait_for(deps.llm.read_photo(inp.foto), s.extract_timeout_s))
            if not document.tipo_documento:
                raise photo.PhotoError("photo_unreadable", "No logramos leer el documento. Tome la foto con más luz "
                                                           "o cuéntenos con sus palabras qué dice.")
            relato = f"{relato}\n{photo.as_text(document)}".strip()
        except (photo.PhotoError, LLMError, TimeoutError) as exc:
            document = None
            if not relato.strip():
                known = isinstance(exc, photo.PhotoError)
                code = exc.code if known else "llm_unavailable"
                yield ErrorMsg(code=code, message=exc.message if known else LLM_FAILURE_MESSAGE, fallback="guided_mode")
                verify_log.log_event({**event, "error_code": code, "latency_ms": lat})
                yield DoneMsg()
                return
        finally:
            inp.foto = None

    # 1 · Primer nivel (app/pipeline/primer_nivel.py): protección primero (regla 2), luego si hay un problema que
    # orientar (regla 1). El triage que corta el peligro en curso es parte de la regla 2.
    t = time.perf_counter()
    nivel = primer_nivel.decidir(relato, inp.answers, con_documento=document is not None)
    tri = nivel.triage or triage.run(relato)
    t = mark("triage", t)
    event.update(triage_triggered=tri.triggered, triage_reasons=tri.reasons)
    if tri.triggered and s.triage_stops_flow:
        card = _con_puertas(triage.emergency_card(deps.store, tri), deps.store)
        if inp.codigo_dane or inp.lat is not None:
            dec = RouteDecision(submateria_id=card.submateria_id, submateria=card.submateria, rama=card.rama,
                                certeza="alta", paso_previo=None, conciliacion_previa="",
                                primera_puerta=card.primera_puerta, otras_puertas=card.otras_puertas,
                                si_no_hay_acuerdo=None, normas=card.normas, estado_validacion="")
            card.sede = locate.run(deps.store, dec, inp.codigo_dane, inp.lat, inp.lon)
        yield RouteCardMsg(card=card, habla=detect_habla(relato)[0])
        yield TokenMsg(text=compose.template_text(card))
        event.update(submateria_id="EMERGENCIA", rama="Emergencia", certeza="alta", referred=True,
                     primary_doors=[d.codigo for d in card.primera_puerta], has_office=card.sede is not None,
                     clarify_count=0, rules_applied=["triage", "primer_nivel:proteccion_urgente"])
        event.update(campos.de_la_tarjeta(card))
        lat["total"] = int((time.perf_counter() - t0) * 1000)
        verify_log.log_event({**event, "latency_ms": lat})
        yield DoneMsg()
        return

    # 1a · Regla 1: sin un problema claro no hay ruta, ni tarjeta, ni Croma; solo una pregunta para que cuente qué pasó.
    # Cuenta lo que llegó en `answers`: "hola" + "No sé" sigue sin problema.
    if nivel.sin_ruta:
        yield from_nivel_question(nivel)
        event.update(submateria_id="", clarify_count=1, rules_applied=[f"primer_nivel:{nivel.regla}"])
        lat["total"] = int((time.perf_counter() - t0) * 1000)
        verify_log.log_event({**event, "latency_ms": lat})
        yield DoneMsg()
        return

    # 1b · Alcance (data/entiapp/alcance.json): un trámite sin conflicto ni derecho en juego no recibe ruta de
    # puertas. Va antes de clasificar para no forzar el relato a la submateria más parecida. Con violencia, no aplica.
    if not nivel.proteger and (fuera := entiapp.alcance(relato)):
        card = entiapp.tarjeta(fuera)
        yield RouteCardMsg(card=card, habla=detect_habla(relato)[0])
        yield TokenMsg(text=entiapp.texto_tarjeta(fuera))
        event.update(submateria_id="FUERA_DE_ALCANCE", rama="Fuera de alcance", certeza="alta", referred=False,
                     primary_doors=[], has_office=False, clarify_count=0, rules_applied=["ALCANCE", "primer_nivel:relato"],
                     tipo="fuera_de_alcance")
        lat["total"] = int((time.perf_counter() - t0) * 1000)
        verify_log.log_event({**event, "latency_ms": lat})
        turnos.save_in_background(turnos.row(event["session_hash"], inp.via, card, relato,
                                             entiapp.texto_tarjeta(fuera), lat["total"]))
        yield DoneMsg()
        return

    # 2 · Extracción (LLM rápido)
    try:
        ext = await asyncio.wait_for(extract.run(deps.llm, relato, inp.answers), s.extract_timeout_s)
    except (LLMError, TimeoutError) as exc:
        if isinstance(exc, TimeoutError) and getattr(deps.llm, "name", "") == "anthropic":
            usage.fallback("anthropic")
        if nivel.lineas is not None:  # regla 2 sin depender de la IA: la tarjeta de protección con sus líneas
            async for msg in _proteccion_sin_ia(deps, inp, relato, nivel, event, lat, t0):
                yield msg
            return
        yield ErrorMsg(code="llm_unavailable", message=LLM_FAILURE_MESSAGE, fallback="guided_mode")
        lat["total"] = int((time.perf_counter() - t0) * 1000)
        verify_log.log_event({**event, "error_code": "llm_unavailable", "latency_ms": lat,
                              "rules_applied": [f"primer_nivel:{nivel.regla}"]})
        yield DoneMsg()
        return
    t = mark("extract", t)

    # 2a · Regla 1 con la IA: la extracción no ve un problema concreto en un mensaje corto ("¿qué es una tutela?").
    if not nivel.proteger and document is None and (vago := primer_nivel.vago_segun_llm(ext.problema_claro, relato, inp.answers)):
        yield from_nivel_question(vago)
        event.update(submateria_id="", clarify_count=1, rules_applied=[f"primer_nivel:{vago.regla}"])
        lat["total"] = int((time.perf_counter() - t0) * 1000)
        verify_log.log_event({**event, "latency_ms": lat})
        yield DoneMsg()
        return

    # 4 · Fuentes y contraste con Jev y Croma
    yield SEARCHING
    task = asyncio.create_task(gather_evidence(deps, ext, relato))
    async for msg in _waiting(task, s.waiting_every_s, s.evidence_budget_s):
        yield msg
    if task.done():
        ev = task.result()
    else:  # se acabó el tiempo: lo más cercano con los datos locales
        ext = rescue(ext, relato)
        ev = Evidence(ext=ext, found=retrieve.run(LexicalRetriever(deps.store), deps.store, ext, relato),
                      tipo="mas_cercano")
    ext = ev.ext
    event.update(jev_fit=ev.fit, procedures_count=len(ev.procedures), tipo=ev.tipo)
    t = mark("evidence", t)

    # 5 · Ruta (motor determinista) — va antes de clarify porque la certeza sale del motor
    # Lo que la persona agregó después ("ya concilié y no cumplió") también cuenta para las reglas y el avance del caso.
    texto_caso = " ".join([relato, *inp.answers])
    decision = route.run(deps.store, ext, texto_caso)
    paso = etapa.detectar(texto_caso)
    decision = etapa.aplicar(deps.store, decision, paso)
    decision = entities.annotate(refine.apply(decision, ev.case), deps.store)
    # Motor de ENTIAPP con los datos del caso ("clave=valor"): sin ellos las reglas de familia no se disparan.
    # Si una regla de familia con datos se disparó (puente FAM → FX), sus puertas pasan a la tarjeta.
    hechos = entiapp.hechos(relato, inp.answers, inp.hechos)
    ruta_motor = entiapp.ruta(decision.submateria_id, texto_caso, hechos)
    decision = entiapp.aplicar_puente(decision, ruta_motor, deps.store)
    if paso and ruta_motor and ruta_motor.get("puente_desde"):
        decision = etapa.aplicar(deps.store, decision, paso)  # el puente cambió las puertas: el avance se aplica encima
    t = mark("route", t)

    # 3 · Aclaración
    has_loc = inp.lat is not None or bool(inp.codigo_dane)
    # Regla 2: con violencia contra la persona no se piden más datos antes de orientar.
    questions = [] if inp.answers or ev.case or nivel.proteger else clarify.run(ext, decision, s.clarify_confidence_threshold, has_loc)
    t = mark("clarify", t)
    if questions:  # se pregunta antes de responder: el turno termina y la respuesta llega con `answers`
        yield ClarifyingQuestion(questions=questions)
        event.update(submateria_id=decision.submateria_id, rama=decision.rama, certeza=decision.certeza,
                     primary_doors=[d.codigo for d in decision.primera_puerta], clarify_count=len(questions),
                     rules_applied=decision.reglas_aplicadas + [f"primer_nivel:{nivel.regla}"])
        event.update(campos.de_la_tarjeta(decision))
        lat["total"] = int((time.perf_counter() - t0) * 1000)
        verify_log.log_event({**event, "latency_ms": lat})
        turnos.save_in_background(turnos.row(event["session_hash"], inp.via, None, relato,
                                             "Pregunta: " + " / ".join(questions), lat["total"]))
        yield DoneMsg()
        return

    # 6 · Sede
    office = locate.run(deps.store, decision, inp.codigo_dane, inp.lat, inp.lon)
    t = mark("locate", t)

    card = directorio.annotate(assemble_card(decision, ev, office), inp.codigo_dane)
    card.ruta_entiapp = ruta_motor
    card.explicacion = entiapp.explicacion(card.ruta_entiapp, decision.submateria_id)
    if card.submateria_id == "FUERA_DE_ALCANCE" and card.alcance is None:
        card.alcance = entiapp.alcance_sin_tramite()
    if document:
        card.documento = document
        if document.menciona_plazo:
            card.notas.append("El documento menciona un plazo; revíselo con atención.")
    if not card.emergencia and (avisos := triage.lineas_sin_corte(relato, card.submateria_id)):
        card.emergencia = avisos  # señales o tema de violencia sin peligro claro: la ruta sigue y se ofrecen las líneas
        event.update(triage_reasons=avisos.reasons)
    if nivel.lineas is not None:  # regla 2: la tarjeta trae siempre las líneas, aunque el tema elegido no sea de violencia
        card.emergencia = primer_nivel.unir_lineas(nivel.lineas, card.emergencia)
        event.update(triage_reasons=card.emergencia.reasons)
    reglas_nivel = [f"primer_nivel:{nivel.regla}"]

    # 6a · Regla 3: problema claro que la base no cubre -> Claude con Croma (fuentes oficiales) arma la explicación.
    texto_croma = ""
    if primer_nivel.necesita_croma(card.tipo, card.submateria_id):
        if fuentes_mcp.disponible() and hasattr(deps.llm, "client"):
            task = asyncio.create_task(fuentes_mcp.explicar(
                deps.llm, card, primer_nivel.pregunta_croma(relato), [], voice=inp.voice,
                habla=f"{ext.habla if ext.habla in HABLAS else 'neutro'}; trato: {ext.trato}"))
            yield WAITING[0]
            async for msg in _waiting(task, s.waiting_every_s, max(5.0, s.turn_budget_s - 10 - (time.perf_counter() - t0))):
                yield msg
            texto_croma = _croma_verificado(task, card)
            reglas_nivel.append("primer_nivel:croma" if texto_croma else "primer_nivel:croma_sin_respuesta")
        else:
            reglas_nivel.append("primer_nivel:croma_no_disponible")
        t = mark("croma", t)
    decision.reglas_aplicadas = decision.reglas_aplicadas + reglas_nivel
    yield RouteCardMsg(card=card, habla=ext.habla if ext.habla in HABLAS else "neutro")

    # 7 · Redacción + 8 · verificación por frase, dentro del tiempo que quede
    yield WRITING
    left = max(1.0, s.turn_budget_s - (time.perf_counter() - t0))
    said: list[str] = []
    if texto_croma:  # ya verificado frase por frase contra la tarjeta y las fuentes oficiales que se citaron
        said.append(texto_croma)
        yield TokenMsg(text=texto_croma)
    else:
        async for piece in _stream_verified(compose.run(deps.llm, card, relato, left, voice=inp.voice, habla=ext.habla, trato=ext.trato), card, stats):
            said.append(piece)
            yield TokenMsg(text=piece)
    mark("compose", t)

    event.update(
        submateria_id=card.submateria_id, rama=card.rama, certeza=card.certeza,
        primary_doors=[d.codigo for d in card.primera_puerta], referred=card.remitir_a_persona is not None,
        clarify_count=len(questions), has_office=office is not None, rules_applied=decision.reglas_aplicadas,
        verify_dropped=stats["verify_dropped"],
        conciliacion=card.conciliacion is not None, canales=sum(len(d.en_linea) for d in card.primera_puerta),
    )
    event.update(campos.de_la_tarjeta(card))
    lat["total"] = int((time.perf_counter() - t0) * 1000)
    verify_log.log_event({**event, "latency_ms": lat})
    answer = "".join(said)
    turnos.save_in_background(turnos.row(event["session_hash"], inp.via, card, relato, answer, lat["total"]))
    # Curaduría (spec 06): solo se ofrece retirar la entrada automática si fue ella la que armó la ruta
    used_case = ev.case.id if ev.case and decision.submateria_id == "FUERA_DE_ALCANCE" else None
    curate.in_background(deps.llm, card, relato, answer, event["session_hash"], used_case,
                         reenrich=lambda: enrich.in_background(ext, deps.llm, deps.store))
    yield DoneMsg()


def from_nivel_question(nivel: "primer_nivel.Decision") -> ClarifyingQuestion:
    """La pregunta de primer nivel (sin ruta). `motivo` dice qué regla la hizo (contrato 1.10.0, opcional)."""
    return ClarifyingQuestion(questions=[nivel.pregunta or SALUDO_Q], motivo=nivel.regla)


def _croma_verificado(task: asyncio.Task, card: RouteCard) -> str:
    """Texto de Claude con Croma, con cada frase verificada contra la tarjeta más las fuentes oficiales encontradas.
    Las fuentes citadas pasan a `card.fuentes` (con su enlace gov.co). "" si no respondió a tiempo o no quedó nada."""
    from app.api.explicar import _con_fuentes, _verificada  # mismas reglas que las preguntas con fuentes

    if not task.done() or task.cancelled() or task.exception() is not None:
        if task.done() and not task.cancelled():
            log.info("Croma (regla 3) sin respuesta: %s", type(task.exception()).__name__)
        return ""
    texto, encontradas = task.result()
    respuesta = _verificada(texto, _con_fuentes(card, encontradas))
    if respuesta:
        card.fuentes = card.fuentes + [
            Source(titulo=f"{'Sentencia' if c.tipo == 'sentencia' else 'Fuente oficial'} · {c.titulo}", ref="Croma (MCP)", url=c.url)
            for c in fuentes_mcp.citadas(respuesta, encontradas)]
    return respuesta


async def _proteccion_sin_ia(deps: Deps, inp: PipelineInput, relato: str, nivel: "primer_nivel.Decision", event: dict,
                             lat: dict, t0: float) -> AsyncIterator[BaseModel]:
    """Regla 2 cuando la IA no responde: tarjeta de protección (líneas y puertas del enfoque), sin LLM."""
    card = _con_puertas(triage.emergency_card(deps.store, nivel.lineas), deps.store)
    if inp.codigo_dane or inp.lat is not None:
        dec = RouteDecision(submateria_id=card.submateria_id, submateria=card.submateria, rama=card.rama,
                            certeza="alta", paso_previo=None, conciliacion_previa="",
                            primera_puerta=card.primera_puerta, otras_puertas=card.otras_puertas,
                            si_no_hay_acuerdo=None, normas=card.normas, estado_validacion="")
        card.sede = locate.run(deps.store, dec, inp.codigo_dane, inp.lat, inp.lon)
    yield RouteCardMsg(card=card, habla=detect_habla(relato)[0])
    yield TokenMsg(text=compose.template_text(card))
    event.update(submateria_id="EMERGENCIA", rama="Emergencia", certeza="alta", referred=True, error_code="llm_unavailable",
                 primary_doors=[d.codigo for d in card.primera_puerta], has_office=card.sede is not None,
                 clarify_count=0, rules_applied=["primer_nivel:proteccion", "proteccion_sin_ia"])
    lat["total"] = int((time.perf_counter() - t0) * 1000)
    verify_log.log_event({**event, "latency_ms": lat})
    yield DoneMsg()


def _con_puertas(card: RouteCard, store: LocalStore) -> RouteCard:
    """Regla 2: líneas Y entidades. Si el peligro no tiene enfoque (p. ej. "me están pegando" o amenazas, sin saber quién
    escribe), además de las líneas se dan Fiscalía, Policía y comisaría de familia."""
    if not card.primera_puerta:
        doors = [Door(codigo=c, nombre=store.door_name(c)) for c in ("FIS", "POL", "COM")]
        card.primera_puerta, card.otras_puertas = doors[:1], doors[1:]
    return card
