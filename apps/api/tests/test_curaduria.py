"""Curaduría automática (spec 06): revisión por código, revisor, acciones y nada de datos personales."""
import asyncio

import pytest

from app.config import get_settings
from app.pipeline import curate
from app.schemas.curaduria import Hallazgo, InformeCuraduria
from app.schemas.models import Door, RouteCard


def _card(**kw):
    base = dict(submateria_id="FUERA_DE_ALCANCE", submateria="Permiso", rama="Trámite oficial", certeza="media",
                tipo="nueva_verificada", primera_puerta=[Door(codigo="CASO", nombre="INVIMA")], normas=["Ley 9 de 1979"])
    return RouteCard(**{**base, **kw})


class FakeLLM:
    name = "fake"

    def __init__(self, hallazgos=()):
        self.hallazgos, self.calls = list(hallazgos), []

    async def review_turn(self, turno):
        self.calls.append(turno)
        return InformeCuraduria(hallazgos=self.hallazgos)


@pytest.fixture
def saved(monkeypatch):
    out = {}
    monkeypatch.setattr(curate, "_enabled", lambda: True)
    monkeypatch.setattr(curate, "_save", lambda rows, regression, retire: out.update(rows=rows, regression=regression, retire=retire))
    monkeypatch.setattr(curate.verify_log, "log_event", lambda e: out.setdefault("events", []).append(e))
    return out


def test_new_and_approximate_answers_are_always_reviewed():
    assert curate.sampled("nueva_verificada", 0) and curate.sampled("mas_cercano", 0)
    assert not curate.sampled("coincidencia", 0) and curate.sampled("coincidencia", 1)


def test_code_finds_personal_data_and_unbacked_norms():
    found = curate.by_code(_card(), "Escriba a ana@correo.co. Según la Ley 1564 de 2012 debe demandar.")
    assert {h.tipo for h in found} == {"pii", "cita_invalida"} and all(h.severidad == "alta" for h in found)
    assert curate.by_code(_card(), "Su primera puerta es el INVIMA, según la Ley 9 de 1979.") == []


def test_a_serious_code_finding_skips_the_model(saved):
    llm = FakeLLM()
    asyncio.run(curate.review(llm, _card(), "relato", "Llame al 3001234567.", "0123456789abcdef", "caso:abc"))
    assert not llm.calls and saved["rows"][0]["origen"] == "codigo" and saved["rows"][0]["accion"] == "regresion"


def test_a_serious_source_finding_retires_the_automatic_case_and_searches_again(saved):
    again = []
    llm = FakeLLM([Hallazgo(tipo="fidelidad_fuente", severidad="alta", detalle="La entidad no corresponde.")])
    asyncio.run(curate.review(llm, _card(), "Me llamo Ana Pérez y quiero vender mermelada", "Vaya al INVIMA.",
                              "0123456789abcdef", "caso:abc", reenrich=lambda: again.append(1)))
    assert saved["retire"] == "caso:abc" and saved["rows"][0]["accion"] == "retirado_y_reenriquecido" and again == [1]
    assert "Ana" not in str(llm.calls[0]["relato"]) and "[nombre]" in llm.calls[0]["relato"]


def test_the_lawyers_taxonomy_is_never_retired(saved):
    llm = FakeLLM([Hallazgo(tipo="cita_invalida", severidad="alta", detalle="Norma no respaldada.")])
    asyncio.run(curate.review(llm, _card(submateria_id="FAM01", tipo="coincidencia"), "r", "Vaya al ICBF.",
                              "0123456789abcdef", None))
    assert saved["retire"] is None and saved["rows"][0]["accion"] == "revisar_fuente"


def test_serious_wording_goes_to_the_regression_set_redacted(saved):
    llm = FakeLLM([Hallazgo(tipo="juicio", severidad="alta", detalle="Dice que el vecino actúa de mala fe.")])
    asyncio.run(curate.review(llm, _card(tipo="coincidencia"), "Mi correo es ana@x.co", "Su vecino es un abusador.",
                              "0123456789abcdef"))
    reg = saved["regression"]
    assert reg["tipo"] == "juicio" and "ana@x.co" not in reg["pregunta"] and saved["retire"] is None


def test_medium_findings_are_only_recorded(saved):
    llm = FakeLLM([Hallazgo(tipo="lenguaje", severidad="media", detalle="Frase larga.")])
    asyncio.run(curate.review(llm, _card(), "r", "Vaya al INVIMA.", "0123456789abcdef", "caso:abc"))
    assert saved["rows"][0]["accion"] == "registrado" and saved["retire"] is None and saved["regression"] is None
    assert saved["events"][-1]["mode"] == "curaduria" and saved["events"][-1]["resultado"] == "media"


def test_it_can_be_switched_off(monkeypatch):
    monkeypatch.setattr(get_settings(), "curaduria", False)
    curate.in_background(FakeLLM(), _card(), "r", "x", "0123456789abcdef")  # no lanza tarea ni falla sin loop


def test_official_phones_and_emails_from_the_card_are_not_personal_data():
    from app.schemas.models import Office

    card = _card(sede=Office(nombre="Centro Zonal", tipo="ICBF", municipio="Cali", direccion="Av 1 # 7N-41",
                             telefono="(572)4882525 Ext. 263000", correo="atencion@icbf.gov.co", fuente="prueba"))
    ok = "Llame al (572)4882525 Ext. 263000 o escriba a atencion@icbf.gov.co."
    assert curate.by_code(card, ok) == []
    assert [h.tipo for h in curate.by_code(card, ok + " O al 3001234567.")] == ["pii", "cita_invalida"]


def test_the_reviewer_sees_official_contacts_but_not_personal_ones(saved):
    from app.schemas.models import Office

    card = _card(sede=Office(nombre="Centro Zonal", tipo="ICBF", telefono="(572)4882525", fuente="prueba"))
    llm = FakeLLM()
    asyncio.run(curate.review(llm, card, "Soy Ana Pérez, cel 3001234567", "Llame al (572)4882525.", "0123456789abcdef"))
    sent = llm.calls[0]
    assert "4882525" in sent["respuesta"] and "3001234567" not in sent["relato"] and "Ana" not in sent["relato"]
