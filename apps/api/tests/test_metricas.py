"""Métricas por turno (tokens, costo, llamadas), turnos redactados y tablero /monitor."""
import asyncio
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api import monitor
from app.config import get_settings
from app.db import turnos
from app.main import app
from app.observability import meter
from app.observability.anonymize import safe_event
from app.pipeline import verify_log
from app.schemas.models import Door, RouteCard


def test_meter_adds_tokens_and_cost_per_model():
    m = meter.start()
    meter.tokens("claude-sonnet-5-5", SimpleNamespace(input_tokens=1000, output_tokens=500,
                                                      cache_read_input_tokens=2000, cache_creation_input_tokens=None))
    meter.tokens("claude-haiku-5-5", SimpleNamespace(input_tokens=100, output_tokens=50))
    meter.call("croma:/co/sidn/norms-search/v1")
    meter.call("voyage", tokens_used=12)
    assert m.tokens["claude-sonnet-5-5|in"] == 1000 and m.tokens["claude-sonnet-5-5|cache_read"] == 2000
    assert m.calls == {"croma:/co/sidn/norms-search/v1": 1, "voyage": 1} and m.tokens["voyage|in"] == 12
    expected = (1000 * 2 + 500 * 10 + 2000 * 0.10 + 100 * 0.10 + 50 * 0.50) / 1_000_000
    assert m.fields()["cost_usd"] == pytest.approx(expected, rel=1e-6)


def test_background_tasks_inherit_the_turn_meter():
    async def turn():
        m = meter.start()
        await asyncio.create_task(asyncio.to_thread(meter.call, "jev"))
        return m

    assert asyncio.run(turn()).calls == {"jev": 1}


def test_the_event_carries_the_meter_and_only_allowed_fields(monkeypatch):
    sent = []
    monkeypatch.setattr(verify_log, "get_sink", lambda: SimpleNamespace(emit=sent.append))
    meter.start()
    meter.call("jev")
    verify_log.log_event({"via": "nota_voz", "relato": "no debe pasar", "conciliacion": True})
    assert sent[0]["via"] == "nota_voz" and sent[0]["calls"] == {"jev": 1} and "relato" not in sent[0]
    assert set(sent[0]) <= set(safe_event(sent[0]))


def test_a_pipeline_turn_records_via_and_cost(monkeypatch):
    sent = []
    monkeypatch.setattr(verify_log, "get_sink", lambda: SimpleNamespace(emit=sent.append))
    with TestClient(app) as c:
        r = c.post("/v1/chat/stream", json={"text": "Mi expareja no paga la cuota de alimentos de mi hijo",
                                             "codigo_dane": "11001", "via": "nota_voz"})
        assert r.status_code == 200
    ev = next(e for e in reversed(sent) if e.get("mode") not in ("curaduria", "enriquecimiento"))  # el del turno
    assert ev["via"] == "nota_voz" and "cost_usd" in ev and ev["conciliacion"] is True


def test_turn_rows_are_redacted_and_bounded():
    card = RouteCard(submateria_id="FAM01", submateria="x", rama="x", certeza="alta",
                     primera_puerta=[Door(codigo="ICBF", nombre="ICBF")])
    row = turnos.row("0123456789abcdef", "otra", card, "Me llamo Ana Pérez, mi correo es ana@x.co y mi cel 3001234567",
                     "x" * 9000, 1200)
    assert "Ana" not in row["pregunta"] and "ana@x.co" not in row["pregunta"] and "3001234567" not in row["pregunta"]
    assert row["via"] == "texto" and len(row["respuesta"]) == 8000 and row["puertas"] == ["ICBF"]


@pytest.fixture
def monitor_on(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "monitor_password", "clave-de-prueba")

    async def fake_ch(name, sql, hours):
        return [{"servicio": "croma:/co/x", "llamadas": 50}] if name == "llamadas_hoy" else []

    monkeypatch.setattr(monitor, "_clickhouse", fake_ch)
    monkeypatch.setattr(monitor, "_postgres", lambda: {"turnos": [], "enriquecimientos": None})
    return ("monitor", "clave-de-prueba")


def test_monitor_is_off_without_password(monkeypatch):
    monkeypatch.setattr(get_settings(), "monitor_password", "")
    with TestClient(app) as c:
        assert c.get("/monitor").status_code == 404 and c.get("/monitor/datos").status_code == 404


def test_monitor_requires_the_right_credentials(monitor_on):
    with TestClient(app) as c:
        assert c.get("/monitor/datos").status_code == 401
        assert c.get("/monitor/datos", auth=("monitor", "mala")).status_code == 401
        r = c.get("/monitor/datos?horas=6", auth=monitor_on)
        assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
        assert r.json()["clickhouse"]["llamadas_hoy"][0]["cupo_diario"] == 100
        assert c.get("/monitor/datos?horas=0", auth=monitor_on).status_code == 422
        page = c.get("/monitor", auth=monitor_on)
        assert page.status_code == 200 and "monitor" in page.text and page.headers["referrer-policy"] == "no-referrer"


def test_monitor_is_not_in_the_public_contract():
    assert not any(p.startswith("/monitor") for p in app.openapi()["paths"])
