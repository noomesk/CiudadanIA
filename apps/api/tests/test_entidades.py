"""Matriz de materias por entidades: validada, en la base y en la tarjeta."""
import json

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import get_settings
from app.db import entities
from app.db.local_store import get_store
from app.main import app


def test_every_row_of_the_file_passes_the_schema():
    rows = entities.from_json(entities._json_path())
    assert len(rows) == 240 and len({(r.materia_id, r.entidad_id) for r in rows}) == 240


@pytest.mark.parametrize("bad", [
    {"materia_id": "fam; drop table x"}, {"entidad_id": "C"}, {"rol": "Cualquiera"}, {"condicion": "x" * 301},
])
def test_rows_outside_the_query_parameters_are_rejected(bad):
    base = {"materia_id": "FAM", "materia": "Familiares", "entidad_id": "COM", "entidad": "Comisaría", "rol": "Aplica"}
    with pytest.raises(ValidationError):
        entities.MatrizFila(**{**base, **bad})


def test_materia_comes_from_the_route_then_from_the_dane_category():
    m = entities.Matriz(entities.from_json(entities._json_path()), "json")
    assert m.materias("R01", "") == ["FAM"]
    assert m.materias("R99", "Vivienda y vecinos; Deudas y dinero") == ["VIV", "DEU"]
    assert m.role(["FAM"], "COM").rol == "Primera puerta" and m.role(["FAM"], "INS") is None


def test_database_down_falls_back_to_the_json(monkeypatch):
    entities.reset()
    monkeypatch.setattr(entities, "_uses_db", lambda: True)

    def down():
        import psycopg
        raise psycopg.OperationalError("caída")

    monkeypatch.setattr(entities, "_from_db", down)
    assert entities.load().origen == "json"
    entities.reset()


def test_card_doors_say_what_they_handle():
    with TestClient(app) as client:
        lines = client.post("/v1/chat/stream", json={"text": "El papá de mi hijo no me paga la cuota de alimentos"}).text
    card = next(json.loads(l[5:])["card"] for l in lines.splitlines() if l.startswith("data:") and '"route_card"' in l)
    doors = {d["codigo"]: d for d in card["primera_puerta"] + card["otras_puertas"]}
    assert doors["ICBF"]["rol"] == "Primera puerta" and "niños" in doors["ICBF"]["que_atiende"]
    assert doors["ICBF"]["norma"].startswith("Ley 1098")
