"""Descarga el directorio oficial de unidades de la Policía Nacional.

Fuentes:
  1. https://www.policia.gov.co/directorio  (vista Drupal pública, 10 por página)
     tipos: Estación (3026), Subestación (3027), CAI (3028), Puesto de Policía (3030)
  2. datos.gov.co jwvi-unqh "Directorio de cuadrantes de Metropolitanas y
     Departamentos de Policía" (DIPON, 2020): unidad/CAI por municipio + celular.

Uso:
  python3 -I policia_descargar.py descargar   # baja crudos a fuentes/policia_crudo/
  python3 -I policia_descargar.py complementar  # repasa por unidad (paginación inestable)
  python3 -I policia_descargar.py normalizar  # arma fuentes/policia_estaciones.csv
Solo biblioteca estándar (se corre con -I).
"""
import csv
import gzip
import html
import json
import re
import sys
import time
import unicodedata
import urllib.request
from datetime import date
from pathlib import Path

GEO = Path(__file__).resolve().parent.parent
CRUDO = GEO / "fuentes" / "policia_crudo"
SALIDA = GEO / "fuentes" / "policia_estaciones.csv"
DIVIPOLA = GEO / "fuentes" / "divipola_centroides.csv"

BASE = "https://www.policia.gov.co/directorio"
TIPOS = {"3026": "Estación", "3027": "Subestación", "3028": "CAI", "3030": "Puesto de Policía"}
UA = "Mozilla/5.0 (datos abiertos; hackaton GovTech)"
JWVI = "https://www.datos.gov.co/resource/jwvi-unqh.json?$limit=50000"
JWVI_META = "https://www.datos.gov.co/api/views/jwvi-unqh.json"


def get(url, intentos=4):
    for i in range(intentos):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as e:  # noqa: BLE001
            print("  reintento", i + 1, url, e, file=sys.stderr)
            time.sleep(3 * (i + 1))
    raise RuntimeError("no se pudo bajar " + url)


def limpiar(s):
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def parsear_pagina(s):
    filas = []
    for bloque in s.split('<div class="elemeto-directorio">')[1:]:
        bloque = bloque.split("Peticiones, Quejas")[0]
        m = re.search(r'<div class="titulo">\s*<a href="([^"]+)"[^>]*>(.*?)</a>', bloque, re.S)
        fila = {"slug": m.group(1) if m else "", "titulo": limpiar(m.group(2)) if m else ""}
        for lab, val in re.findall(r"<b>([^<]+?)\s*:\s*</b>(.*?)</p>", bloque, re.S):
            fila[limpiar(lab)] = limpiar(val)
        filas.append(fila)
    return filas


def descargar():
    CRUDO.mkdir(parents=True, exist_ok=True)
    hoy = date.today().isoformat()
    for tid, nombre in TIPOS.items():
        filas, paginas = [], []
        p = 0
        while True:
            url = f"{BASE}?field_tipo_de_directorio_target_id={tid}&page={p}"
            s = get(url)
            f = parsear_pagina(s)
            if not f:
                break
            paginas.append({"url": url, "html": s[s.find('<div class="view-content">'):s.find('<nav role="navigation" aria-labelledby="pagination-heading">')]})
            for x in f:
                x["tipo_filtro"] = nombre
                x["pagina"] = p
            filas += f
            print(nombre, "página", p, "acumulado", len(filas))
            p += 1
            time.sleep(0.4)
        (CRUDO / f"policia_gov_directorio_{tid}.json").write_text(
            json.dumps({"fuente": BASE, "tipo": nombre, "descargado": hoy, "filas": filas}, ensure_ascii=False, indent=1),
            encoding="utf-8")
        with gzip.open(CRUDO / f"policia_gov_directorio_{tid}_html.json.gz", "wt", encoding="utf-8") as g:
            json.dump(paginas, g, ensure_ascii=False)
    (CRUDO / "datosgov_jwvi-unqh.json").write_text(get(JWVI), encoding="utf-8")
    (CRUDO / "datosgov_jwvi-unqh_metadata.json").write_text(get(JWVI_META), encoding="utf-8")
    print("listo")


def complementar():
    """La paginación del sitio no es estable (salen repetidos y se saltan filas).
    Se vuelve a pedir cada tipo filtrado por unidad (listas cortas) y se suman los que falten."""
    s = get(BASE)
    sel = re.search(r'name="field_directorio_unidad_target_id_entityreference_filter"[^>]*>(.*?)</select>', s, re.S).group(1)
    unidades = [(v, limpiar(t)) for v, t in re.findall(r'<option value="(\d+)"[^>]*>([^<]*)', sel)]
    for tid, nombre in TIPOS.items():
        p = CRUDO / f"policia_gov_directorio_{tid}.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        vistos = {r["slug"] for r in d["filas"]}
        nuevos = 0
        for uid, uname in unidades:
            pg = 0
            while True:
                url = (f"{BASE}?field_tipo_de_directorio_target_id={tid}"
                       f"&field_directorio_unidad_target_id_entityreference_filter={uid}&page={pg}")
                f = parsear_pagina(get(url))
                if not f:
                    break
                for x in f:
                    if x["slug"] not in vistos:
                        x["tipo_filtro"], x["pagina"] = nombre, f"unidad {uid} p{pg}"
                        d["filas"].append(x)
                        vistos.add(x["slug"])
                        nuevos += 1
                pg += 1
                time.sleep(0.3)
                if len(f) < 10:
                    break
        d["complementado_por_unidad"] = date.today().isoformat()
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        print(nombre, "nuevos por unidad:", nuevos, "total filas:", len(d["filas"]), "únicos:", len(vistos))


# ---------------------------------------------------------------- normalizar
def norm(s):
    s = unicodedata.normalize("NFD", (s or "").upper())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^A-Z0-9() -]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


# Unidad de policía (departamento o metropolitana, nombre normalizado) -> departamento DIVIPOLA.
# "" = unidad que cruza departamentos (se busca el municipio en todo el país).
UNIDAD_DEPTO = {
    "AMAZONAS": "AMAZONAS", "ANTIOQUIA": "ANTIOQUIA", "VALLE DE ABURRA": "ANTIOQUIA", "URABA": "",
    "ARAUCA": "ARAUCA", "ATLANTICO": "ATLÁNTICO", "BARRANQUILLA": "ATLÁNTICO", "BOGOTA": "BOGOTÁ, D.C.",
    "BOLIVAR": "BOLÍVAR", "CARTAGENA": "BOLÍVAR", "BOYACA": "BOYACÁ", "TUNJA": "BOYACÁ",
    "CALDAS": "CALDAS", "MANIZALES": "CALDAS", "CAQUETA": "CAQUETÁ", "CASANARE": "CASANARE",
    "CAUCA": "CAUCA", "POPAYAN": "CAUCA", "CESAR": "CESAR", "VALLEDUPAR": "CESAR", "CHOCO": "CHOCÓ",
    "CORDOBA": "CÓRDOBA", "MONTERIA": "CÓRDOBA", "CUNDINAMARCA": "CUNDINAMARCA", "GUAINIA": "GUAINÍA",
    "GUAVIARE": "GUAVIARE", "HUILA": "HUILA", "NEIVA": "HUILA", "LA GUAJIRA": "LA GUAJIRA", "GUAJIRA": "LA GUAJIRA",
    "MAGDALENA": "MAGDALENA", "SANTA MARTA": "MAGDALENA", "MAGDALENA MEDIO": "", "META": "META",
    "VILLAVICENCIO": "META", "NARINO": "NARIÑO", "PASTO": "NARIÑO", "TUMACO": "NARIÑO",
    "NORTE DE SANTANDER": "NORTE DE SANTANDER", "CUCUTA": "NORTE DE SANTANDER", "PUTUMAYO": "PUTUMAYO",
    "QUINDIO": "QUINDÍO", "RISARALDA": "RISARALDA", "PEREIRA": "RISARALDA",
    "SAN ANDRES": "ARCHIPIÉLAGO DE SAN ANDRÉS, PROVIDENCIA Y SANTA CATALINA",
    "SAN ANDRES Y PROVIDENCIA": "ARCHIPIÉLAGO DE SAN ANDRÉS, PROVIDENCIA Y SANTA CATALINA",
    "SANTANDER": "SANTANDER", "BUCARAMANGA": "SANTANDER", "SUCRE": "SUCRE", "SINCELEJO": "SUCRE",
    "TOLIMA": "TOLIMA", "IBAGUE": "TOLIMA", "VALLE": "VALLE DEL CAUCA", "VALLE DEL CAUCA": "VALLE DEL CAUCA",
    "CALI": "VALLE DEL CAUCA", "SANTIAGO DE CALI": "VALLE DEL CAUCA", "VAUPES": "VAUPÉS", "VICHADA": "VICHADA",
}
# Metropolitanas: municipio núcleo, solo como último recurso (estaciones con nombre de barrio/comuna)
METRO_NUCLEO = {
    "VALLE DE ABURRA": "MEDELLIN", "BARRANQUILLA": "BARRANQUILLA", "BOGOTA": "BOGOTA D C",
    "CARTAGENA": "CARTAGENA DE INDIAS", "TUNJA": "TUNJA", "MANIZALES": "MANIZALES", "POPAYAN": "POPAYAN",
    "VALLEDUPAR": "VALLEDUPAR", "MONTERIA": "MONTERIA", "NEIVA": "NEIVA", "SANTA MARTA": "SANTA MARTA",
    "VILLAVICENCIO": "VILLAVICENCIO", "PASTO": "PASTO", "CUCUTA": "SAN JOSE DE CUCUTA", "PEREIRA": "PEREIRA",
    "BUCARAMANGA": "BUCARAMANGA", "SINCELEJO": "SINCELEJO", "IBAGUE": "IBAGUE", "CALI": "SANTIAGO DE CALI",
    "SANTIAGO DE CALI": "SANTIAGO DE CALI",
}
# Alias revisados a mano. Clave: nombre normalizado en la fuente -> nombre normalizado DIVIPOLA.
# Los de corregimientos salen de la propia fuente jwvi-unqh ("MUNICIPIO (CABECERA)") o son cabeceras conocidas.
ALIAS_MPIO = {
    "BOGOTA": "BOGOTA D C", "CARTAGENA": "CARTAGENA DE INDIAS", "CUCUTA": "SAN JOSE DE CUCUTA",
    "CALI": "SANTIAGO DE CALI", "TUMACO": "SAN ANDRES DE TUMACO", "BUGA": "GUADALAJARA DE BUGA",
    "MOMPOX": "SANTA CRUZ DE MOMPOX", "MOMPOS": "SANTA CRUZ DE MOMPOX", "TOLU": "SANTIAGO DE TOLU",
    "SINCE": "SAN LUIS DE SINCE", "GUICAN": "GUICAN DE LA SIERRA", "TOLUVIEJO": "SAN JOSE DE TOLUVIEJO",
    "TOLU VIEJO": "SAN JOSE DE TOLUVIEJO", "UBATE": "VILLA DE SAN DIEGO DE UBATE", "CHIBOLO": "CHIVOLO",
    "SANTAFE": "SANTA FE DE ANTIOQUIA", "SANTAFE DE ANTIOQUIA": "SANTA FE DE ANTIOQUIA",
    "CAROLINA DEL PRINCIPE": "CAROLINA", "DON MATIAS": "DONMATIAS", "ITSMINA": "ISTMINA",
    "SAN JACINTO DEL C": "SAN JACINTO DEL CAUCA", "TALAIGUANUEVO": "TALAIGUA NUEVO",
    "CERRO SAN ANTONIO": "CERRO DE SAN ANTONIO", "SAN SEBASTIAN DE BUENA VISTA": "SAN SEBASTIAN DE BUENAVISTA",
    "VISTA HERMOSA": "VISTAHERMOSA", "VILLA HERMOSA": "VILLAHERMOSA", "SAN JOSE DE ALBAN": "ALBAN",
    "TABLON DE GOMEZ": "EL TABLON DE GOMEZ", "PRIMAVERA": "LA PRIMAVERA", "RETORNO": "EL RETORNO",
    "SAN JOSE DE GUAVIARE": "SAN JOSE DEL GUAVIARE", "PTO SALGAR": "PUERTO SALGAR",
    "SAN ANTONIO DE PALMITOS": "PALMITO", "PIOJ0": "PIOJO", "SAN BERNANRDO": "SAN BERNARDO",
    "SAN ESTANISLAO DE KOSTKA": "SAN ESTANISLAO", "PIENDAMO": "PIENDAMO - TUNIA", "CARMEN DE ATRATO": "EL CARMEN DE ATRATO",
    # corregimiento/cabecera -> municipio (según jwvi-unqh o cabecera municipal)
    "EL BORDO": "PATIA", "EL DIFICIL": "ARIGUANI", "PRADO SEVILLA": "ZONA BANANERA", "LA DORADA": "SAN MIGUEL",
    "ANDAGOYA": "MEDIO SAN JUAN", "DOCORDO": "EL LITORAL DEL SAN JUAN", "PIZARRO": "BAJO BAUDO",
    "PUERTO MELUK": "MEDIO BAUDO", "SANTA RITA": "RIO IRO", "PAIMADO": "RIO QUITO", "RIO QUITO PAIMADO": "RIO QUITO",
    "ANIMAS": "UNION PANAMERICANA", "YUTO": "ATRATO", "PIE DE PATO": "ALTO BAUDO", "BETE": "MEDIO ATRATO",
    "MANAGRU": "EL CANTON DEL SAN PABLO", "BERRUECOS": "ARBOLEDA", "PIEDRANCHA": "MALLAMA",
    "SALAHONDA": "FRANCISCO PIZARRO", "BOCAS DE SATINGA": "OLAYA HERRERA", "SOTOMAYOR": "LOS ANDES",
    "GENOVA": "COLON", "ISCUANDE": "SANTA BARBARA", "GUACHAVEZ": "SANTACRUZ", "CASCAJAL": "BUENAVENTURA",
    "AEROPUERTO ALFONSO BONILLA ARAGON DEVAL": "PALMIRA", "DARIEN": "CALIMA", "CAZUCA": "SOACHA",
    "SAN ANTONIO DE GETUCHA": "MILAN", "BRUSELAS": "PITALITO", "XI CAQUEZA": "CAQUEZA", "CAMBAO": "SAN JUAN DE RIOSECO",
}
# Unidades que cruzan departamentos: departamentos donde buscar y alias propios de la unidad
UNIDAD_MULTI = {
    "MAGDALENA MEDIO": ["ANTIOQUIA", "BOYACA", "SANTANDER", "BOLIVAR"],
    "URABA": ["ANTIOQUIA", "CHOCO", "CORDOBA"],
}
ALIAS_UNIDAD = {"MAGDALENA MEDIO": {"SANTA ROSA": "SANTA ROSA DEL SUR"}}
ALIAS_MPIO["LA HORMIGA"] = "VALLE DEL GUAMUEZ"
PREFIJO = re.compile(
    r"^(EESTACION|SUBESTACIONDE|SUBESTACION|SUESTACION|ESTACIONDE|ESTACION|ESTACIO|ECION|PUESTO DE CONTROL|PUESTO|CAI|"
    r"COMANDO DE ATENCION INMEDIATA)( DE)?( DE)?( POL\w*)?( DE| DEL)? ")


def cargar_divipola():
    idx, por_depto, por_nombre = {}, {}, {}
    with open(DIVIPOLA, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            d = norm(r["departamento"])
            m0 = norm(r["municipio"])
            for m in dict.fromkeys([m0.replace("(", "").replace(")", ""), re.sub(r"\s*\(.*\)", "", m0).strip()]):
                idx[(d, m)] = r
                por_depto.setdefault(d, {})[m] = r
                por_nombre.setdefault(m, []).append(r)
    return idx, por_depto, por_nombre


def candidatos(nombre, recortes=True):
    """Variantes del nombre de municipio, de la más literal a la más recortada."""
    n = norm(nombre)
    n = PREFIJO.sub("", n).strip()
    n = re.sub(r"^DISTRITO( [IVX]+| \d+| UNO| DOS| TRES| CUATRO| CINCO| SEIS)?( DE)?( POLICIA)? ", "", n)
    n = re.sub(r" SUR DE BOLIVAR$", " DEL SUR", n)
    n = re.sub(r" - .*$| BASE DE DISTRITO$", "", n).strip()
    out = []
    dentro = re.findall(r"\(([^)]*)\)", n)
    fuera = re.sub(r"\([^)]*\)", " ", n)
    fuera = re.sub(r"\s+", " ", fuera).strip()
    for base in [n.replace("(", " ").replace(")", " ")] + [fuera] + dentro:
        base = re.sub(r"\s+", " ", base).strip()
        out.append(base)
        out.append(re.sub(r" (CENTRO|URBANA|RURAL|CABECERA|META)$", "", base))
        w = base.split()
        for k in (range(len(w) - 1, 0, -1) if recortes else []):  # recortes por la derecha (ARBOLEDA BERRUECOS -> ARBOLEDA)
            out.append(" ".join(w[:k]))
        for k in (range(1, len(w)) if recortes else []):  # recortes por la izquierda (MALLAMA PIEDRANCHA -> PIEDRANCHA)
            out.append(" ".join(w[k:]))
    return [x for x in dict.fromkeys(out) if x and len(x) > 2]


def resolver(depto, nombre, idx, por_depto, por_nombre, nacional=False, estricto=False, ukey=""):
    """estricto=2: solo nombre completo exacto (nombres de CAI/subestación/puesto).
    estricto=1: sin recortes de palabras (estaciones de metropolitanas, que suelen llevar nombre de barrio)."""
    cands = candidatos(nombre, recortes=not estricto)
    if not cands:
        return None
    if ukey in UNIDAD_MULTI:
        munis = {}
        for dd in UNIDAD_MULTI[ukey]:
            for m, r in por_depto.get(dd, {}).items():
                munis[m] = None if m in munis else r  # None = nombre repetido entre departamentos
        munis = {m: r for m, r in munis.items() if r is not None}
    else:
        munis = por_depto.get(depto, {})
    alias = dict(ALIAS_MPIO, **ALIAS_UNIDAD.get(ukey, {}))
    # 1. exacto dentro del departamento (primero el nombre tal cual, luego el alias); el nombre completo primero
    for c in cands:
        if c in ALIAS_UNIDAD.get(ukey, {}):
            c = alias[c]
        if c in munis:
            return munis[c]
        if alias.get(c) in munis:
            return munis[alias[c]]
    full = [alias.get(c, c) for c in cands[:2]]
    if estricto == 2:  # solo diferencia de artículo (PEDRERA -> LA PEDRERA)
        for c in full:
            hits = [m for m in munis if re.sub(r"^(EL|LA|LOS|LAS) ", "", m) == re.sub(r"^(EL|LA|LOS|LAS) ", "", c)]
            if len(hits) == 1:
                return munis[hits[0]]
        return None
    # 2. variante de artículo o complemento única en el departamento (COCUY -> EL COCUY, URE -> SAN JOSE DE URE)
    for c in full:
        hits = [m for m in munis if m.endswith(" " + c) or m.startswith(c + " ") or c.endswith(" " + m)]
        if len(hits) == 1:
            return munis[hits[0]]
    # 3. errata cercana en el departamento
    import difflib
    for c in full:
        hits = difflib.get_close_matches(c, list(munis), n=2, cutoff=0.86)
        if len(hits) == 1 or (len(hits) == 2 and difflib.SequenceMatcher(None, c, hits[0]).ratio() > 0.95):
            return munis[hits[0]]
    # 4. unidad que cruza departamentos o sin departamento: nombre único en el país
    if nacional or not depto:
        for c in full:
            if len(por_nombre.get(c, [])) == 1:
                return por_nombre[c][0]
    return None


def unidad_a_depto(unidad):
    u = norm(unidad)
    u = re.sub(r"^(DEPARTAMENTO|POLICIA METROPOLITANA|METROPOLITANA)( DE)?( POLICIA)?( DE| DEL)? ", "", u)
    u = re.sub(r"^(DE|DEL) ", "", u).strip()
    return u, norm(UNIDAD_DEPTO.get(u, ""))


LIC_PONAL = "Información pública (Ley 1712 de 2014); el sitio no declara licencia"


def normalizar():
    idx, por_depto, por_nombre = cargar_divipola()
    filas, sin_casar = [], {}
    hoy = date.today().isoformat()

    def fila_base(**kw):
        base = {"codigo_entidad": "POL", "lat": "", "lon": "", "precision": "sin_coordenada"}
        base.update(kw)
        return base

    # ---- 1. policia.gov.co/directorio
    for tid, tipo in TIPOS.items():
        p = CRUDO / f"policia_gov_directorio_{tid}.json"
        if not p.exists():
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        vistos = set()
        for r in d["filas"]:
            if r["slug"] in vistos:
                continue
            vistos.add(r["slug"])
            unidad_txt = r.get("Unidad", "")
            ukey, depto = unidad_a_depto(unidad_txt)
            metro = ukey in METRO_NUCLEO
            # pistas de municipio: (texto, se permite búsqueda nacional)
            est = r.get("Estación", "")
            if tipo == "Estación":
                pistas = [(r.get("titulo", ""), not metro, int(metro)), (est, not metro, int(metro))]
            else:
                pistas = [(est, not metro, int(metro)), (r.get("titulo", ""), False, 2)]
            # el distrito no se usa: su cabecera no siempre es el municipio de la unidad  # aproximado: cabecera del distrito
            mp = None
            for pz, nac, estr in pistas:
                if pz and norm(pz) not in ("SI", "ESTACION DE POLICIA"):
                    mp = resolver(depto, pz, idx, por_depto, por_nombre, nacional=nac, estricto=estr, ukey=ukey)
                    if mp:
                        break
            if not mp and metro:
                mp = idx.get((depto, METRO_NUCLEO[ukey]))
            if not mp:
                sin_casar[(tipo, unidad_txt, est, r.get("titulo", ""))] = 1
            filas.append(fila_base(
                fuente_id="PONAL-DIR-" + r.get("slug", "").rsplit("/", 1)[-1],
                fuente="Policía Nacional - Directorio de unidades (policia.gov.co/directorio)",
                tipo=tipo, nombre=r.get("titulo", "").strip(' "'),
                departamento=mp["departamento"] if mp else UNIDAD_DEPTO.get(ukey, ""),
                municipio=mp["municipio"] if mp else "", codigo_dane=mp["codigo_dane"] if mp else "",
                direccion=r.get("Dirección", ""), telefono=r.get("Teléfono", ""),
                fecha_dato=d.get("descargado", hoy), url_fuente="https://www.policia.gov.co" + r.get("slug", ""),
                licencia=LIC_PONAL))

    # ---- 2. datos.gov.co jwvi-unqh: una fila por unidad/CAI distinta (corte 2020)
    p = CRUDO / "datosgov_jwvi-unqh.json"
    if p.exists():
        meta = json.loads((CRUDO / "datosgov_jwvi-unqh_metadata.json").read_text(encoding="utf-8"))
        fecha = date.fromtimestamp(meta.get("rowsUpdatedAt") or meta.get("createdAt")).isoformat()
        lic = (meta.get("license") or {}).get("name", "Creative Commons Attribution | Share Alike 4.0 International")
        vistos = {}
        for r in json.loads(p.read_text(encoding="utf-8")):
            ukey, depto = unidad_a_depto(r.get("departamento", ""))
            metro = ukey in METRO_NUCLEO
            tu, un = r.get("tipo_unidad", "").strip(), r.get("unidad", "").strip()
            if tu.upper().startswith("ERROR"):  # celdas "Error: #N/A" en la fuente
                tu = ""
            nombre = tu or un
            mp = (resolver(depto, r.get("ciudad_municipio", ""), idx, por_depto, por_nombre, nacional=not metro, ukey=ukey)
                  or resolver(depto, un, idx, por_depto, por_nombre, nacional=not metro, estricto=int(metro), ukey=ukey))
            if not mp and metro:
                mp = idx.get((depto, METRO_NUCLEO[ukey]))
            if not mp:
                sin_casar[("jwvi", r.get("departamento", ""), r.get("ciudad_municipio", ""), un)] = 1
            nt = norm(nombre)
            tipo = ("CAI" if nt.startswith("CAI") else "Subestación" if nt.startswith("SUBESTACION")
                    else "Estación" if nt.startswith("ESTACION") else "Puesto de Policía" if nt.startswith("PUESTO")
                    else "Otra unidad")
            k = (norm(r.get("departamento", "")), norm(r.get("ciudad_municipio", "")), nt)
            tel = r.get("numero_celular_cuadrante", "").strip()
            if k in vistos:
                if tel and tel not in vistos[k]["telefono"].split(" / "):
                    vistos[k]["telefono"] = (vistos[k]["telefono"] + " / " + tel).strip(" /")
                continue
            vistos[k] = fila_base(
                fuente_id="JWVI-" + r.get("codigo_cuadrante", ""),
                fuente="datos.gov.co jwvi-unqh - Directorio de cuadrantes de Metropolitanas y Departamentos de Policía (DIPON)",
                tipo=tipo, nombre=nombre.title(),
                departamento=mp["departamento"] if mp else UNIDAD_DEPTO.get(ukey, ""),
                municipio=mp["municipio"] if mp else "", codigo_dane=mp["codigo_dane"] if mp else "",
                direccion="", telefono=tel, fecha_dato=fecha, url_fuente="https://www.datos.gov.co/d/jwvi-unqh",
                licencia=lic)
        filas += list(vistos.values())
    # fuente_id único (algunos códigos de cuadrante se repiten entre unidades)
    conteo = {}
    for f in filas:
        conteo[f["fuente_id"]] = conteo.get(f["fuente_id"], 0) + 1
        if conteo[f["fuente_id"]] > 1:
            f["fuente_id"] += "-" + str(conteo[f["fuente_id"]])

    cols = ["fuente_id", "fuente", "codigo_entidad", "tipo", "nombre", "departamento", "municipio", "codigo_dane",
            "direccion", "telefono", "lat", "lon", "precision", "fecha_dato", "url_fuente", "licencia"]
    with open(SALIDA, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(filas)
    (CRUDO / "_sin_casar.txt").write_text("\n".join(" | ".join(k) for k in sorted(sin_casar)), encoding="utf-8")
    print("filas", len(filas), "sin municipio", len(sin_casar))


if __name__ == "__main__":
    {"descargar": descargar, "complementar": complementar, "normalizar": normalizar}[
        sys.argv[1] if len(sys.argv) > 1 else "descargar"]()
