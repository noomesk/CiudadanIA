"""Puente con el motor de ENTIAPP: regla de alcance antes de clasificar y datos del caso como "clave=valor"."""
import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.pipeline import entiapp


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _events(client, body: dict) -> list[dict]:
    r = client.post("/v1/chat/stream", json=body)
    return [json.loads(line[6:]) for line in r.text.splitlines() if line.startswith("data: ")]


def _card(msgs: list[dict]) -> dict:
    return next(m["card"] for m in msgs if m["type"] == "route_card")


# ---------------------------------------------------------------- Alcance
@pytest.mark.parametrize("relato", [
    "quiero registrar la marca de mi emprendimiento de café",
    "¿Cómo patento un invento?",
    "Quiero registrar mi canción para que nadie la copie",
])
def test_tramite_sin_conflicto_no_recibe_ruta(client, relato):
    msgs = _events(client, {"text": relato})
    types = [m["type"] for m in msgs]
    assert "clarifying_question" not in types and types[-1] == "done"
    card = _card(msgs)
    assert card["submateria_id"] == "FUERA_DE_ALCANCE"
    assert card["primera_puerta"] == [] and card["alcance"]["motivo"] == "tramite_sin_conflicto"
    assert card["alcance"]["tramite"]["url"].startswith("https://www.gov.co/")
    texto = "".join(m["text"] for m in msgs if m["type"] == "token")
    assert card["alcance"]["tramite"]["url"] in texto


def test_registrar_marca_da_el_tramite_de_la_sic(client):
    card = _card(_events(client, {"text": "quiero registrar la marca de mi emprendimiento de café"}))
    assert card["alcance"]["tramite"]["entidad"] == "SIC"
    assert "T574" in card["alcance"]["tramite"]["url"]


@pytest.mark.parametrize("relato", [
    "Una empresa está usando mi marca sin permiso",
    "Me copiaron el logo de mi negocio",
    "Mi arrendador no me devuelve el depósito",
])
def test_conflicto_sigue_en_el_alcance(relato):
    assert entiapp.alcance(relato) is None


# ---------------------------------------------------------------- Datos del caso
def test_hechos_salen_del_relato_con_palabras_claras():
    hs = entiapp.hechos("Mi esposo y yo queremos divorciarnos de mutuo acuerdo, no tenemos hijos")
    # "de mutuo acuerdo" también da acuerdo=si (señal de hechos_api.json); la lista es exacta: nada inventado.
    assert hs == ["acuerdo=si", "acuerdo_en_todo=si", "estado_vinculo=casados", "hijos_menores=no", "quiere=terminar"]


def test_una_negacion_no_se_vuelve_hecho():
    assert "violencia=si" not in entiapp.hechos("No me pega, pero no quiere darme el divorcio")


def test_dos_valores_para_la_misma_clave_quedan_sin_dato():
    hs = entiapp.hechos("Mi esposa y yo vivimos juntos en unión libre desde hace años")
    assert not any(h.startswith("estado_vinculo=") for h in hs)


def test_lo_que_manda_el_front_gana_y_lo_mal_escrito_se_ignora():
    hs = entiapp.hechos("Mi esposo no me deja ver a mi hija", answers=["hijos_menores=si", "Sí"],
                        enviados=["estado_vinculo=union_libre", "esto no es un hecho"])
    assert "estado_vinculo=union_libre" in hs and "hijos_menores=si" in hs
    assert all("=" in h for h in hs)


# ---------------------------------------------------------------- Ruta del motor
def test_con_datos_del_caso_se_dispara_la_regla_de_familia():
    relato = "Mi esposo y yo queremos divorciarnos de mutuo acuerdo, no tenemos hijos"
    r = entiapp.ruta("FAM04", relato, entiapp.hechos(relato))
    assert r["id_situacion"] == "FX02" and "FX-R06" in r["reglas_aplicadas"]
    assert r["puente_desde"] == "FAM04" and "estado_vinculo=casados" in r["hechos_usados"]


def test_sin_datos_del_caso_queda_la_ruta_de_la_situacion():
    r = entiapp.ruta("FAM04", "Quiero separarme", [])
    assert r["id_situacion"] == "FAM04" and "puente_desde" not in r


def test_situacion_que_el_motor_no_conoce():
    assert entiapp.ruta("ASESORIA", "Necesito un abogado gratis", []) is None


def test_la_tarjeta_trae_la_ruta_del_motor_con_los_hechos_enviados(client):
    msgs = _events(client, {"text": "Mi esposo y yo queremos divorciarnos", "codigo_dane": "11001",
                            "hechos": ["estado_vinculo=casados", "quiere=terminar", "acuerdo_en_todo=no"]})
    r = _card(msgs)["ruta_entiapp"]
    assert r["id_situacion"] == "FX04" and "FX-R09" in r["reglas_aplicadas"]
    assert all(p["norma_verificada"] for p in r["pasos"])


def test_hechos_mal_formados_no_rompen_la_peticion(client):
    r = client.post("/v1/chat/stream", json={"text": "Mi vecino pone música a todo volumen", "hechos": ["x" * 200]})
    assert r.status_code == 200


def test_la_tarjeta_trae_la_explicacion_del_equipo_de_derecho(client):
    card = _card(_events(client, {"text": "El papá de mi hija no le da la cuota", "codigo_dane": "11001"}))
    assert card["submateria_id"] == "FAM01"
    assert card["explicacion"]["titulo"] and card["explicacion"]["norma"]


def test_con_puente_la_tarjeta_muestra_las_puertas_del_motor(client):
    msgs = _events(client, {"text": "Mi esposo y yo queremos divorciarnos", "codigo_dane": "11001",
                            "hechos": ["estado_vinculo=casados", "quiere=terminar", "acuerdo_en_todo=no"]})
    card = _card(msgs)
    r = card["ruta_entiapp"]
    assert r["puente_desde"] and card["primera_puerta"][0]["codigo"] == r["puerta_1"]
    assert "NOT" not in [d["codigo"] for d in card["primera_puerta"]]  # sin acuerdo no va a notaría
    assert card["conciliacion_previa"] == "requisito"
    assert "entiapp:" in card["fuentes"][-1]["titulo"]  # "Reglas aplicadas: …, entiapp:FX-R09,…"
    # El puente conserva a dónde ir si no hay acuerdo: sin eso el avance del caso no podría mover la ruta.
    assert card["si_no_hay_acuerdo"]


def test_sin_puente_la_tarjeta_no_cambia():
    from app.db.local_store import get_store
    from app.rules.engine import decide
    from tests.helpers import make_ext
    relato = "El papá de mi hija no le da la cuota"
    d = decide(get_store(), make_ext("FAM01"), relato)
    r = entiapp.ruta("FAM01", relato, entiapp.hechos(relato))
    assert entiapp.aplicar_puente(d, r, get_store()) == d


def test_la_redaccion_no_recibe_la_ruta_del_motor():
    import inspect
    from app.llm import client as c
    assert inspect.getsource(c).count('"ruta_entiapp"') >= 2


def test_llevamos_anos_separados_es_un_hecho():
    assert "separados=si" in entiapp.hechos("Llevamos dos años separados y quiero el divorcio")


def test_divorcio_con_el_otro_en_el_exterior_y_sin_acuerdo_va_a_fx14():
    t = "esposo en españa no kiere divorsio yo en colombia tengo la direcsion de el alla"
    r = entiapp.ruta("FAM04", t, entiapp.hechos(t))
    assert r["id_situacion"] == "FX14" and r["puerta_1"] == "CC"


def test_casarse_en_el_exterior_no_es_que_el_otro_viva_afuera():
    assert "el_otro_vive=exterior" not in entiapp.hechos("Me casé en Estados Unidos y quiero saber si el divorcio de allá vale acá")


def test_casados_que_viven_aparte_sin_tramite_van_a_fx01():
    t = "yo con mi marido estamos casados por notaría pero cada quien coge por su lado hace como seis años"
    r = entiapp.ruta("FAM04", t, entiapp.hechos(t))
    assert r["id_situacion"] == "FX01" and "quiere=desconocido" in r["hechos_usados"]


def test_fuera_de_alcance_del_clasificador_trae_mensaje():
    al = entiapp.alcance_sin_tramite()
    assert al.mensaje and al.tramite is None and not al.en_alcance
