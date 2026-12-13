"""Acciones de contacto de una sede: teléfonos listos para marcar, rutas y tarjeta de contacto (spec 07, contrato 1.4)."""
import csv
import glob
from pathlib import Path

import pytest

from app.pipeline import contacto
from app.schemas.models import Office

ROOT = Path(__file__).resolve().parents[3]


def marcar(texto, dane=None):
    return [(t.marcar, t.ext, t.tipo) for t in contacto.telefonos(texto, dane)]


@pytest.mark.parametrize("texto,dane,esperado", [
    ("(571)5941000", None, [("+576015941000", "", "fijo")]),                 # indicativo viejo -> 60X
    ("(574)8110629", None, [("+576048110629", "", "fijo")]),
    ("6017956999", None, [("+576017956999", "", "fijo")]),                   # ya en formato nuevo
    ("3808331", "11001", [("+576013808331", "", "fijo")]),                   # 7 dígitos: indicativo del departamento
    ("8251028", "76001", [("+576028251028", "", "fijo")]),
    ("3808331", None, []),                                                   # sin municipio no se adivina
    ("(1) 3808331", None, [("+576013808331", "", "fijo")]),
    ("310-2719206", None, [("+573102719206", "", "celular")]),
    ("(575)3106020636", None, [("+573106020636", "", "celular")]),          # indicativo delante de un celular
    ("01 8000 912345", None, [("018000912345", "", "linea_gratuita")]),
    ("155", None, [("155", "", "corto")]),
    ("No tiene", None, []),
    ("", None, []),
    ("NO REPORTA", None, []),
])
def test_normaliza_el_plan_de_marcacion(texto, dane, esperado):
    assert marcar(texto, dane) == esperado


def test_extension_va_en_el_enlace_con_coma():
    [t] = contacto.telefonos("3808331 EXT 67520/21/22", "11001")
    assert (t.ext, t.tel_url, t.texto) == ("67520", "tel:+576013808331,67520", "(601) 380 8331 ext. 67520")


def test_varios_numeros_y_el_segundo_hereda_la_ciudad():
    assert marcar("(575)6625772, 6629500") == [("+576056625772", "", "fijo"), ("+576056629500", "", "fijo")]
    assert marcar("(575)4232438 4232438") == [("+576054232438", "", "fijo")]  # repetido: uno solo
    assert len(contacto.telefonos("3001111111, 3002222222, 3003333333, 3004444444")) == contacto.MAX_TELEFONOS


def test_whatsapp_solo_en_celulares():
    cel, fijo = contacto.telefonos("3001234567 - 6044445566")
    assert cel.whatsapp_url == "https://wa.me/573001234567"
    assert fijo.whatsapp_url is None


def test_correo_url():
    assert contacto.correo_url("Atencion@ICBF.gov.co; otro@x.co") == "mailto:atencion@icbf.gov.co"
    assert contacto.correo_url("No tiene") == ""


def test_ruta_al_punto_si_es_exacta_y_a_la_direccion_si_es_aproximada():
    exacta = contacto.como_llegar("Comisaría", "Calle 45 # 13-16", "BOGOTÁ", 4.648954, -74.061462, "sede_oficial")
    assert exacta.precision == "exacta" and exacta.nota == ""
    assert exacta.transporte_publico.endswith("destination=4.648954%2C-74.061462&travelmode=transit")
    assert exacta.waze == "https://waze.com/ul?ll=4.648954,-74.061462&navigate=yes"
    aprox = contacto.como_llegar("Comisaría", "Carrera 3 # 4-5", "Villeta", 5.01, -74.47, "cabecera_municipal")
    assert aprox.precision == "aproximada" and aprox.nota
    assert "Carrera%203" in aprox.carro and "5.01" not in aprox.carro  # nunca manda al centro del pueblo
    assert contacto.como_llegar("X", "", "", None, None) is None   # sin punto, dirección ni municipio: no hay ruta
    assert "Villeta" in contacto.como_llegar("Comisaría", "", "Villeta", None, None).carro  # por nombre y municipio
    for modo in ("driving", "transit", "walking", "bicycling"):
        assert f"travelmode={modo}" in " ".join([exacta.carro, exacta.transporte_publico, exacta.a_pie, exacta.bicicleta])


def test_las_rutas_no_llevan_el_origen():
    r = contacto.como_llegar("X", "Calle 1", "Bogotá", 4.6, -74.0, "sede_oficial")
    assert all("origin" not in url for url in (r.carro, r.transporte_publico, r.a_pie, r.bicicleta, r.waze))


def test_completar_y_vcard():
    o = contacto.completar(Office(nombre="Comisaría de Familia, Chapinero", tipo="COM", direccion="Calle 45 # 13-16",
                                  telefono="(571)3808331 Ext. 120", correo="com@gov.co", horario="L-V 8-5",
                                  municipio="BOGOTÁ", lat=4.64, lon=-74.06, fuente="prueba"), "11001", "sede_oficial")
    assert o.telefonos[0].tel_url == "tel:+576013808331,120"
    assert o.correo_url == "mailto:com@gov.co" and o.mapa_url == o.como_llegar.ver_mapa
    assert o.vcard.startswith("BEGIN:VCARD\r\nVERSION:3.0\r\n") and o.vcard.endswith("END:VCARD\r\n")
    assert "FN:Comisaría de Familia\\, Chapinero" in o.vcard and "TEL;TYPE=WORK,VOICE:+576013808331,120" in o.vcard
    assert o.telefono == "(601) 380 8331 Ext. 120"  # siempre en el formato vigente


def test_cobertura_sobre_toda_la_matriz():
    """Con los datos reales: dos de cada tres sedes quedan con un botón de llamar y casi todas con ruta."""
    files = sorted(glob.glob(str(ROOT / "data/geo/salida/matriz_puntos_*.csv")))
    if not files:
        pytest.skip("sin matriz de sedes")
    rows = [r for f in files for r in csv.DictReader(open(f, encoding="utf-8-sig"))]
    con_tel = sum(1 for r in rows if contacto.telefonos(r["telefono"], r["codigo_dane"]))
    for r in rows:
        for t in contacto.telefonos(r["telefono"], r["codigo_dane"]):
            assert t.tel_url.startswith("tel:") and (t.tipo != "fijo" or len(t.marcar) == 13)
    con_ruta = sum(1 for r in rows if contacto.como_llegar(r["nombre"], r["direccion"], r["municipio"],
                                                          float(r["lat"]) if r["lat"] else None,
                                                          float(r["lon"]) if r["lon"] else None, r["precision"]))
    assert con_tel / len(rows) > 0.6
    assert con_ruta / len(rows) > 0.99


@pytest.mark.parametrize("texto,dane,esperado", [
    ("(571)5941000, 383030", "11001", "(601) 594 1000, 383030"),          # el de 6 dígitos no se adivina: queda
    ("2970200 Ext: 2362", "11001", "(601) 297 0200 Ext: 2362"),           # la extensión queda como viene
    ("(574)4165566, 4093440 Ext. 403000", "05001", "(604) 416 5566, (604) 409 3440 Ext. 403000"),
    ("(571)4377630, 3241900 Ext. 148001 a 148017, 148900", "11001",       # rangos y extensiones: intactos
     "(601) 437 7630, (601) 324 1900 Ext. 148001 a 148017, 148900"),
    ("Conmutador: 3808331 opción 2", "11001", "Conmutador: (601) 380 8331 opción 2"),
    ("310-2719206", None, "310 271 9206"),
    ("3808331", None, "3808331"),                                         # sin municipio no se convierte
    ("01 8000 912345", None, "01 8000 912 345"),
    ("155", None, "155"),
    ("+57 3183489982", None, "318 348 9982"),                             # sin prefijos sueltos
    ("57 (608) 7282091", None, "(608) 728 2091"),
    ("(3235873219", None, "323 587 3219"),
    ("NO REPORTA", None, "NO REPORTA"),
    ("", None, ""),
    ("3001111111, 3002222222, 3003333333, 3004444444", None,              # en el texto van todos, no solo 3
     "300 111 1111, 300 222 2222, 300 333 3333, 300 444 4444"),
])
def test_texto_vigente(texto, dane, esperado):
    assert contacto.texto_vigente(texto, dane) == esperado
    assert contacto.texto_vigente(esperado, dane) == esperado            # idempotente: convertir dos veces no cambia


def test_la_sede_y_el_centro_salen_con_el_telefono_convertido():
    sede = contacto.completar(Office(nombre="X", tipo="CC", telefono="(571)5941000", fuente="prueba"), "11001")
    assert sede.telefono == "(601) 594 1000" and sede.telefonos[0].texto == sede.telefono


def test_linea_nacional_sin_indicativo(monkeypatch):
    """Un número de 7 dígitos que la fuente pone en varias regiones no toma el indicativo del departamento."""
    monkeypatch.setattr(contacto, "SIN_INDICATIVO", {"4377630": "601", "5555555": None})
    assert marcar("4377630", "08001") == [("+576014377630", "", "fijo")]          # el que prueban los datos
    assert contacto.texto_vigente("4377630", "08001") == "(601) 437 7630"
    assert marcar("5555555", "08001") == [] and contacto.texto_vigente("5555555", "08001") == "5555555"
    assert marcar("(575)3301234, 5555555") == [("+576053301234", "", "fijo"), ("+576055555555", "", "fijo")]  # hereda


def test_la_lista_de_lineas_nacionales_viene_con_la_api():
    assert contacto.SIN_INDICATIVO.get("4377630") == "601"  # ICBF: aparece sin indicativo en todo el país


def test_los_datos_del_repo_ya_estan_en_el_formato_vigente():
    """Si alguien sube datos con el formato viejo, esto falla: corra scripts/normalizar_telefonos.py."""
    import json
    viejos = []
    for path in sorted(glob.glob(str(ROOT / "data" / "geo" / "salida" / "matriz_puntos_*.csv"))):
        for r in csv.DictReader(open(path, encoding="utf-8", newline="")):
            if contacto.texto_vigente(r["telefono"], r["codigo_dane"]) != r["telefono"]:
                viejos.append(r["telefono"])
    for r in json.loads((ROOT / "data" / "json" / "directorio_puertas.json").read_text(encoding="utf-8")):
        viejos += [v for k, v in r.items() if k.endswith("_telefono") and contacto.texto_vigente(v, r["codigo_dane"]) != v]
    assert viejos == [], f"{len(viejos)} teléfonos en formato viejo, p. ej. {viejos[:5]}"
