"""Un test por paso del pipeline, con LLM mock (sin red)."""
from collections.abc import AsyncIterator

import pytest

from app.llm.client import LLMError
from app.observability.anonymize import safe_event, scrub
from app.pipeline import clarify, compose, extract, locate, retrieve, route, triage, verify_log
from app.rag.retriever import LexicalRetriever, split_items
from app.schemas.models import Extraction, Office, RouteCard
from tests.helpers import make_ext


# 1 · triage
def test_triage_detects_violence_and_cuts(store):
    tri = triage.run("Mi pareja me pega todos los días")
    assert tri.triggered and "violencia_mujer" in tri.reasons
    assert any(line.numero == "155" for line in tri.lineas)
    card = triage.emergency_card(store, tri)
    assert card.submateria_id == "EMERGENCIA" and card.emergencia is not None
    assert card.primera_puerta[0].codigo == "COM"  # taxonomia.json#enfoques MUJ


def test_triage_quiet_for_ordinary_case():
    assert not triage.run("El vecino pone música muy duro").triggered


def test_triage_child_and_self_harm_lines():
    assert "141" in {l.numero for l in triage.run("soy menor y tengo 14 años").lineas}
    assert "106" in {l.numero for l in triage.run("ya no quiero vivir").lineas}


# 2 · extract
async def test_extract_with_mock_llm(mock_llm):
    ext = await extract.run(mock_llm, "El papá de mi hijo no paga la cuota de alimentos")
    assert ext.submateria_id == "FAM01"
    assert 0 <= ext.confianza <= 1


async def test_extract_scrubs_personal_data():
    class FakeLLM:
        name = "fake"

        async def extract(self, relato, answers):
            return Extraction(submateria_id="CIV02", rama_id="CIV", confianza=0.9,
                              hechos=["me llamo Pedro Pérez, cel 3001234567, correo p@x.co"])

    ext = await extract.run(FakeLLM(), "relato")
    assert "Pedro" not in ext.hechos[0] and "3001234567" not in ext.hechos[0] and "p@x.co" not in ext.hechos[0]


# 3 · clarify
def test_clarify_max_three_and_only_when_low_confidence(store):
    ext = make_ext("LAB01", conf=0.3, pregunta_si_dudas="¿Le pagaban un sueldo?")
    dec = route.run(store, ext, "me echaron")
    qs = clarify.run(ext, dec, threshold=0.6, has_location=False)
    assert 1 <= len(qs) <= 3 and qs[-1] == clarify.MUNICIPIO_Q
    high = make_ext("FAM01", conf=0.95)
    assert clarify.run(high, route.run(store, high, "no paga la cuota"), 0.6, False) == []


# 4 · retrieve
def test_retrieve_returns_legalapp_sources(store):
    ext = make_ext("CIV01")
    found = retrieve.run(LexicalRetriever(store), store, ext, "el inquilino no me paga el arriendo")
    refs = [s.ref for s in found.sources]
    assert refs[0] == "data/json/taxonomia.json#CIV01"
    assert any("legalapp_rutas.json" in r for r in refs)


def test_split_items_numbered():
    assert split_items("1. Cédula 2. Contrato 3. Recibos") == ["Cédula", "Contrato", "Recibos"]


# 5 · route
def test_route_is_deterministic(store):
    ext = make_ext("POL01")
    a = route.run(store, ext, "ruido del vecino")
    b = route.run(store, ext, "ruido del vecino")
    assert a == b


# 6 · locate
def test_locate_by_coordinates(store):
    dec = route.run(store, make_ext("FAM01"), "cuota")
    office = locate.run(store, dec, None, 4.65, -74.06)  # Bogotá
    assert office is not None and office.distancia_km is not None and office.distancia_km < 30


def test_locate_by_municipio(store):
    dec = route.run(store, make_ext("POL01"), "ruido")
    office = locate.run(store, dec, "05001", None, None)  # Medellín
    assert office is not None and office.municipio
    assert "directorio_puertas" in office.fuente or "legalapp_instituciones" in office.fuente


def test_locate_none_without_location(store):
    dec = route.run(store, make_ext("POL01"), "ruido")
    assert locate.run(store, dec, None, None, None) is None


# 7 · compose
async def test_compose_template_fallback_on_llm_error(store):
    class BrokenLLM:
        name = "broken"

        async def compose_stream(self, card, relato) -> AsyncIterator[str]:
            raise LLMError("caído")
            yield  # pragma: no cover

    card = RouteCard(submateria_id="POL01", submateria="Ruido", rama="Policivo", certeza="alta",
                     normas=["Ley 1801 de 2016"])
    text = "".join([c async for c in compose.run(BrokenLLM(), card, "relato")])
    assert "Ley 1801 de 2016" in text


# 8 · verify + log
def test_verify_drops_unknown_norms_and_phones():
    card = RouteCard(submateria_id="POL01", submateria="Ruido", rama="Policivo", certeza="alta",
                     normas=["Ley 1801 de 2016"],
                     sede=Office(nombre="Inspección", tipo="INS", telefono="6014445566", fuente="x"))
    assert verify_log.verify_sentence("La base es la Ley 1801 de 2016.", card)
    assert not verify_log.verify_sentence("También aplica la Ley 9999 de 2020.", card)
    assert verify_log.verify_sentence("Llame al 601 444 5566.", card)
    assert not verify_log.verify_sentence("Llame al 3001112233.", card)


def test_safe_event_whitelist():
    ev = safe_event({"submateria_id": "FAM01", "relato": "texto privado", "audio": b"x", "certeza": "alta"})
    assert ev == {"submateria_id": "FAM01", "certeza": "alta"}


@pytest.mark.parametrize("text", ["mi cédula es 1.020.304.050", "escríbame a ana@correo.com"])
def test_scrub(text):
    assert scrub(text) != text
