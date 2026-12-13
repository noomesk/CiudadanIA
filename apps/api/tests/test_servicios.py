"""GET /v1/servicios: de dónde sale la información, si responde y cuántas veces se usó el respaldo local."""
import psycopg
import pytest
from fastapi.testclient import TestClient

from app.db import directorio, entities, turnos
from app.api import checks
from app.config import get_settings
from app.db import postgres
from app.main import app, lifespan
from app.observability import usage
from app.pipeline import refine
from app.rag.retriever import PostgresRetriever

SECRETS = ("http", "://", "@", "clave", "sk-", "Error", "claude-")


@pytest.fixture(autouse=True)
def _clean():
    usage.reset()
    checks._cache = None
    yield
    usage.reset()
    checks._cache = None


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def _all_cloud(monkeypatch):
    s = get_settings()
    for k, v in {"db_backend": "postgres", "database_url": "postgresql://u:clave@h/db", "embeddings_provider": "voyage",
                 "voyage_api_key": "clave", "redis_url": "rediss://u:clave@h", "llm_provider": "anthropic",
                 "anthropic_api_key": "sk-clave", "typesafe_api_key": "clave", "croma_api_key": "clave",
                 "observability_backend": "clickhouse", "clickhouse_url": "https://h"}.items():
        monkeypatch.setattr(s, k, v)
    # La base de esta prueba no existe: la matriz se toma del JSON sin intentar conectarse.
    monkeypatch.setattr(entities, "_uses_db", lambda: False)
    monkeypatch.setattr(directorio, "_uses_db", lambda: False)
    monkeypatch.setattr(turnos, "enabled", lambda: False)


def _all_live_ok(monkeypatch):
    async def ok(**_k):
        return checks.DeepHealth(status="ok", checks={n: checks.Check(status="ok", ms=5, detail="clave secreta")
                                                       for n in checks.sources()})
    monkeypatch.setattr(checks, "run_all", ok)


def test_local_configuration_is_reported_and_is_503(client):
    r = client.get("/v1/servicios")
    body = r.json()
    assert r.status_code == 503 and body["status"] == "degradado" and body["todos_en_nube"] is False
    assert body["servicios"]["postgres"]["fuente"] == "local"
    assert body["servicios"]["jev"]["fuente"] == "apagado"
    assert set(body["servicios"]) == set(usage.SERVICES)


def test_all_in_cloud_and_responding_is_ok_without_sensitive_data(monkeypatch):
    _all_cloud(monkeypatch)
    _all_live_ok(monkeypatch)
    with TestClient(app) as c:
        r = c.get("/v1/servicios")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "ok" and body["todos_en_nube"]
    assert {v["fuente"] for v in body["servicios"].values()} == {"nube"}
    assert not any(x in r.text for x in SECRETS), r.text
    assert set(body["servicios"]["postgres"]) == {"fuente", "estado", "ms", "usos", "respaldos", "ultimo_respaldo_hace_s"}


def test_a_recent_fallback_makes_it_degraded(monkeypatch):
    _all_cloud(monkeypatch)
    _all_live_ok(monkeypatch)
    usage.ok("postgres")
    usage.fallback("postgres")
    with TestClient(app) as c:
        r = c.get("/v1/servicios")
    pg = r.json()["servicios"]["postgres"]
    assert r.status_code == 503 and pg["usos"] == 1 and pg["respaldos"] == 1 and pg["ultimo_respaldo_hace_s"] == 0


def test_postgres_down_is_counted_as_fallback(monkeypatch):
    def down(*_a, **_k):
        raise psycopg.OperationalError("caída")
    monkeypatch.setattr(postgres, "search_documents", down)
    monkeypatch.setattr(PostgresRetriever, "_vector", lambda *_a: None)
    assert PostgresRetriever().search("arriendo depósito", k=2)
    assert usage.snapshot()["postgres"].respaldo == 1


def test_postgres_answering_is_counted_as_use(monkeypatch):
    monkeypatch.setattr(postgres, "search_documents", lambda *_a, **_k: [])
    monkeypatch.setattr(PostgresRetriever, "_vector", lambda *_a: None)
    PostgresRetriever().search("arriendo", k=2)
    assert usage.snapshot()["postgres"].ok == 1


async def test_saved_cases_down_is_counted(monkeypatch):
    from tests.helpers import make_ext

    def down(*_a):
        raise psycopg.OperationalError("caída")
    monkeypatch.setattr(refine, "enabled", lambda: True)
    monkeypatch.setattr(refine, "_find", down)
    assert await refine.find(make_ext("FUERA_DE_ALCANCE", hechos=["x"])) == []
    assert usage.snapshot()["postgres"].respaldo == 1


async def test_require_cloud_refuses_to_start_with_local_services(monkeypatch):
    monkeypatch.setattr(get_settings(), "require_cloud", True)
    with pytest.raises(RuntimeError, match="postgres"):
        async with lifespan(app):
            pass
