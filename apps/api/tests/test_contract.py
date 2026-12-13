"""El contrato publicado (contracts/openapi.json) es el que el código produce, y describe lo que se envía."""
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.ws import CONTRACT_VERSION

ROOT = Path(__file__).resolve().parents[3]
PUBLISHED = ROOT / "contracts" / "openapi.json"


def test_published_contract_matches_the_code():
    current = json.loads(json.dumps(app.openapi(), ensure_ascii=False))
    assert PUBLISHED.exists(), "Falta contracts/openapi.json: corra scripts/exportar_contrato.py"
    assert json.loads(PUBLISHED.read_text(encoding="utf-8")) == current, (
        "El contrato cambió: corra scripts/exportar_contrato.py y suba la versión si hace falta")


def test_contract_has_every_message_and_endpoint():
    spec = app.openapi()
    assert spec["info"]["version"] == CONTRACT_VERSION
    schemas = spec["components"]["schemas"]
    server = {m["$ref"].rsplit("/", 1)[1] for m in schemas["ServerMessage"]["oneOf"]}
    client = {m["$ref"].rsplit("/", 1)[1] for m in schemas["ClientMessage"]["oneOf"]}
    assert {"SessionMsg", "StatusMsg", "RouteCardMsg", "TokenMsg", "ErrorMsg", "DoneMsg", "ClarifyingQuestion"} <= server
    assert {"StartSession", "TextMsg", "LocationMsg", "DeleteSession", "AudioChunk", "AudioEnd"} <= client
    for path in ("/health", "/health/deep", "/v1/chat/stream", "/v1/ws", "/v1/offices", "/v1/session/delete"):
        assert path in spec["paths"], path


def test_session_message_carries_the_contract_version():
    with TestClient(app) as c:
        msgs = [json.loads(line[6:]) for line in c.post("/v1/chat/stream", json={"text": "hola"}).text.splitlines()
                if line.startswith("data: ")]
    assert msgs[0] == {"type": "session", "session_token": msgs[0]["session_token"], "version": CONTRACT_VERSION}
