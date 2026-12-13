"""Directorio oficial de la Superintendencia de Notariado y Registro (SNR) -> snr_sedes.csv

Fuentes (oficiales, públicas, sin login):
  - https://www.supernotariado.gov.co/notarias/
    "Notarias": tarjetas con nombre, departamento, código DANE de la notaría (9 dígitos:
    5 del municipio + 4 del número), correo institucional, dirección, teléfono, horario y
    un enlace "Ubicación" a Google Maps con lat,lon (coordenada publicada por la SNR).
  - https://www.supernotariado.gov.co/oficinas-de-registro/
    "Oficinas de Registro": tabla con nombre de la oficina (ORIP), correo institucional,
    dirección, teléfono y horario. No trae departamento, código DANE ni coordenadas.
datos.gov.co no publica un directorio de notarías ni de ORIP (consultado el 2026-12-12:
solo hay conjuntos de actos, escrituras y activos de información).

No se guarda ningún nombre de notario, registrador ni funcionario (las páginas no los
traen en estas tablas). Los correos son los institucionales de la SNR.

Crudos: fuentes/snr_crudo/notarias.html y fuentes/snr_crudo/oficinas_de_registro.html
(si ya existen se reutilizan; con --descargar se vuelven a bajar).

Parte 1 (busqueda_otras.csv): las 13 sedes de pendientes_otras.csv (alcaldías, personerías,
Policía y un juzgado) buscadas a mano en los sitios oficiales; los datos verificados quedan en
la tabla BUSQUEDA_OTRAS de este script y los crudos/extractos en
fuentes/snr_crudo/busqueda_otras/. Ninguna fuente oficial trae coordenadas para esas sedes.

Uso:  python3 -I scripts/snr_descargar.py [--descargar]
"""
import csv
import html
import math
import os
import re
import sys
import unicodedata
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FUENTES = os.path.join(BASE, "fuentes")
CRUDO = os.path.join(FUENTES, "snr_crudo")
SALIDA = os.path.join(FUENTES, "snr_sedes.csv")
DIVIPOLA = os.path.join(FUENTES, "divipola_centroides.csv")
POBLADOS = os.path.join(FUENTES, "divipola_centros_poblados.csv")
LIMITE_KM = 15  # coordenada a más de esto del punto poblado más cercano del municipio = descartada

URL_NOT = "https://www.supernotariado.gov.co/notarias/"
URL_ORIP = "https://www.supernotariado.gov.co/oficinas-de-registro/"
FECHA = "2026-12-12"  # fecha de descarga (las páginas no traen fecha de corte)
LICENCIA = "Información pública (Ley 1712 de 2014)"
FUENTE = "Superintendencia de Notariado y Registro - supernotariado.gov.co"
COLS = ["fuente_id", "fuente", "codigo_entidad", "tipo", "nombre", "departamento", "municipio",
        "codigo_dane", "direccion", "telefono", "horario", "lat", "lon", "precision",
        "fecha_dato", "url_fuente", "licencia", "notas"]

# ORIP cuyo nombre no basta para hallar el municipio en DIVIPOLA (homónimos o nombre
# distinto). Se asignan a mano con el indicativo telefónico y la dirección publicada.
ORIP_MANUAL = {
    "ARMENIA": ("63001", "indicativo (6), Quindío"),
    "BOGOTA NORTE": ("11001", ""),
    "BOGOTA ZONA CENTRO": ("11001", ""),
    "BOGOTA ZONA SUR": ("11001", ""),
    "BOLIVAR (CAUCA)": ("19100", ""),
    "BUGA": ("76111", ""),
    "CALI": ("76001", ""),
    "CARTAGENA": ("13001", ""),
    "CONCEPCION": ("68207", "homónimo (Antioquia/Santander) sin teléfono publicado: se asigna "
                   "Concepción, Santander, sede de la ORIP; revisar"),
    "CUCUTA": ("54001", ""),
    "FLORENCIA": ("18001", "indicativo (8), Caquetá"),
    "JERICO": ("05368", "indicativo (4), Antioquia"),
    "LA UNION": ("52399", "homónimo (Antioquia/Nariño/Sucre/Valle) sin teléfono publicado: se "
                 "asigna La Unión, Nariño, sede de la ORIP; revisar"),
    "MEDELLIN NORTE": ("05001", ""),
    "MEDELLIN SUR": ("05001", ""),
    "MIRAFLORES": ("15455", "indicativo (608), Boyacá"),
    "MOMPOS": ("13468", ""),
    "PATIA EL BORDO": ("19532", ""),
    "PUERTO INIRIDA": ("94001", ""),
    "RIONEGRO": ("05615", "dirección en el C.C. La Convención, Rionegro (Antioquia)"),
    "RIOSUCIO": ("17614", "indicativo (6), Caldas"),
    "SABANALARGA": ("08638", "indicativo (5), Atlántico"),
    "SALAMINA": ("17653", "indicativo (6), Caldas"),
    "SALAZAR DE LAS PALMAS": ("54660", ""),
    "SAN ANDRES (SANTANDER)": ("68669", ""),
    "SAN ANDRES ISLA": ("88001", ""),
    "SAN MARTIN": ("50689", "homónimo (Cesar/Meta): teléfono 6487910 y sede de la ORIP en "
                   "San Martín, Meta; revisar"),
    "SANTA BARBARA": ("05679", "indicativo (4), Antioquia"),
    "SINCE": ("70742", ""),
    "TUMACO": ("52835", ""),
    "UBATE": ("25843", ""),
}


def decodificar(b):
    """UTF-8 con tramos sueltos en Windows-1252 (la página de ORIP mezcla ambos)."""
    out, i = [], 0
    while i < len(b):
        try:
            out.append(b[i:].decode("utf-8"))
            break
        except UnicodeDecodeError as e:
            out.append(b[i:i + e.start].decode("utf-8"))
            out.append(b[i + e.start:i + e.start + 1].decode("cp1252", errors="replace"))
            i = i + e.start + 1
    return "".join(out)


def bajar(url, archivo, forzar):
    ruta = os.path.join(CRUDO, archivo)
    if forzar or not os.path.exists(ruta):
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (datos abiertos)"})
        with urllib.request.urlopen(req, timeout=90) as r:
            data = r.read()
        os.makedirs(CRUDO, exist_ok=True)
        with open(ruta, "wb") as f:
            f.write(data)
    with open(ruta, "rb") as f:
        return decodificar(f.read())


def norm(s):
    s = unicodedata.normalize("NFD", s.upper())
    return re.sub(r"\s+", " ", "".join(c for c in s if unicodedata.category(c) != "Mn")).strip()


def limpio(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    s = s.replace(" ", " ").replace("�", "?")
    return re.sub(r"\s+", " ", s).strip(" ,;")


def km(lat1, lon1, lat2, lon2):
    p = math.pi / 180
    a = (math.sin((lat2 - lat1) * p / 2) ** 2 +
         math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(a))


def main():
    forzar = "--descargar" in sys.argv
    dv = {r["codigo_dane"]: r for r in csv.DictReader(open(DIVIPOLA, encoding="utf-8"))}
    por_nombre = {}
    for r in dv.values():
        por_nombre.setdefault(norm(r["municipio"]), []).append(r["codigo_dane"])

    poblados = {}
    with open(POBLADOS, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                poblados.setdefault(r["codigo_dane"], []).append((float(r["lat"]), float(r["lon"])))
            except (ValueError, TypeError):
                pass
    for c, r in dv.items():  # centroide municipal como respaldo
        if r.get("lat"):
            poblados.setdefault(c, []).append((float(r["lat"]), float(r["lon"])))

    filas, avisos = [], []

    # ---------------- Notarías ----------------
    t = bajar(URL_NOT, "notarias.html", forzar)
    for m in re.finditer(r"<div id='idnt\d+' class='module-tarjeta-govco card-notaria[^']*'"
                         r"[^>]*data-dep='([^']*)'(.*?)(?=<div id='idnt\d+' |\Z)", t, re.S):
        dep_web, b = m.group(1), m.group(2)
        nombre = limpio(re.search(r"<h4 class='capitalicel'>(.*?)</h4>", b, re.S).group(1))
        cod9 = re.search(r"Codigo DANE:\s*(\d+)", b)
        cod9 = cod9.group(1) if cod9 else ""
        txt = re.search(r"<p class='modal-text-govco'>(.*?)</p>", b, re.S)
        txt = txt.group(1) if txt else ""

        def campo(et):
            mm = re.search(r"<b>" + et + r":</b><br>(.*?)(?=<br><b>|$)", txt, re.S)
            return limpio(mm.group(1)) if mm else ""
        correo, direccion, tel, horario = (campo("Correo Electrónico"), campo("Dirección"),
                                           campo("Teléfono"), campo("Horario"))
        sabado = "Abre Sábado" in b
        mm = re.search(r"google\.com/maps\?q=(-?[\d.]+),\s*(-?[\d.]+)", b)
        lat = lon = ""
        notas = []
        dane = cod9[:5] if len(cod9) == 9 else ""
        r = dv.get(dane)
        if not r:
            avisos.append(f"Notaría sin DANE válido: {nombre} ({cod9})")
            notas.append(f"código DANE publicado {cod9 or 'vacío'} no está en DIVIPOLA")
        if mm:
            la, lo = float(mm.group(1)), float(mm.group(2))
            if -4.3 <= la <= 13.5 and -82 <= lo <= -66.8:
                # Control: distancia al punto poblado más cercano del mismo municipio
                # (cabecera o centro poblado DIVIPOLA). Varias fichas traen un punto
                # geocodificado en un municipio homónimo de otro departamento.
                d = min((km(la, lo, a, o) for a, o in poblados.get(dane, [])), default=None)
                if d is not None and d > LIMITE_KM:
                    notas.append(f"coordenada publicada ({la:.6f},{lo:.6f}) a {d:.0f} km del punto "
                                 f"poblado más cercano del municipio: descartada por inconsistente")
                else:
                    lat, lon = f"{la:.6f}", f"{lo:.6f}"
                    if d is not None and d > 5:
                        notas.append(f"coordenada a {d:.0f} km de la cabecera o centro poblado más cercano: revisar")
            else:
                notas.append(f"coordenada publicada ({mm.group(1)},{mm.group(2)}) fuera de Colombia: descartada")
        else:
            notas.append("la ficha no trae enlace de ubicación")
        if correo:
            notas.append(f"correo institucional: {correo}")
        if sabado:
            notas.append("la SNR la marca como 'Abre Sábado'")
        notas.append(f"código SNR {cod9}" if cod9 else "")
        filas.append({
            "fuente_id": f"SNR-NOT-{cod9 or len(filas)}", "fuente": FUENTE + " (Notarias)",
            "codigo_entidad": "NOT", "tipo": "Notaría", "nombre": f"Notaría {nombre.title()}",
            "departamento": r["departamento"] if r else limpio(dep_web).upper(),
            "municipio": r["municipio"] if r else "", "codigo_dane": dane if r else "",
            "direccion": direccion, "telefono": tel, "horario": horario,
            "lat": lat, "lon": lon, "precision": "sede_oficial" if lat else "",
            "fecha_dato": FECHA, "url_fuente": URL_NOT, "licencia": LICENCIA,
            "notas": "; ".join(n for n in notas if n)})

    # ---------------- ORIP ----------------
    t = bajar(URL_ORIP, "oficinas_de_registro.html", forzar)
    for m in re.finditer(r"<tr><td class='lettercap'>(.*?)</td><td>(.*?)</td>", t, re.S):
        nombre = limpio(m.group(1))
        b = m.group(2)

        def campo(et):
            mm = re.search(r"<b>" + et + r":</b><br>(.*?)(?=<br><b>|$)", b, re.S)
            return limpio(mm.group(1)) if mm else ""
        correo, direccion, tel, horario = (campo("Correo Electrónico"), campo("Dirección"),
                                           campo("Teléfono"), campo("Horario"))
        if nombre.lower() == "sin dato" or not (correo or direccion):
            avisos.append(f"ORIP omitida (fila vacía en la fuente): {nombre}")
            continue
        notas = []
        if nombre in ORIP_MANUAL:
            dane, nota = ORIP_MANUAL[nombre]
            notas.append("municipio asignado a mano" + (f": {nota}" if nota else ""))
        else:
            cand = por_nombre.get(norm(nombre), [])
            if len(cand) == 1:
                dane = cand[0]
            else:
                dane = ""
                avisos.append(f"ORIP sin municipio: {nombre} -> {cand}")
                notas.append("municipio no identificado")
        r = dv.get(dane)
        if correo:
            notas.append(f"correo institucional: {correo}")
        notas.append("la fuente no trae coordenadas")
        slug = re.sub(r"[^A-Z0-9]+", "-", norm(nombre)).strip("-")
        filas.append({
            "fuente_id": f"SNR-ORIP-{slug}", "fuente": FUENTE + " (Oficinas de Registro)",
            "codigo_entidad": "ORIP", "tipo": "Oficina de Registro de Instrumentos Públicos",
            "nombre": f"Oficina de Registro de Instrumentos Públicos de {nombre.title()}",
            "departamento": r["departamento"] if r else "", "municipio": r["municipio"] if r else "",
            "codigo_dane": dane if r else "", "direccion": direccion, "telefono": tel,
            "horario": horario, "lat": "", "lon": "", "precision": "", "fecha_dato": FECHA,
            "url_fuente": URL_ORIP, "licencia": LICENCIA, "notas": "; ".join(notas)})

    with open(SALIDA, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(filas)

    for cod in ("NOT", "ORIP"):
        sub = [x for x in filas if x["codigo_entidad"] == cod]
        print(f"{cod}: {len(sub)} filas | con dirección {sum(1 for x in sub if x['direccion'])} | "
              f"con coordenadas {sum(1 for x in sub if x['lat'])} | con DANE "
              f"{sum(1 for x in sub if x['codigo_dane'])} | municipios "
              f"{len({x['codigo_dane'] for x in sub if x['codigo_dane']})}")
    print("municipios cubiertos (total):", len({x["codigo_dane"] for x in filas if x["codigo_dane"]}))
    for a in avisos:
        print("AVISO:", a)
    print("->", SALIDA)



# ---------------------------------------------------------------------------
# Parte 1: sedes de pendientes_otras.csv (verificadas a mano el 2026-12-12)
# ---------------------------------------------------------------------------
PENDIENTES = os.path.join(FUENTES, "pendientes_otras.csv")
SALIDA_P1 = os.path.join(FUENTES, "busqueda_otras.csv")
# (codigo_dane, codigo_entidad): tipo, nombre, direccion, telefono, horario, fecha_dato, url, fuente, notas
BUSQUEDA_OTRAS = {
    ("05501", "POL"): (
        "Subestación de Policía", "Subestación de Policía Llanadas (Olaya)",
        "Calle 12 No. 10-03 María Auxiliadora, corregimiento Llanadas", "8551040", "", FECHA,
        "https://www.policia.gov.co/directorio/subestacion-policia-llanadas",
        "Policía Nacional - Directorio (policia.gov.co)",
        "El directorio de la Policía no publica unidad en la cabecera de Olaya; la unidad del "
        "municipio es la subestación del corregimiento Llanadas (DIVIPOLA 05501001, Olaya), "
        "adscrita a la Estación Santa Fe de Antioquia (Distrito Diez). No trae horario."),
    ("19290", "ALC"): (
        "Alcaldía", "Alcaldía Municipal de Florencia (Cauca)",
        "Carrera 3 # 3-34 Barrio El Centro", "(+57) 3235600891",
        "Martes a viernes 8:00 a. m. a 12:00 p. m. y 1:00 p. m. a 6:00 p. m.; sábados 7:00 a. m. a 3:00 p. m.",
        "2026-12-05", "https://www.florencia-cauca.gov.co/", "Alcaldía de Florencia (Cauca) - sitio oficial",
        "correo institucional: alcaldia@florencia-cauca.gov.co"),
    ("25258", "PER"): (
        "Personería", "Personería Municipal de El Peñón (Cundinamarca)",
        "Calle 4 No. 2-19", "3209596223", "Lunes a viernes 8:00 a. m. a 5:00 p. m.", "2025-08-22",
        "https://www.elpenon-cundinamarca.gov.co/alcaldia/personeria-municipal-712744",
        "Alcaldía de El Peñón (Cundinamarca) - directorio de entes de control",
        "correo institucional: personeria@elpenon-cundinamarca.gov.co"),
    ("27493", "POL"): (
        "Subestación de Policía", "Subestación de Policía Belén de Bajirá", "", "", "", FECHA,
        "https://www.policia.gov.co/directorio/subestacion-policia-belen-bajira",
        "Policía Nacional - Directorio (policia.gov.co)",
        "La Policía la adscribe a la Estación Mutatá (Distrito Cuatro Mutatá, unidad Urabá); el "
        "directorio no publica dirección, teléfono ni horario. La alcaldía de Nuevo Belén de Bajirá "
        "(belendebajira-choco.gov.co) tampoco publica la sede de la Policía."),
    ("52083", "ALC"): (
        "Alcaldía", "Alcaldía Municipal de Belén (Nariño)", "Carrera 2 con Calle 5 (esquina)",
        "3166185585 / 3215229425",
        "Lunes a jueves 8:00 a. m. a 1:00 p. m. y 2:00 p. m. a 5:00 p. m.; viernes 8:00 a. m. a 3:00 p. m.",
        "2026-12-02", "https://www.belen-narino.gov.co/", "Alcaldía de Belén (Nariño) - sitio oficial",
        "dirección publicada: 'Carrera 2da - Calle 5ta (Esquina)'; correo institucional: alcaldia@belen-narino.gov.co"),
    ("52399", "PER"): (
        "Personería", "Personería Municipal de La Unión (Nariño)", "Calle 12 # 1-20 Barrio San Carlos",
        "3169864560",
        "Martes a viernes 8:00 a. m. a 1:00 p. m. y 3:00 p. m. a 6:00 p. m.; sábados 7:00 a. m. a 1:00 p. m.",
        "2026-07-29", "https://personerialaunion-narino.gov.co/", "Personería de La Unión (Nariño) - sitio oficial",
        "correo institucional: personeriamunicipal@launion-narino.gov.co. Ojo: personerialaunion.gov.co "
        "es la de La Unión (Sucre)"),
    ("52399", "JCM"): (
        "Juzgado promiscuo municipal", "Juzgado 002 Promiscuo Municipal de La Unión (Nariño)",
        "Carrera 1 # 11-55 Barrio San Antonio, Palacio de Justicia", "7264112",
        "Lunes a viernes 8:00 a. m. a 1:00 p. m. y 2:00 p. m. a 5:00 p. m.", FECHA,
        "https://www.ramajudicial.gov.co/web/juzgado-002-promiscuo-municipal-de-la-union",
        "Rama Judicial - micrositio del despacho (ramajudicial.gov.co)",
        "Dirección y teléfono del micrositio de la Rama; horario y 'Palacio de Justicia, piso 2' según "
        "el directorio de entidades de la alcaldía (launion-narino.gov.co, 2026-07-02). También existe "
        "el Juzgado 001 Promiscuo Municipal de La Unión; su sede no se verificó."),
    ("68615", "PER"): (
        "Personería", "Personería Municipal de Rionegro (Santander)", "Carrera 12 # 10-23", "3107923555",
        "Lunes a viernes 8:30 a. m. a 5:30 p. m.", FECHA,
        "https://www.rionegro-santander.gov.co/tema/directorio-institucional/entes-de-control",
        "Alcaldía de Rionegro (Santander) - directorio institucional", ""),
    ("76606", "ALC"): (
        "Alcaldía", "Alcaldía Municipal de Restrepo (Valle del Cauca)", "Carrera 11 No. 9-47 Barrio El Centro",
        "+57 3183489982",
        "Lunes a jueves 7:30 a. m. a 12:00 m y 1:30 p. m. a 6:00 p. m.; viernes 7:30 a. m. a 12:00 m y 1:30 p. m. a 5:00 p. m.",
        FECHA, "https://www.restrepo-valle.gov.co/", "Alcaldía de Restrepo (Valle) - sitio oficial",
        "código postal 760540; correo institucional: contactenos@restrepo-valle.gov.co"),
    ("86760", "PER"): (
        "Personería", "Personería Municipal de Santiago (Putumayo)", "Carrera 6 No. 4-25 Barrio San Luis Beltrán",
        "3203656114", "Lunes a viernes 8:00 a. m. a 12:00 m y 2:00 p. m. a 6:00 p. m.", "2026-07-29",
        "https://www.personeriasantiago-putumayo.gov.co/", "Personería de Santiago (Putumayo) - sitio oficial",
        "correo institucional: contactenos@personeriasantiago-putumayo.gov.co"),
    ("88001", "ALC"): (
        "Gobernación (cumple funciones de alcaldía)",
        "Gobernación del Archipiélago de San Andrés, Providencia y Santa Catalina",
        "Avenida Francisco Newball No. 6-30, Edificio Coral Palace", "+57 8 5130801",
        "Lunes a viernes 8:00 a. m. a 12:00 p. m. y 2:00 p. m. a 6:00 p. m.", FECHA,
        "https://www.sanandres.gov.co/", "Gobernación de San Andrés - sitio oficial",
        "La isla de San Andrés no tiene alcaldía: la administra directamente la Gobernación del "
        "departamento (NIT 892400038-2, código DANE 88001)."),
    ("88001", "PER"): (
        "Defensoría del Pueblo (regional)", "Defensoría del Pueblo - Regional San Andrés, Providencia y Santa Catalina",
        "Diagonal Catedral Sagrada Familia vía San Luis No. 13-126, North End (Bill Taylor Hill)",
        "3108539485 / (601) 314 4000 / 01 8000 914 814",
        "8:00 a. m. a 12:00 p. m. y 2:00 p. m. a 6:00 p. m.", FECHA,
        "https://www.defensoria.gov.co/directorio-de-dependencias", "Defensoría del Pueblo - directorio de dependencias",
        "No se encontró personería para la isla de San Andrés (no es municipio; Providencia sí tiene "
        "personería municipal). Se anota la Defensoría Regional como entidad del Ministerio Público con "
        "sede en la isla; no reemplaza legalmente a la personería. La página avisa suspensión temporal "
        "de la atención presencial (atención virtual y celular 3108539485). Correo institucional: "
        "sanandres@defensoria.gov.co"),
    ("94343", "POL"): (
        "Estación de Policía", "Estación de Policía Barrancominas", "", "", "", FECHA,
        "https://www.policia.gov.co/ciudades/barranco-minas", "Policía Nacional (policia.gov.co)",
        "policia.gov.co tiene página de Barranco Minas (Departamento de Policía Guainía) con noticias, "
        "pero su directorio no publica dirección, teléfono ni horario. Nota: Barrancominas ya no es "
        "área no municipalizada: la Gobernación del Guainía lo anunció como municipio (código DANE "
        "94343) y tiene alcaldía (barrancominas-guainia.gov.co: 'Centro, Barrancominas', tel. "
        "+57 3203025053, lunes a viernes 8:00-12:00 y 2:00-6:00)."),
}


def parte1():
    dv = {r["codigo_dane"]: r for r in csv.DictReader(open(DIVIPOLA, encoding="utf-8"))}
    filas = []
    with open(PENDIENTES, encoding="utf-8") as f:
        for i, p in enumerate(csv.DictReader(f), 1):
            clave = (p["codigo_dane"].zfill(5), p["codigo_entidad"])
            d = BUSQUEDA_OTRAS.get(clave)
            r = dv.get(clave[0], {})
            if not d:
                filas.append({"fuente_id": f"P1-{clave[0]}-{clave[1]}", "codigo_entidad": clave[1],
                              "nombre": p["entidad"], "codigo_dane": clave[0],
                              "departamento": r.get("departamento", p["departamento"]),
                              "municipio": r.get("municipio", p["municipio"]),
                              "notas": "sin sede encontrada en fuentes oficiales"})
                continue
            tipo, nombre, dirc, tel, hor, fecha, url, fuente, notas = d
            filas.append({
                "fuente_id": f"P1-{clave[0]}-{clave[1]}", "fuente": fuente, "codigo_entidad": clave[1],
                "tipo": tipo, "nombre": nombre, "departamento": r.get("departamento", p["departamento"]),
                "municipio": r.get("municipio", p["municipio"]), "codigo_dane": clave[0],
                "direccion": dirc, "telefono": tel, "horario": hor, "lat": "", "lon": "",
                "precision": "", "fecha_dato": fecha, "url_fuente": url, "licencia": LICENCIA,
                "notas": (notas + "; " if notas else "") + "la fuente no trae coordenadas"})
    with open(SALIDA_P1, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS, restval="")
        w.writeheader()
        w.writerows(filas)
    print(f"Parte 1: {len(filas)} filas | con dirección {sum(1 for x in filas if x.get('direccion'))} "
          f"| con coordenadas 0 -> {SALIDA_P1}")


if __name__ == "__main__":
    parte1()
    main()
