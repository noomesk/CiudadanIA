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


def test_triage_traffic_crash_is_not_domestic_violence():
    assert not triage.run("Un taxi me pegó por detrás en el semáforo").triggered
    assert triage.run("Un taxi me pegó y cuando llegué a la casa mi esposo me pegó").triggered
    assert triage.run("Mi esposo me pegó en el carro").triggered


def test_triage_child_and_self_harm_lines():
    assert "141" in {l.numero for l in triage.run("soy menor y tengo 14 años").lineas}
    assert "106" in {l.numero for l in triage.run("ya no quiero vivir").lineas}


@pytest.mark.parametrize("relato, linea", [
    ("Me quiere matar mi pareja, estoy encerrada", "123"),
    ("Mi expareja me amenazó de muerte", "123"),
    ("Mi esposo me tiene encerrada en la casa", "123"),
    ("Mi papá le pega a mi mamá", "155"),
    ("Mi pareja me golpea y me empujó", "155"),
    ("El padrastro le pega a mi hija", "141"),
    ("Abusaron de mi hija de 12 años", "141"),
    ("Abusaron de mi hija de 12 años", "155"),
])
def test_triage_frases_de_peligro_de_la_prueba_en_produccion(relato, linea):
    tri = triage.run(relato)
    assert tri.triggered and linea in {l.numero for l in tri.lineas}


def test_triage_amenaza_de_otro_no_es_riesgo_de_la_propia_vida():
    tri = triage.run("Mi exnovio amenazó con matarme")
    assert "123" in {l.numero for l in tri.lineas} and "106" not in {l.numero for l in tri.lineas}
    assert "106" in {l.numero for l in triage.run("a veces pienso matarme").lineas}


@pytest.mark.parametrize("relato", ["Un agente me pegó un parte por ir hablando por celular", "Abusaron de mi confianza en el negocio", "Se me quemó la nevera cuando se fue la luz", "Me demandaron por una deuda y me amenazan con embargarme",
                                    "Estoy encerrado en un problema con el banco", "El vecino me pegó la gripa"])
def test_triage_sin_falsas_alarmas(relato):
    assert not triage.run(relato).triggered


def test_lineas_sin_corte_por_tema_y_por_avisos():
    fam = triage.lineas_sin_corte("Quiero saber qué hacer por violencia intrafamiliar", "FAM03")
    assert fam and not fam.triggered and [l.numero for l in fam.lineas] == ["155", "123"]
    assert all(l.tel_url for l in fam.lineas)
    assert [l.numero for l in triage.lineas_sin_corte("mi sobrino", "FAM08").lineas] == ["141"]
    assert triage.lineas_sin_corte("El arrendador no me devuelve el depósito", "CIV01") is None
    # "me empujó" en el trabajo no corta la ruta (va a la Fiscalía), pero ofrece las líneas
    jefe = "El jefe de bodega me empujó contra la pared y me amenazó si contaba algo."
    assert not triage.run(jefe).triggered
    assert [l.numero for l in triage.lineas_sin_corte(jefe, "LAB02").lineas] == ["123"]  # casos.jsonl LAB02-05
    assert not triage.run("Mi esposo me grita y no me deja salir sola").triggered
    assert [l.numero for l in triage.lineas_sin_corte("Mi esposo me grita y no me deja salir sola", "FAM03").lineas] == ["155", "123"]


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
    refs = [s.ref for s in found.all_sources()]
    assert refs[0] == "data/json/taxonomia.json#CIV01"
    assert any("legalapp_rutas.json" in r for r in refs)


def test_que_llevar_comes_from_validated_requirements(store):
    ext = make_ext("CIV01")
    found = retrieve.run(LexicalRetriever(store), store, ext, "el arrendador no me devuelve el depósito")
    assert found.que_llevar[0] == "contrato de arrendamiento firmado"
    assert len(found.que_llevar) <= 4


def test_every_submateria_has_que_llevar(store):
    for sid in store.submaterias:
        assert retrieve.run(LexicalRetriever(store), store, make_ext(sid), "x", k=0).que_llevar, sid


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
    assert office.tipo == "INS"
    assert "directorio_puertas" in office.fuente or "matriz_puntos" in office.fuente


@pytest.mark.parametrize("lugar", [("11001", None, None), (None, 4.65, -74.06)])
def test_locate_matches_first_door(store, lugar):
    """En la restitución la puerta es el juzgado civil: la sede no puede ser la inspección de policía."""
    dec = route.run(store, make_ext("CIV01"), "el inquilino no me paga el arriendo y no se va")
    office = locate.run(store, dec, *lugar)
    assert office.tipo == dec.primera_puerta[0].codigo == "JCM"
    assert "CIRCUITO" not in office.nombre.upper()


def test_locate_says_when_office_is_from_another_door(store):
    """Lejos de la única Supersalud se ofrece otra puerta cercana, y la nota lo aclara."""
    dec = route.run(store, make_ext("SSO01"), "la EPS no me da las pastillas").model_copy(
        update={"remitir_a_persona": None})
    office = locate.run(store, dec, None, 6.25, -75.57)  # Medellín
    assert office.tipo in {d.codigo for d in dec.otras_puertas} and office.distancia_km <= locate.MAX_KM
    assert office.nota.startswith("Esta sede es de otra puerta")


def test_supersalud_is_not_supernotariado(store):
    assert all("NOTARIADO" not in o.nombre.upper() for o in locate.nearest(store, "SNS", 4.65, -74.06, limit=10))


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


# 13-dic · pruebas en producción: peligro en curso que no cortaba y falsas alarmas
@pytest.mark.parametrize("relato", [
    "el vecino le está pegando al niño con un cable ahora mismo, el niño está gritando y sangrando",
    "me está rompiendo la puerta a patadas en este momento y grita que hoy me acaba",
    "le está pegando a mi hermanito de 5 años con una correa ahora mismo",
    "Mi marido está borracho y me está buscando con un palo, estoy escondida donde una vecina",
    "Ahorita el arrendador nos está sacando a la fuerza con mis tres niños, está lloviendo",
])
def test_triage_peligro_en_curso_corta(relato):
    assert triage.run(relato).triggered


@pytest.mark.parametrize("relato", [
    "tengo 15 años trabajando en la misma empresa y me despidieron",
    "la guerrilla nos desplazó de la finca en 2005 y quiero saber cómo pedir la reparación",
    "el perro del vecino me mordió y me pegó una infección",
])
def test_triage_falsas_alarmas_de_produccion(relato):
    assert not triage.run(relato).triggered


def test_triage_victima_del_conflicto_conserva_la_ruta_con_la_linea():
    tri = triage.lineas_sin_corte("la guerrilla nos desplazó y quiero la reparación", "VIC01")
    assert tri and [l.numero for l in tri.lineas] == ["165"] and not tri.triggered


def test_triage_maltrato_a_persona_mayor_trae_la_123():
    assert [l.numero for l in triage.lineas_sin_corte("mi tío le grita a mi abuela", "FAM09").lineas] == ["123"]


@pytest.mark.parametrize("frase", ["No puedo decirte si vas a ganar.", "Eso no es un delito.", "Sí, es legal lo que hizo.",
                                   "Tienes toda la razón.", "Te deben pagar la liquidación.", "Lo seguro es demandar.",
                                   "La sentencia T-999 de 2031 dice que sí.", "Eso es ilegal.", "Lo estafaron.",
                                   "Él es culpable.", "Le deben devolver el depósito."])
def test_filtro_quita_palabras_vetadas_y_sentencias_inventadas(frase):
    from app.pipeline.verify_log import verify_sentence
    from app.schemas.models import RouteCard
    card = RouteCard.model_validate({"submateria_id": "X01", "submateria": "Prueba", "rama": "Laboral", "certeza": "alta"})
    assert not verify_sentence(frase, card)


def test_filtro_deja_pasar_frases_normales():
    from app.pipeline.verify_log import verify_sentence
    from app.schemas.models import RouteCard
    card = RouteCard.model_validate({"submateria_id": "X01", "submateria": "Prueba", "rama": "Laboral", "certeza": "alta"})
    for f in ["Tu primera puerta es la Inspección de trabajo.", "Puedes pedir asesoría legal gratis en un consultorio jurídico.",
              "Ve a un lugar seguro.", "Allí revisan tu caso.",
              # Orientan sin calificar (antes las botaba "delito", "culpa" o "le deben" sueltos)
              "Allí le deben recibir la denuncia.", "La Fiscalía investiga el delito de hurto.",
              "Restitución de tierras: se recordaron las presunciones de despojo y la buena fe exenta de culpa.",
              "Se exhortó a la comisaría a aplicar la ley en casos de maltrato animal que no son delito."]:
        assert verify_sentence(f, card), f


@pytest.mark.parametrize("relato, linea", [("Me quiero matar, ya no aguanto", "riesgo_propia_vida"),
                                            ("Mi marido está afuera con un cuchillo", "riesgo_vida"),
                                            ("Acaba de pegarme y me tiene encerrada", "riesgo_vida"),
                                            ("Me van a matar si no pago", "riesgo_vida")])
def test_triage_corta_peligro_que_antes_se_escapaba(relato, linea):
    from app.pipeline import triage
    t = triage.run(relato)
    assert t.triggered and linea in t.reasons


@pytest.mark.parametrize("relato", ["Mi esposo no me pega, pero no me da plata para los niños",
                                    "Antes me pegaba, ya nos separamos y quiero el divorcio",
                                    "Me pega mucho el sol en la obra y no me dan agua",
                                    "Tengo 15 años de experiencia y me despidieron",
                                    "No quiero vivir más en ese apartamento, el dueño no arregla nada",
                                    "La EPS me violó el derecho a la salud"])
def test_triage_no_corta_negaciones_pasado_ni_frases_hechas(relato):
    from app.pipeline import triage
    assert not triage.run(relato).triggered


@pytest.mark.parametrize("relato, tramite", [("Quiero registrar el nombre de mi negocio como marca", True),
                                             ("Necesito formalizar mi negocio", True),
                                             ("Mi socio se quedó con la plata del negocio", False)])
def test_alcance_negocio_no_es_conflicto(relato, tramite):
    from app.pipeline import entiapp
    assert (entiapp.alcance(relato) is not None) == tramite


def test_resumenes_de_las_sentencias_ancla_pasan_el_filtro():
    """Todas las sentencias ancla (data/croma/tutelas_anclas.csv) se pueden leer tal cual (T-102/26, T-526/25…)."""
    import csv
    from app.config import get_settings
    from app.pipeline.verify_log import FORBIDDEN_RE
    from app.utils.text import norm
    # Solo las palabras vetadas: las normas que citan se validan contra la tarjeta, que aquí no hay.
    with open(get_settings().data_dir / "croma" / "tutelas_anclas.csv", encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    assert filas
    malas = [fila["sentencia"] for fila in filas if FORBIDDEN_RE.search(norm(fila["que_dice_util"]))]
    assert malas == []
