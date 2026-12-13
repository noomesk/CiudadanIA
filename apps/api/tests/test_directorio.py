"""Directorio de entidades (data/entidades) cruzado con la ruta: centros de conciliación y canales en línea."""
import pytest
from pydantic import ValidationError

from app.db import directorio, entities
from app.db.local_store import get_store
from app.schemas.models import Door, RouteCard


@pytest.fixture(autouse=True)
def from_files(monkeypatch):
    d = directorio.from_files()
    monkeypatch.setattr(directorio, "current", lambda: d)
    return d


def _card(conciliacion="", doors=("ITR",)):
    return RouteCard(submateria_id="X", submateria="x", rama="x", certeza="alta", conciliacion_previa=conciliacion,
                     primera_puerta=[Door(codigo=c, nombre=get_store().door_name(c)) for c in doors])


def test_almost_every_center_matches_a_dane_code(from_files):
    assert len(from_files.centros) == 442  # el archivo trae 1.035 filas con 571 repetidas idénticas
    sin = [c for c in from_files.centros if not c.codigo_dane]
    assert len(sin) <= 2 and all("SAN ANDR" in c.municipio for c in sin)  # San Andrés isla no está en nuestro directorio


def test_cities_with_long_official_names_match():
    dane = directorio.DaneIndex(get_store().directorio)
    assert dane.code("CALI", "VALLE DEL CAUCA") == "76001"
    assert dane.code("CARTAGENA DE INDIAS", "BOLÍVAR") == "13001"
    assert dane.code("CÚCUTA", "NORTE DE SANTANDER") == "54001"
    assert dane.code("BOGOTÁ, D.C.", "BOGOTÁ D.C.") == "11001"


def test_every_platform_door_exists_in_the_matrix():
    codes = {r.entidad_id for r in entities.from_json(entities._json_path())}
    assert {c for puertas, _ in directorio.PUERTAS.values() for c in puertas} <= codes


def test_only_official_platforms_with_gov_links_are_shown(from_files):
    shown = {p.id for p in from_files.plataformas if p.mostrable}
    assert "fiscalia_recepcion_denuncias" not in shown  # verificación secundaria
    assert "radicacion_demandas_otras_ciudades" not in shown  # riesgo alto
    assert all(p.verificacion == "oficial" for p in from_files.plataformas if p.mostrable)


def test_a_door_gets_its_online_channels_and_local_ones_only_in_their_city():
    card = directorio.annotate(_card(doors=("ITR", "JCM")), "05001")
    itr, jcm = card.primera_puerta
    urls = [c.url for c in itr.en_linea]
    assert urls and all(".gov.co" in u for u in urls) and len(urls) == len(set(urls))
    assert not jcm.en_linea  # la demanda en línea es solo de Bogotá
    bogota = directorio.annotate(_card(doors=("JCM",)), "11001")
    assert bogota.primera_puerta[0].en_linea[0].tipo == "radicar"


def test_conciliation_shows_free_centers_of_the_municipality_first():
    card = directorio.annotate(_card("requisito"), "11001")
    c = card.conciliacion
    assert c and c.requisito == "requisito" and c.gratuitos_en_municipio > 0 and c.total_en_municipio > c.gratuitos_en_municipio
    assert c.gratuitos and all(x.gratuito for x in c.gratuitos) and "constancia" in c.nota
    assert c.directorio_url.startswith("https://www.sicaac.gov.co")


@pytest.mark.parametrize("valor", ["no aplica", "no se concilia", ""])
def test_no_conciliation_block_when_it_does_not_apply(valor):
    assert directorio.annotate(_card(valor), "11001").conciliacion is None


def test_without_municipality_it_asks_for_it():
    c = directorio.annotate(_card("opcional"), None).conciliacion
    assert c and not c.gratuitos and "municipio" in c.nota


def test_center_phones_are_allowed_in_the_answer():
    from app.pipeline.verify_log import allowed_refs

    card = directorio.annotate(_card("requisito"), "11001")
    phone = next(x.telefono for x in card.conciliacion.gratuitos if x.telefono)
    digits = "".join(ch for ch in phone if ch.isdigit())[:7]
    assert any(p.startswith(digits) or digits in p for p in allowed_refs(card)[1])


def test_rows_outside_the_schema_are_rejected():
    with pytest.raises(ValidationError):
        directorio.Centro(id="cc:xx; drop", nombre="Centro", clase="privado_sin_animo_lucro", gratuito=False,
                          municipio="X", departamento="Y")
    with pytest.raises(ValidationError):
        directorio.Plataforma(id="x", nombre="x", entidad="x", url_radicacion="http://inseguro.com",
                              verificacion="oficial", datos={})


def test_the_template_names_a_free_center():
    from app.pipeline.compose import template_text

    card = directorio.annotate(_card("requisito"), "11001")
    first = card.conciliacion.gratuitos[0]
    assert f"Conciliar gratis: {first.nombre}" in template_text(card)
