"""POST /v1/voz y GET /v1/voz/estado: lectura en voz alta con VoiceStudio en el PC del equipo (sin red real)."""
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api import security
from app.config import get_settings
from app.integrations import voicestudio
from app.main import app

REAL_CLIENT = httpx.AsyncClient


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def pc(monkeypatch):
    """VoiceStudio simulado: guarda lo que recibe y responde audio."""
    s = get_settings()
    for k, v in {"voz_url": "https://pc.ejemplo.ngrok-free.app/", "voz_api_key": "clave-pc", "voz_voz": "perfil-1",
                 "voz_velocidad": 0.9, "voz_instrucciones": "tono cálido", "voz_por_minuto": 2}.items():
        monkeypatch.setattr(s, k, v)
    monkeypatch.setattr(voicestudio, "_estado", None)
    monkeypatch.setattr(security.sessions, "memory", security.MemorySessions())  # límites desde cero
    seen = {"status": 200, "requests": []}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["requests"].append(request)
        if request.url.path == "/system/info":
            return httpx.Response(seen["status"], json={"ok": True})
        return httpx.Response(seen["status"], content=b"ID3audio", headers={"content-type": "audio/mpeg"})

    monkeypatch.setattr(voicestudio.httpx, "AsyncClient",
                        lambda **kw: REAL_CLIENT(transport=httpx.MockTransport(handler), **kw))
    return seen


def test_lee_el_texto_con_los_parametros_configurados(client, pc):
    r = client.post("/v1/voz", json={"texto": "  Su primera puerta es la comisaría de familia.  "})
    assert r.status_code == 200 and r.content == b"ID3audio" and r.headers["content-type"] == "audio/mpeg"
    req = pc["requests"][0]
    assert str(req.url) == "https://pc.ejemplo.ngrok-free.app/v1/audio/speech"
    assert req.headers["authorization"] == "Bearer clave-pc" and req.headers["ngrok-skip-browser-warning"] == "1"
    body = httpx.Response(200, content=req.content).json()
    # En voz dice "opción" en vez de "puerta", siempre con la misma semilla (la voz no cambia entre frases).
    assert body == {"model": "omnivoice", "input": "Su primera opción es la comisaría de familia.", "voice": "perfil-1",
                    "response_format": "mp3", "speed": 0.9, "language": "es", "seed": 20261213, "instructions": "tono cálido"}


def test_dice_opciones_en_lugar_de_puertas():
    assert voicestudio.para_voz("Tus puertas: Puerta 1 y otras puertas. La puerta.") == "Tus opciones: Opción 1 y otras opciones. La opción."
    assert voicestudio.para_voz("Soporte en la oportunidad") == "Soporte en la oportunidad"


def test_voz_por_defecto_es_un_perfil_fijo():
    from app.config import Settings
    assert Settings().voz_voz == "co-neutro" and Settings().voz_semilla is not None


def test_pc_apagado_o_sin_configurar_responde_503_sin_detalles(client, pc, monkeypatch):
    pc["status"] = 502  # el túnel abierto pero VoiceStudio caído
    r = client.post("/v1/voz", json={"texto": "Hola"})
    assert r.status_code == 503 and "ngrok" not in r.text and "clave" not in r.text
    monkeypatch.setattr(get_settings(), "voz_url", "")
    assert client.post("/v1/voz", json={"texto": "Hola"}).status_code == 503
    assert client.get("/v1/voz/estado").json()["disponible"] is False


def test_limites_de_largo_y_de_frecuencia(client, pc, monkeypatch):
    monkeypatch.setattr(get_settings(), "voz_max_caracteres", 10)
    assert client.post("/v1/voz", json={"texto": "x" * 11}).status_code == 422
    assert client.post("/v1/voz", json={"texto": "   "}).status_code == 422
    codes = [client.post("/v1/voz", json={"texto": "Hola", "session_token": f"s{i}"}).status_code for i in range(3)]
    assert codes == [200, 200, 429]  # cambiar de sesión no salta el límite


def test_limite_global_entre_todas_las_ip(client, pc, monkeypatch):
    monkeypatch.setattr(get_settings(), "voz_por_minuto", 100)
    monkeypatch.setattr(get_settings(), "voz_global_por_minuto", 1)
    assert [client.post("/v1/voz", json={"texto": "Hola"}).status_code for _ in range(2)] == [200, 429]


def test_estado_sin_url_y_guardado(client, pc):
    body = client.get("/v1/voz/estado").json()
    assert body["disponible"] is True and body["formato"] == "mp3" and "url" not in str(body).lower()
    client.get("/v1/voz/estado")
    assert sum(r.url.path == "/system/info" for r in pc["requests"]) == 1  # 30 s de caché


def test_la_voz_no_afecta_la_salud_de_la_api(client, pc):
    pc["status"] = 502
    assert "voz" not in client.get("/v1/servicios").json()["servicios"]


def test_voz_colombiana_por_region(client, pc, monkeypatch):
    monkeypatch.setattr(get_settings(), "voz_por_minuto", 100)
    monkeypatch.setattr(get_settings(), "voz_voces", {"neutro": "co-bogota", "paisa": "co-paisa", "costeno": ""})
    voces = []
    for habla in ("paisa", "costeno", None):
        body = {"texto": "Hola"} | ({"habla": habla} if habla else {})
        assert client.post("/v1/voz", json=body).status_code == 200
        voces.append(httpx.Response(200, content=pc["requests"][-1].content).json()["voice"])
    assert voces == ["co-paisa", "co-bogota", "co-bogota"]  # sin voz propia o sin región: la neutra colombiana
    assert client.post("/v1/voz", json={"texto": "Hola", "habla": "madrileño"}).status_code == 422
    estado = client.get("/v1/voz/estado").json()
    assert estado["regiones"] == ["neutro", "paisa"] and "co-" not in str(estado)  # nunca los perfiles


def test_route_card_trae_la_habla_para_elegir_la_voz(client):
    with client.websocket_connect("/v1/ws", headers={"origin": "http://localhost:5173"}) as ws:
        ws.send_text(json.dumps({"type": "start_session"}))
        assert json.loads(ws.receive_text())["type"] == "session"
        ws.send_text(json.dumps({"type": "text", "text": "Parce, el arrendador no me devuelve el depósito, qué pues"}))
        msgs = []
        while not msgs or msgs[-1]["type"] != "done":
            msgs.append(json.loads(ws.receive_text()))
    card = next(m for m in msgs if m["type"] == "route_card")
    assert card["habla"] == "paisa" and "habla" not in card["card"]  # va en el mensaje, no en la tarjeta


def test_gpu_ocupada_se_reintenta(client, pc, monkeypatch):
    import asyncio
    estados = iter([429, 429, 200])
    monkeypatch.setattr(voicestudio, "REINTENTOS_S", (0.0, 0.0, 0.0, None))
    real = pc["status"]

    def siguiente():
        pc["status"] = next(estados, real)
    orig_sleep = asyncio.sleep
    calls = []

    async def dormir(t):
        calls.append(t)
        siguiente()
        await orig_sleep(0)
    pc["status"] = 429
    monkeypatch.setattr(voicestudio.asyncio, "sleep", dormir)
    r = client.post("/v1/voz", json={"texto": "Hola de nuevo"})
    assert r.status_code == 200 and len(calls) >= 1
