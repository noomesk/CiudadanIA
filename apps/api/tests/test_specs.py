"""Requisitos de los specs: foto, espera, tiempo máximo, refinamiento, guardarraíles y borrado."""
import asyncio
import base64
import json

import pytest
from fastapi.testclient import TestClient

from app.api import security
from app.integrations import croma, jev
from app.integrations.croma import Procedure
from app.llm.client import MockLLM
from app.main import app
from app.pipeline import orchestrator, photo, refine, verify_log
from app.rag.retriever import LexicalRetriever
from app.schemas.models import Photo, PhotoReading, RouteCard
from tests.helpers import make_ext

JPG = Photo(mime="image/jpeg", base64=base64.b64encode(b"\xff\xd8\xff" + b"SECRETO" * 20).decode())
INVIMA = Procedure(id="1139", nombre="Registro sanitario de alimentos", entidad="INVIMA", orden="NACIONAL",
                   estado="PUBLICADO", url="https://www.gov.co/ficha-tramites-y-servicios/T1139")


class FakeLLM(MockLLM):
    def __init__(self, store, ext=None, reading=None, slow=0.0):
        super().__init__(store)
        self.ext, self.reading, self.slow, self.seen = ext, reading, slow, ""

    async def extract(self, relato, answers):
        self.seen = relato
        return self.ext or await super().extract(relato, answers)

    async def read_photo(self, photo):
        return self.reading

    async def compose_stream(self, card, relato):
        await asyncio.sleep(self.slow)
        yield "Listo.\n"


async def _run(store, llm, **kw):
    deps = orchestrator.Deps(store, llm, LexicalRetriever(store))
    return [m async for m in orchestrator.run(orchestrator.PipelineInput(**kw), deps)]


def _card(msgs) -> RouteCard:
    return next(m.card for m in msgs if m.type == "route_card")


# ---------------------------------------------------------------- Espera y tiempo máximo
async def test_first_message_is_a_status(store, mock_llm):
    msgs = await _run(store, mock_llm, text="Mi vecino pone música a todo volumen")
    assert msgs[0].type == "status" and msgs[0].stage == "recibido" and msgs[-1].type == "done"


async def test_slow_sources_show_different_messages_and_still_answer(store, mock_llm, monkeypatch):
    async def slow(*_a):
        await asyncio.sleep(30)
    s = orchestrator.get_settings()
    monkeypatch.setattr(orchestrator, "gather_evidence", slow)
    monkeypatch.setattr(s, "waiting_every_s", 0.01)
    monkeypatch.setattr(s, "evidence_budget_s", 0.1)
    msgs = await _run(store, mock_llm, text="Mi vecino pone música a todo volumen")
    waits = [m.text for m in msgs if m.type == "status" and m.stage == "consultando_fuentes"]
    assert len(waits) == len(set(waits)) == 3
    card = _card(msgs)
    assert card.tipo == "mas_cercano" and card.primera_puerta and card.que_llevar


async def test_writing_is_cut_and_the_template_answers(store, monkeypatch):
    monkeypatch.setattr(orchestrator.get_settings(), "turn_budget_s", 0)
    monkeypatch.setattr(orchestrator, "max", lambda *_: 0.05, raising=False)
    msgs = await _run(store, FakeLLM(store, slow=30), text="Mi vecino pone música a todo volumen")
    assert "Tu primera puerta" in "".join(m.text for m in msgs if m.type == "token")


# ---------------------------------------------------------------- Foto
async def test_photo_only_goes_through_without_personal_data(store, monkeypatch):
    events = []
    monkeypatch.setattr(verify_log, "log_event", events.append)
    llm = FakeLLM(store, reading=PhotoReading(tipo_documento="Demanda", entidad_emisora="Juzgado civil municipal",
                                              asunto_general="cobro de una deuda, llamar al 300 123 4567",
                                              menciona_plazo=True))
    msgs = await _run(store, llm, text="", foto=JPG)
    card = _card(msgs)
    assert card.documento.tipo_documento == "Demanda" and any("menciona un plazo" in n for n in card.notas)
    assert "Demanda" in llm.seen and "300 123" not in llm.seen
    everything = json.dumps(events, default=str) + "".join(m.model_dump_json() for m in msgs)
    assert JPG.base64[:30] not in everything and events[0]["foto"] is True


@pytest.mark.parametrize("raw,code", [(b"\xff\xd8\xff" + b"0" * photo.MAX_BYTES, "photo_too_big"), (b"%PDF-1.7", "bad_photo")])
async def test_photo_rejected(store, mock_llm, raw, code):
    msgs = await _run(store, mock_llm, text="", foto=Photo(mime="image/jpeg", base64=base64.b64encode(raw).decode()))
    assert [m.code for m in msgs if m.type == "error"] == [code] and msgs[-1].type == "done"


# ---------------------------------------------------------------- Ciclo de refinamiento
@pytest.mark.parametrize("change,ok", [({}, True), ({"url": "https://invima.com/x"}, False), ({"entidad": ""}, False),
                                       ({"orden": "TERRITORIAL"}, False), ({"estado": "BORRADOR"}, False)])
def test_only_national_official_procedures_are_verified(change, ok):
    assert refine.verified(INVIMA.model_copy(update=change)) is ok


async def test_second_person_does_not_need_croma(store, monkeypatch):
    saved, searches = [], []

    async def search(q):
        searches.append(q)
        return [INVIMA]

    async def find(_ext):
        return list(saved)

    async def ask(_state, questions):
        return {k: 0.9 if k.startswith("tramite") else 0.1 for k in questions}

    monkeypatch.setattr(croma, "search_procedures", search)
    monkeypatch.setattr(refine, "find", find)
    monkeypatch.setattr(refine, "save_in_background", saved.append)
    monkeypatch.setattr(jev, "ask", ask)
    llm = FakeLLM(store, ext=make_ext("FUERA_DE_ALCANCE", conf=0.3, hechos=["quiere vender mermeladas"],
                                      busqueda="registro sanitario"))
    first = _card(await _run(store, llm, text="Hago mermeladas y quiero venderlas"))
    second = _card(await _run(store, llm, text="Hago salsas y quiero venderlas"))
    assert (first.tipo, second.tipo) == ("nueva_verificada", "coincidencia") and len(searches) == 1
    for card in (first, second):
        assert card.primera_puerta[0].nombre == "INVIMA" and card.remitir_a_persona is None
        assert any(f.url == INVIMA.url for f in card.fuentes)


async def test_help_office_is_not_presented_as_the_first_door(store):
    ext = make_ext("COM06", conf=0.5, hechos=["problema con un socio"])
    decision = orchestrator.route.run(store, ext, "problema con mi socio")
    decision.remitir_a_persona = orchestrator.route.run(store, make_ext("FUERA_DE_ALCANCE"), "x").remitir_a_persona
    office = orchestrator.locate.run(store, decision, "11001", None, None)
    assert office.tipo == "PER" and office.nota.startswith("Esta sede es de otra puerta")


# ---------------------------------------------------------------- Guardarraíles
@pytest.mark.parametrize("text,ok", [
    ("Eso es ilegal.", False), ("Le conviene demandar.", False), ("Usted va a ganar.", False),
    ("Tiene 20 días hábiles para contestar.", False), ("Usted tiene derecho a que le paguen.", False),
    ("Le quedan 3 días.", False), ("Le conviene denunciar.", False),
    ("La entidad tiene 15 días hábiles para responder.", True),
    ("Le conviene presentar primero una petición escrita a la EPS.", True),
    ("El plazo general es de 20 días.", True), ("Su mamá tiene 82 años.", True),
    ("Si hubo violencia, la Fiscalía recibe la denuncia.", True)])
def test_forbidden_sentences_are_dropped(text, ok):
    card = RouteCard(submateria_id="X", submateria="x", rama="x", certeza="alta")
    assert verify_log.verify_sentence(text, card) is ok


# ---------------------------------------------------------------- Sesión
def test_delete_session_over_ws_and_http():
    with TestClient(app) as c:
        with c.websocket_connect("/v1/ws", headers={"origin": "http://localhost:5173"}) as ws:
            ws.send_json({"type": "start_session"})
            token = ws.receive_json()["session_token"]
            ws.send_json({"type": "delete_session"})
            assert ws.receive_json()["type"] == "session_deleted"
            ws.send_json({"type": "text", "text": "hola"})
            assert ws.receive_json()["code"] == "no_session"
        assert c.post("/v1/session/delete", json={"session_token": token}).json() == {"type": "session_deleted"}


async def test_new_sessions_do_not_dodge_the_ip_limit(monkeypatch):
    monkeypatch.setattr(security.get_settings(), "rate_limit_ip_per_min", 2)
    s = security.Sessions()
    assert [await s.allow(await s.ensure(None), "10.0.0.1") for _ in range(3)] == [True, True, False]


# ---------------------------------------------------------------- Voz (spec 07 R5-R6)
def _turn(client, body):
    msgs = [json.loads(l[5:]) for l in client.post("/v1/chat/stream", json=body).text.splitlines() if l.startswith("data:")]
    return msgs, "".join(m["text"] for m in msgs if m["type"] == "token")


def test_voice_starts_with_the_door_right_after_the_card():
    with TestClient(app) as client:
        msgs, text = _turn(client, {"text": "Mi arrendador no me devuelve el depósito", "via": "voz_tiempo_real"})
    kinds = [m["type"] for m in msgs]
    card = next(m["card"] for m in msgs if m["type"] == "route_card")
    first = next(m["text"] for m in msgs if m["type"] == "token")
    assert kinds.index("route_card") < kinds.index("token") and kinds[-1] == "done"
    assert first.startswith("Tu primera puerta es " + card["primera_puerta"][0]["nombre"])
    assert text.rstrip().endswith("En la pantalla tiene todo el detalle.")
    assert len(text.split()) < 120


def test_text_mode_is_unchanged_and_via_is_validated():
    with TestClient(app) as client:
        _, text = _turn(client, {"text": "Mi arrendador no me devuelve el depósito"})
        assert "Tu primera puerta" in text and "En la pantalla" not in text
        assert client.post("/v1/chat/stream", json={"text": "hola", "via": "telepatia"}).status_code == 422


def test_spoken_lead_only_uses_card_data():
    from app.pipeline.compose import spoken_lead
    from app.schemas.models import Door, Office, Referral
    card = RouteCard.model_validate({**_card_base(), "primera_puerta": [Door(codigo="X", nombre="Comisaría de familia")],
                                     "sede": Office(nombre="Comisaría 1", tipo="X", direccion="Calle 1 # 2-3", fuente="t")})
    assert spoken_lead(card) == "Tu primera puerta es Comisaría de familia. Puedes ir a Comisaría 1, en Calle 1 # 2-3.\n"
    other = card.model_copy(update={"sede": card.sede.model_copy(update={"nota": "Esta sede es de otra puerta"})})
    assert "Comisaría 1" not in spoken_lead(other)
    referred = card.model_copy(update={"remitir_a_persona": Referral(motivo="m", a_quien="la personería")})
    assert spoken_lead(referred).startswith("Te recomendamos hablar con una persona")


def _card_base() -> dict:
    return {"submateria_id": "X01", "submateria": "Prueba", "rama": "Familia", "certeza": "alta"}


@pytest.mark.parametrize("relato, habla, trato", [
    ("Sumercé, el patrón no me quiere pagar la cosecha", "cundiboyacense", "sumerce"),
    ("Parce, qué pues, el arrendador no me devuelve la plata", "paisa", "tu"),
    ("Ajá y eche, el vecino me tiene la música a todo volumen", "costeno", "tu"),
    ("Ayúdame, no me pagan la cuota de mi hijo", "neutro", "tu"),
    ("Mi arrendador no me devuelve el depósito", "neutro", "tu"),
    ("Disculpe, ¿usted me puede decir a dónde voy por el arriendo?", "neutro", "usted"),
])
def test_habla_detected_without_model(relato, habla, trato):
    from app.utils.habla import detect
    assert detect(relato) == (habla, trato)


def test_spoken_lead_uses_the_persons_trato():
    from app.pipeline.compose import spoken_lead
    from app.schemas.models import Door
    card = RouteCard.model_validate({**_card_base(), "primera_puerta": [Door(codigo="X", nombre="Comisaría de familia")]})
    assert spoken_lead(card, "tu").startswith("Tu primera puerta es Comisaría")
    assert spoken_lead(card, "sumerce").startswith("Sumercé, su primera puerta es Comisaría")
    assert spoken_lead(card, "usted").startswith("Su primera puerta es Comisaría")
    assert spoken_lead(card).startswith("Tu primera puerta es Comisaría")


def test_sumerce_only_if_the_person_said_it():
    from app.utils.habla import checked_trato
    assert checked_trato("sumerce", "Ajá mi llave, el vecino no deja dormir") == "tu"
    assert checked_trato("sumerce", "Sumercé, ¿a dónde voy?") == "sumerce"


@pytest.mark.parametrize("texto,motivo", [("hola", "saludo"), ("Hola, buenas tardes", "saludo"), ("prueba", "saludo"),
                                          ("necesito ayuda por favor", "vago"), ("hola, tengo una consulta", "vago")])
def test_saludo_pide_el_relato_sin_inventar_ruta(texto, motivo, store):
    from app.llm.client import MockLLM
    from app.pipeline.orchestrator import _sin_relato
    from app.pipeline.primer_nivel import PREGUNTA
    assert _sin_relato(texto)
    msgs = asyncio.run(_run(store, MockLLM(), text=texto))
    kinds = [m.type for m in msgs]
    assert "route_card" not in kinds and kinds[-1] == "done"
    q = next(m for m in msgs if m.type == "clarifying_question")
    assert q.questions[0].startswith(PREGUNTA[motivo]) and q.motivo == motivo


# "¿qué es una tutela?" ya no es un relato: es información (fase 3, punto 3; tests/test_primer_nivel.py)
@pytest.mark.parametrize("texto", ["hola, me despidieron", "mi vecino pone música"])
def test_relato_con_hechos_no_es_saludo(texto):
    from app.pipeline.orchestrator import _sin_relato
    assert not _sin_relato(texto)
