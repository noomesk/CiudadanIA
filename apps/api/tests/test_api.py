"""API: /health, /docs, SSE y WebSocket (LLM y STT mock, sin claves)."""
import base64
import json

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import app

ORIGIN = {"origin": "http://localhost:5173"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and body["llm_provider"] == "mock" and body["submaterias"] > 0


def test_openapi_and_docs(client):
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert "/v1/chat/stream" in paths and "/v1/offices" in paths


def _sse_events(text: str) -> list[dict]:
    return [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: ")]


def test_sse_stream_order(client):
    r = client.post("/v1/chat/stream", json={"text": "Mi vecino pone música a todo volumen", "codigo_dane": "11001"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    types = [e["type"] for e in _sse_events(r.text)]
    assert types[0] == "session" and types[-1] == "done"
    assert "route_card" in types and types.index("route_card") < types.index("token")


def test_sse_validation(client):
    assert client.post("/v1/chat/stream", json={"text": ""}).status_code == 422


def test_offices_endpoint(client):
    r = client.get("/v1/offices", params={"codigo": "COM", "lat": 4.65, "lon": -74.06, "limit": 2})
    assert r.status_code == 200 and len(r.json()) == 2


def _collect_until_done(ws) -> list[dict]:
    out = []
    while True:
        msg = json.loads(ws.receive_text())
        out.append(msg)
        if msg["type"] == "done":
            return out


def test_ws_text_flow(client):
    with client.websocket_connect("/v1/ws", headers=ORIGIN) as ws:
        ws.send_text(json.dumps({"type": "start_session"}))
        assert json.loads(ws.receive_text())["type"] == "session"
        ws.send_text(json.dumps({"type": "location", "codigo_dane": "05001"}))
        ws.send_text(json.dumps({"type": "text", "text": "El papá de mi hija no paga la cuota de alimentos"}))
        msgs = _collect_until_done(ws)
    types = [m["type"] for m in msgs]
    assert "route_card" in types and "token" in types and types[-1] == "done"
    card = next(m["card"] for m in msgs if m["type"] == "route_card")
    assert card["submateria_id"] == "FAM01"
    assert card["aviso"].startswith("Esta herramienta orienta")


def test_ws_voice_flow_with_mock_stt(client):
    with client.websocket_connect("/v1/ws", headers=ORIGIN) as ws:
        ws.send_text(json.dumps({"type": "start_session", "mode": "voice"}))
        ws.receive_text()
        for i, word in enumerate(["la EPS", "no me entrega", "el medicamento"]):
            ws.send_text(json.dumps({"type": "audio_chunk", "seq": i,
                                     "data": base64.b64encode(word.encode()).decode()}))
        ws.send_text(json.dumps({"type": "audio_end"}))
        msgs = _collect_until_done(ws)
    types = [m["type"] for m in msgs]
    assert types[0] == "transcript_partial" and "transcript_final" in types
    assert types.index("transcript_final") < types.index("route_card")


def test_ws_requires_session_and_valid_messages(client):
    with client.websocket_connect("/v1/ws", headers=ORIGIN) as ws:
        ws.send_text(json.dumps({"type": "text", "text": "hola"}))
        assert json.loads(ws.receive_text())["code"] == "no_session"
        ws.send_text("{no es json")
        assert json.loads(ws.receive_text())["code"] == "bad_message"


def test_ws_rejects_unknown_origin(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/v1/ws", headers={"origin": "https://malicioso.example"}) as ws:
            ws.receive_text()


def test_ws_llm_failure_offers_guided_mode(client, monkeypatch):
    from app.llm.client import LLMError
    from app.pipeline import orchestrator

    class BrokenLLM:
        name = "broken"

        async def extract(self, relato, answers):
            raise LLMError("caído")

    real_default = orchestrator.Deps.default

    def broken_deps():
        d = real_default()
        d.llm = BrokenLLM()
        return d

    monkeypatch.setattr(orchestrator.Deps, "default", staticmethod(broken_deps))
    with client.websocket_connect("/v1/ws", headers=ORIGIN) as ws:
        ws.send_text(json.dumps({"type": "start_session"}))
        ws.receive_text()
        ws.send_text(json.dumps({"type": "text", "text": "me deben plata"}))
        msgs = _collect_until_done(ws)
    err = next(m for m in msgs if m["type"] == "error")
    assert err["code"] == "llm_unavailable" and err["fallback"] == "guided_mode"


def test_ws_emergency_cuts_flow(client):
    with client.websocket_connect("/v1/ws", headers=ORIGIN) as ws:
        ws.send_text(json.dumps({"type": "start_session"}))
        ws.receive_text()
        ws.send_text(json.dumps({"type": "text", "text": "mi esposo me pega"}))
        msgs = _collect_until_done(ws)
    card = next(m["card"] for m in msgs if m["type"] == "route_card")
    assert card["submateria_id"] == "EMERGENCIA"
    assert any(l["numero"] == "155" for l in card["emergencia"]["lineas"])


def test_violencia_sin_frase_de_peligro_trae_las_lineas_y_la_ruta(client):
    """Tema de violencia en la familia: la ruta sigue (no es EMERGENCIA) y se ofrecen las líneas para llamar."""
    with client.websocket_connect("/v1/ws", headers=ORIGIN) as ws:
        ws.send_text(json.dumps({"type": "start_session"}))
        ws.receive_text()
        ws.send_text(json.dumps({"type": "text", "text": "Quiero saber qué hacer por violencia intrafamiliar"}))
        msgs = _collect_until_done(ws)
    card = next(m["card"] for m in msgs if m["type"] == "route_card")
    assert card["submateria_id"] in ("FAM03", "PEN03") and card["primera_puerta"]  # el LLM simulado dice PEN03
    assert card["emergencia"]["triggered"] is False
    assert [l["numero"] for l in card["emergencia"]["lineas"]] == ["155", "123"]
