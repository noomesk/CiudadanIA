"""Consolida la matriz de puntos georreferenciados de ENTIAPP (equipo CiudadanIA, 12-dic-2026). El nombre del producto vive solo en PROYECTO.

Entradas (todas opcionales salvo la base):
  base_entidades.csv                      sedes a ubicar (LegalApp + sedes por localidad)
  fuentes/nacional_*.csv, territorial_*.csv  puntos oficiales en formato normalizado
  fuentes/geocodificado.csv               direcciones geocodificadas (fuente_id = id de la base)
  fuentes/divipola_centroides.csv         centroides municipales (respaldo)
  fuentes/limites_municipios/*.geojson    polígonos municipales (validación)
Salidas en salida/: matriz_puntos_<n>.csv (<= 12.000 filas c/u), geojson/<capa>.geojson, kml/<capa>.kml,
  mymaps/<capa>_<n>.csv (<= 2.000 filas, el límite de importación de Google My Maps) y resumen.json.
"""
import csv, glob, json, math, os, re, unicodedata, collections
from xml.sax.saxutils import escape

PROYECTO = "ENTIAPP"  # nombre del producto (el equipo es CiudadanIA): cambiar solo aquí
AQUI = os.path.dirname(os.path.abspath(__file__))
F = os.path.join(AQUI, "fuentes"); S = os.path.join(AQUI, "salida")
NOMBRE_ENT = {"COM": "Comisaría de familia", "ICBF": "ICBF / Defensoría de familia", "INS": "Inspección de policía", "PER": "Personería",
    "CJ": "Casa de justicia o centro de convivencia", "CC": "Centro de conciliación", "CJU": "Consultorio jurídico", "NOT": "Notaría", "REG": "Registraduría",
    "ORIP": "Oficina de registro de instrumentos públicos", "JFA": "Juzgado de familia", "JCM": "Juzgado civil o promiscuo municipal", "JLA": "Juzgado laboral",
    "JAD": "Juzgado administrativo", "JPE": "Juzgado penal", "JEP": "Juzgado de ejecución de penas", "JPA": "Juzgado penal para adolescentes",
    "JPC": "Juzgado promiscuo del circuito", "JRT": "Juzgado de restitución de tierras", "CSJ": "Centro de servicios judiciales", "ITR": "Inspección de trabajo",
    "FIS": "Fiscalía", "MED": "Medicina Legal", "DEF": "Defensoría del Pueblo", "PRO": "Procuraduría", "POL": "Policía Nacional", "UV": "Unidad para las Víctimas",
    "URT": "Unidad de Restitución de Tierras", "ANT": "Agencia Nacional de Tierras", "MIG": "Migración Colombia", "COLP": "Colpensiones", "INPEC": "INPEC",
    "ALC": "Alcaldía", "TTO": "Tránsito", "SSM": "Secretaría de salud", "SED": "Secretaría de educación", "CAR": "Autoridad ambiental (CAR)",
    "SIC": "Superintendencia de Industria y Comercio", "SFC": "Superintendencia Financiera", "SSP": "Superservicios", "SNS": "Supersalud",
    "SSO": "Supersociedades", "UNP": "Unidad Nacional de Protección", "JEPAZ": "Jurisdicción Especial para la Paz", "JUD": "Sede judicial", "CADE": "SuperCADE o CADE", "CIOM": "Casa de Igualdad de Oportunidades para las Mujeres", "MJD": "Ministerio de Justicia y del Derecho"}
CAPA_EXTRA = {"JUD": "Juzgados", "CADE": "Trámites del Estado", "CIOM": "Acceso a la justicia", "MJD": "Acceso a la justicia"}
RANGO = {"sede_oficial": 0, "geocodificado_direccion": 1, "legalapp_sede": 2, "osm_nombre": 3, "misma_direccion": 4, "geocodificado_nombre": 5,
         "osm_unico_municipio": 6, "palacio_municipal": 7, "centro_poblado": 8, "cabecera_municipal": 9, "centroide_municipio": 10}
ETIQUETA = {"sede_oficial": "Sede (fuente oficial)", "geocodificado_direccion": "Cuadra de la dirección (cruce de sus vías)", "legalapp_sede": "Sede según LegalApp",
            "misma_direccion": "Misma dirección que otra sede ya ubicada", "geocodificado_nombre": "Ubicada por el nombre en OpenStreetMap",
            "osm_nombre": "Edificio de OpenStreetMap con el nombre de la sede", "osm_unico_municipio": "Único edificio de esa entidad en OpenStreetMap dentro del municipio",
            "palacio_municipal": "En el palacio municipal (punto de la alcaldía)", "centro_poblado": "Aproximada: centro poblado (corregimiento) de la sede",
            "cabecera_municipal": "Aproximada: casco urbano del municipio", "centroide_municipio": "Aproximada: centro del municipio"}
APROX = {"centro_poblado", "cabecera_municipal", "centroide_municipio", "sin_coordenada"}  # no llevan a la sede

def norm(s):
    s = unicodedata.normalize("NFD", (s or "").upper()); s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9 ]", " ", s)).strip()
VACIAS = set("DE LA EL LOS LAS DEL Y EN MUNICIPAL MUNICIPIO OFICINA SEDE".split())
def tokens(s): return {(t.lstrip("0") or "0") if t.isdigit() else t for t in norm(s).split() if t not in VACIAS and (len(t) > 1 or t.isdigit())}  # 001 = 01 = 1
def dir_clave(s):
    s = norm(s)
    s = re.sub(r"\b(CARRERA|CRA|KRA|KR|CR)\b", "CR", s); s = re.sub(r"\b(CALLE|CLL|CL)\b", "CL", s)
    s = re.sub(r"\b(AVENIDA|AV)\b", "AV", s); s = re.sub(r"\b(DIAGONAL|DG)\b", "DG", s); s = re.sub(r"\b(TRANSVERSAL|TV|TR)\b", "TV", s)
    s = re.sub(r"\bNO\b|\bNUMERO\b", " ", s)
    return " ".join(re.findall(r"\b(?:CR|CL|AV|DG|TV|SUR|ESTE|\d+[A-Z]?)\b", s))
def jacc(a, b): return len(a & b) / len(a | b) if a and b else 0.0
def num(x):
    try:
        v = float(str(x).replace(",", "."))
        return v if math.isfinite(v) else None
    except ValueError: return None
def en_colombia(lat, lon): return lat is not None and lon is not None and -4.3 <= lat <= 13.5 and -82 <= lon <= -66.8
def km(a, b, c, d):
    p = math.pi / 180; x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))
def leer(f): return list(csv.DictReader(open(f, encoding="utf-8-sig")))
def dane5(x): return re.sub(r"\D", "", x or "").zfill(5)[-5:] if re.sub(r"\D", "", x or "") else ""

base = leer(os.path.join(AQUI, "base_entidades.csv"))

# --- centroides y polígonos municipales
cent = {}
f = os.path.join(F, "divipola_centroides.csv")
if os.path.exists(f):
    for x in leer(f):
        la, lo = num(x.get("lat")), num(x.get("lon"))
        if en_colombia(la, lo): cent[dane5(x.get("codigo_dane"))] = (la, lo)
poli = {}
for g in glob.glob(os.path.join(F, "limites_municipios", "*.geojson")) + glob.glob(os.path.join(F, "limites_municipios", "*.json")):
    try: gj = json.load(open(g, encoding="utf-8"))
    except Exception: continue
    for ft in gj.get("features", []):
        pr = ft.get("properties", {}); geo = ft.get("geometry") or {}
        cod = next((dane5(str(pr[k])) for k in pr if norm(k) in ("MPIO CDPMP", "MPIO CCNCT", "COD MPIO", "CODIGO DANE", "CODIGO MUNICIPIO", "COD DANE", "DIVIPOLA", "MPIOS", "CODIGO DANE MUNICIPIO") and pr[k]), "")
        if not cod: continue
        polys = geo.get("coordinates", []) if geo.get("type") == "MultiPolygon" else [geo.get("coordinates", [])] if geo.get("type") == "Polygon" else []
        poli.setdefault(cod, []).extend(polys)
def dentro(lat, lon, polys):
    for pol in polys:
        if not pol: continue
        ring, ins = pol[0], False
        for i in range(len(ring)):
            x1, y1 = ring[i][0], ring[i][1]; x2, y2 = ring[i - 1][0], ring[i - 1][1]
            if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / ((y2 - y1) or 1e-12) + x1: ins = not ins
        if ins: return True
    return False
def validar(lat, lon, cod):
    """Devuelve (ok, metodo). Con polígono: punto dentro del municipio (o a <= 1,5 km del centroide si el polígono falla en bordes).
    Sin polígono: a <= 45 km del centroide (Bogotá rural y municipios extensos pasan como 'sin_validar_extenso')."""
    if not en_colombia(lat, lon): return False, "fuera_de_colombia"
    if cod in poli: return (True, "en_municipio") if dentro(lat, lon, poli[cod]) else (False, "fuera_del_municipio")
    if cod in cent:
        d = km(lat, lon, *cent[cod])
        return (True, "cerca_del_centro") if d <= 45 else (False, f"a_{int(d)}_km_del_centro")
    return True, "sin_validar"

# --- puntos oficiales y geocodificados
oficiales = []
for f in sorted(glob.glob(os.path.join(F, "nacional_*.csv")) + glob.glob(os.path.join(F, "territorial_*.csv"))):
    for x in leer(f):
        la, lo = num(x.get("lat")), num(x.get("lon"))
        if not en_colombia(la, lo) or not x.get("codigo_entidad"): continue
        if (x.get("precision") or "sede_oficial") == "centroide_municipio": continue
        x["_lat"], x["_lon"], x["_archivo"] = la, lo, os.path.basename(f); x["codigo_dane"] = dane5(x.get("codigo_dane"))
        if x.get("precision") in RANGO and x["precision"] != "sede_oficial": x["_prec"] = x["precision"]  # p. ej. directorio geocodificado
        oficiales.append(x)
geo, geo_externos = {}, []
IDS_BASE = {b["id"] for b in base}
f = os.path.join(F, "geocodificado.csv")
if os.path.exists(f):
    for x in leer(f):
        la, lo = num(x.get("lat")), num(x.get("lon")); p = x.get("precision", "")
        if en_colombia(la, lo) and p in ("geocodificado_direccion", "geocodificado_nombre"):
            if x.get("fuente_id", "") in IDS_BASE:
                geo[x["fuente_id"]] = (la, lo, p, x.get("fuente", "geocodificación"), x.get("url_fuente", ""))
            elif x.get("codigo_entidad"):
                x["_lat"], x["_lon"], x["_archivo"], x["_prec"] = la, lo, "geocodificado.csv", p; x["codigo_dane"] = dane5(x.get("codigo_dane"))
                geo_externos.append(x)

# Puntos sin código DANE (p. ej. OpenStreetMap): se les asigna el municipio cuyo polígono los contiene.
CAJA = {c: (min(x for pol in ps for x, y in pol[0]), min(y for pol in ps for x, y in pol[0]), max(x for pol in ps for x, y in pol[0]), max(y for pol in ps for x, y in pol[0])) for c, ps in poli.items() if ps}
def dane_por_punto(lat, lon):
    for c, (x0, y0, x1, y1) in CAJA.items():
        if x0 <= lon <= x1 and y0 <= lat <= y1 and dentro(lat, lon, poli[c]): return c
    return ""
NOM_MUN = {}
f = os.path.join(F, "divipola_centroides.csv")
if os.path.exists(f):
    for x in leer(f): NOM_MUN[dane5(x.get("codigo_dane"))] = (x.get("departamento", ""), x.get("municipio", ""))
dane_asignado = 0
for x in oficiales + geo_externos:
    if not x["codigo_dane"]:
        x["codigo_dane"] = dane_por_punto(x["_lat"], x["_lon"]); dane_asignado += bool(x["codigo_dane"])
        if x["codigo_dane"] and not x.get("municipio"): x["departamento"], x["municipio"] = NOM_MUN.get(x["codigo_dane"], ("", ""))

# Descarta "oficiales" que en realidad son centroides: muchas sedes distintas en el mismo punto exacto.
rep = collections.Counter((round(x["_lat"], 5), round(x["_lon"], 5), x["_archivo"]) for x in oficiales)
# (varias sedes pueden compartir edificio: solo se descartan si además están a <= 300 m del centroide municipal)
def es_centroide(x):  # un punto que la fuente ya declara aproximado (cabecera, centro poblado) no es un centroide disfrazado
    if x.get("_prec") in APROX: return False
    c = cent.get(x["codigo_dane"])
    return rep[(round(x["_lat"], 5), round(x["_lon"], 5), x["_archivo"])] >= 4 and c is not None and km(x["_lat"], x["_lon"], *c) <= 0.3
oficiales = [x for x in oficiales if not es_centroide(x)] + geo_externos

# --- emparejar puntos oficiales con la base (mismo código de entidad y municipio; nombre o dirección parecidos)
por_cm = collections.defaultdict(list)
for b in base: por_cm[(b["codigo_entidad"], b["codigo_dane"])].append(b)
asignado, nuevos, pares = {}, [], []
n_of = collections.Counter((o["codigo_entidad"], o["codigo_dane"]) for o in oficiales if o.get("_prec", "sede_oficial") == "sede_oficial")  # puntos exactos por municipio
for k, o in enumerate(oficiales):
    cands = por_cm.get((o["codigo_entidad"], o["codigo_dane"]), [])
    to, do = tokens(o.get("nombre")), set(dir_clave(o.get("direccion")).split())
    no = {t for t in to if t.isdigit()}
    for b in cands:
        nb = {t for t in tokens(b["nombre"]) if t.isdigit()}
        if no and nb and no != nb: continue  # "Juzgado 001" y "Juzgado 002" son despachos distintos aunque compartan edificio
        sc = max(jacc(to, tokens(b["nombre"])), jacc(do, set(dir_clave(b["direccion"]).split())) if len(do) >= 3 else 0)
        if sc >= 0.45 or (len(cands) == 1 and n_of[(o["codigo_entidad"], o["codigo_dane"])] == 1): pares.append((sc, k, b["id"]))
usado = set()
def es_exacto(k): return oficiales[k].get("_prec", "sede_oficial") == "sede_oficial"
# emparejamiento uno a uno: primero los puntos exactos de la sede y, entre ellos, los más parecidos;
# así una fila de directorio ubicada por dirección no le quita la sede a un punto exacto
for sc, k, bid in sorted(pares, key=lambda t: (not es_exacto(t[1]), -t[0])):
    if k in usado or bid in asignado: continue
    asignado[bid] = (oficiales[k], sc); usado.add(k)
# una fila de directorio sin punto exacto que coincide claramente con una sede ya ubicada es la misma sede: no se repite
dir_fusionados = 0
for sc, k, bid in pares:
    if k not in usado and not es_exacto(k) and sc >= 0.6 and bid in asignado:
        usado.add(k); dir_fusionados += 1
# "Estación Córdoba" del directorio y "Estación de Policía" de LegalApp en Córdoba son la misma estación principal
GEN_POL = set("ESTACION POLICIA POLICIAL EST NACIONAL COMANDO DISTRITO".split())
def estacion_principal(nombre, municipio): return not (tokens(nombre) - GEN_POL - tokens(municipio))
for k, o in enumerate(oficiales):
    if k in usado or es_exacto(k) or o["codigo_entidad"] != "POL" or not estacion_principal(o["nombre"], o.get("municipio", "")): continue
    for b in por_cm.get(("POL", o["codigo_dane"]), []):
        if estacion_principal(b["nombre"], b.get("municipio", "")):
            if b["id"] not in asignado: asignado[b["id"]] = (o, 0.5)
            usado.add(k); dir_fusionados += 1; break
nuevos = [o for k, o in enumerate(oficiales) if k not in usado]
# Duplicados entre fuentes: misma entidad a menos de ~50 m de un punto ya tomado. Gana el punto exacto sobre el ubicado por dirección, y la fuente oficial sobre OpenStreetMap.
def celda(o): return (o["codigo_entidad"], round(o["_lat"] / 0.0005), round(o["_lon"] / 0.0005))
ocupadas = {celda(o): o["_archivo"] for o, _ in asignado.values()}
antes, quedan = len(nuevos), []
for o in sorted(nuevos, key=lambda o: (o.get("_prec", "sede_oficial") != "sede_oficial", "osm" in (o["_archivo"] + o.get("fuente", "")).lower(), o["_archivo"] == "geocodificado.csv")):
    c = celda(o)
    vecinas = {(c[0], c[1] + i, c[2] + j) for i in (-1, 0, 1) for j in (-1, 0, 1)}
    # dentro de una misma fuente se conservan (varias inspecciones o despachos en un mismo edificio)
    if any(v in ocupadas and ocupadas[v] != o["_archivo"] for v in vecinas): continue
    ocupadas.setdefault(c, o["_archivo"]); quedan.append(o)
nuevos, duplicados_quitados = quedan, antes - len(quedan)

# Sedes cuyo nombre apunta a otro municipio (dato de origen dudoso en LegalApp), según la bitácora de geocodificación
dudoso = {}
f = os.path.join(F, "geocodificacion_estado.csv")
if os.path.exists(f):
    for x in leer(f):
        m = re.search(r"apunta a otro municipio \(([^)]+)\)", x.get("detalle", ""))
        if m: dudoso[x["id"]] = m.group(1)
# Control de calidad: distancia entre el punto geocodificado y el punto oficial de la misma sede
dist_control = sorted(km(geo[b][0], geo[b][1], asignado[b][0]["_lat"], asignado[b][0]["_lon"]) for b in asignado if b in geo and asignado[b][0].get("_prec", "sede_oficial") == "sede_oficial")

# --- elegir coordenada por fila
filas, motivos = [], collections.Counter()
def gmaps(la, lo): return f"https://www.google.com/maps/search/?api=1&query={la:.6f}%2C{lo:.6f}"
def gbusca(*p):
    q = ", ".join(x for x in p if x); return "https://www.google.com/maps/search/?api=1&query=" + re.sub(r"\s+", "+", re.sub(r"[#&?]", " ", q))
def resolver(reg, opciones):
    cod = reg["codigo_dane"]
    for la, lo, prec, fuente, url in sorted(opciones, key=lambda t: RANGO[t[2]]):
        ok, met = validar(la, lo, cod)
        if ok: return la, lo, prec, fuente, url, met
        motivos[f"{prec}:{met.split('_')[0]}"] += 1
    if cod in cent:
        la, lo = cent[cod]; return la, lo, "centroide_municipio", "DIVIPOLA (DANE), centroide municipal", "", "centroide"
    return None, None, "sin_coordenada", "", "", "sin_dato"
for b in base:
    op = []
    if b["id"] in asignado:
        o = asignado[b["id"]][0]
        for k in ("direccion", "telefono", "horario"):  # el dato oficial completa lo que LegalApp no trae
            if not (b.get(k) or "").strip() and (o.get(k) or "").strip(): b[k] = o[k].strip()
        op.append((o["_lat"], o["_lon"], o.get("_prec", "sede_oficial"), o.get("fuente", o["_archivo"]), o.get("url_fuente", "")))
    if b["id"] in geo:
        la, lo, p, fu, u = geo[b["id"]]; op.append((la, lo, p, fu, u))
    if b["legalapp_es_centroide"] == "no":
        la, lo = num(b["lat_legalapp"]), num(b["lon_legalapp"])
        if en_colombia(la, lo): op.append((la, lo, "legalapp_sede", "LegalApp (MinJusticia)", "https://legalapp.gov.co"))
    la, lo, prec, fu, url, met = resolver(b, op)
    filas.append((b, la, lo, prec, fu, url, met))
for o in nuevos:
    b = dict(id="OF-" + (o.get("fuente_id") or str(len(filas))), fuente_registro=o.get("fuente", o["_archivo"]), codigo_entidad=o["codigo_entidad"],
             capa=CAPA_EXTRA.get(o["codigo_entidad"]) or next((x["capa"] for x in base if x["codigo_entidad"] == o["codigo_entidad"]), "Otras"), tipo_institucion=o.get("tipo", ""),
             nombre=o.get("nombre", ""), departamento=o.get("departamento", ""), municipio=o.get("municipio", ""), codigo_dane=o["codigo_dane"], localidad="",
             direccion=o.get("direccion", ""), telefono=(o.get("telefono") or "").strip(), correo="", web="", horario=(o.get("horario") or "").strip(), lat_legalapp="", lon_legalapp="", legalapp_es_centroide="sin dato")
    la, lo, prec, fu, url, met = resolver(b, [(o["_lat"], o["_lon"], o.get("_prec", "sede_oficial"), o.get("fuente", o["_archivo"]), o.get("url_fuente", ""))])
    filas.append((b, la, lo, prec, fu, url, met))

# --- afinar las sedes que quedaron sin punto propio, de la señal más fuerte a la más débil:
# 1) otra sede ya ubicada con la misma dirección en el mismo municipio; 2) dirección en el palacio municipal -> punto de la alcaldía;
# 3) el nombre (o la dirección, si dice corregimiento) nombra un centro poblado del municipio -> ese centro poblado (DANE);
# 4) casco urbano (cabecera) del municipio según el DANE, que queda más cerca de las oficinas que el centro geométrico del municipio.
CPS, CAB = collections.defaultdict(list), {}
f = os.path.join(F, "divipola_centros_poblados.csv")
if os.path.exists(f):
    for x in leer(f):
        la_, lo_ = num(x.get("lat")), num(x.get("lon"))
        if not en_colombia(la_, lo_): continue
        if x.get("tipo") == "CM": CAB[dane5(x["codigo_dane"])] = (la_, lo_)
        else:
            nm = norm(re.sub(r"\(.*?\)", "", x.get("centro_poblado", "")))
            if len(nm) >= 5: CPS[dane5(x["codigo_dane"])].append((nm, la_, lo_, x.get("centro_poblado", "")))
CAB.setdefault("05001", (6.251840, -75.563590))  # Medellín: el archivo DIVIPOLA descargado no trae su cabecera; se usa el Parque Berrío (centro)
DEPTOS = {norm(v[0]) for v in NOM_MUN.values()} | {"VALLE", "NORTE SANTANDER", "SAN ANDRES", "BOGOTA"}
REALES = {"sede_oficial", "geocodificado_direccion", "legalapp_sede", "geocodificado_nombre", "osm_nombre", "osm_unico_municipio"}
# 0) edificios de OpenStreetMap (scripts/osm_puntos_entidades.py): por nombre, o el único de esa entidad en el municipio
JUZGADOS = {"JFA", "JCM", "JLA", "JAD", "JPA", "JPE", "JPC", "JRT", "JEP", "CSJ", "JUD"}
SEDE_UNICA = {"ALC", "PER", "REG", "NOT", "COM", "ORIP", "CJ", "MED", "TTO"} | JUZGADOS  # suelen tener una sola sede por municipio
GEN_OSM = set("DE DEL LA LAS LOS EL MUNICIPAL MUNICIPIO DISTRITAL ESTACION SUBESTACION POLICIA ALCALDIA PALACIO JUSTICIA JUZGADO PROMISCUO "
              "CIVIL PENAL FAMILIA CIRCUITO REGISTRADURIA NOTARIA UNICA PERSONERIA COMISARIA INSPECCION CASA CENTRO ZONAL ICBF FISCALIA".split())
osm = collections.defaultdict(list)
f = os.path.join(F, "osm_puntos_entidades.csv")
if os.path.exists(f):
    for x in leer(f):
        la_, lo_ = num(x["lat"]), num(x["lon"])
        d_ = dane_por_punto(la_, lo_) if en_colombia(la_, lo_) else ""
        if d_: osm[(d_, x["codigo_entidad"])].append((la_, lo_, x["nombre"], {t for t in tokens(x["nombre"]) if t not in GEN_OSM}))
def clase_osm(c): return "JUD" if c in JUZGADOS else c
RX_CLASE = {"JUD": r"JUZGAD|JUSTICIA|TRIBUNAL|JUDICIAL", "ALC": r"ALCALD|MUNICIPAL|PALACIO|ADMINISTRATIV", "POL": r"POLIC|ESTACION|\bCAI\b",
            "NOT": r"NOTAR", "REG": r"REGISTRAD", "CJ": r"JUSTICIA", "PER": r"PERSONER", "COM": r"COMISAR", "TTO": r"TRANSITO", "MED": r"MEDICINA"}
def osm_coherente(c, nombre): return not nombre or re.search(RX_CLASE.get(c, "."), norm(nombre))
# municipios que el nombre de la sede menciona y que no son el suyo (p. ej. "ESTACIÓN DE POLICÍA CHÁMEZA" con municipio El Santuario)
MUN_NOM = collections.defaultdict(set)
for d_, (dep_, mun_) in NOM_MUN.items():
    m_ = norm(re.sub(r"\(.*?\)", "", mun_)).strip()
    if len(m_) >= 6: MUN_NOM[m_].add(d_)
DEP_NOM = {norm(v[0]) for v in NOM_MUN.values()}
CPS_NOM = collections.defaultdict(list)
if os.path.exists(os.path.join(F, "divipola_centros_poblados.csv")):
    for x in leer(os.path.join(F, "divipola_centros_poblados.csv")):
        CPS_NOM[dane5(x["codigo_dane"])].append((norm(re.sub(r"\(.*?\)", "", x.get("centro_poblado", ""))).strip(),))
RX_MUN = re.compile(r"\b(" + "|".join(sorted(map(re.escape, MUN_NOM), key=len, reverse=True)) + r")\b")
def otro_municipio(b):
    n, propio = norm(b["nombre"]), norm(b["municipio"])
    cps = {c_[0] for c_ in CPS_NOM.get(b["codigo_dane"], ())}
    for m_ in RX_MUN.findall(n):
        if m_ in propio or propio in m_ or m_ in DEP_NOM or m_ == norm(b["departamento"]) or m_ in cps: continue
        if m_ == "FUNDACION" and not n.rstrip().endswith("FUNDACION"): continue  # "Centro de Conciliación de la Fundación..."
        if b["codigo_dane"] not in MUN_NOM[m_]: return m_.title()
    return ""
n_por = collections.Counter((b["codigo_dane"], clase_osm(b["codigo_entidad"])) for b, *_ in filas)
afinado = collections.Counter()
for i, (b, la, lo, prec, fu, url, met) in enumerate(filas):
    if prec not in APROX or not b["codigo_dane"]: continue
    d, c = b["codigo_dane"], clase_osm(b["codigo_entidad"])
    cand = osm.get((d, c), [])
    if not cand: continue
    tk = {t for t in tokens(b["nombre"]) if t not in GEN_OSM} - set(tokens(b["municipio"]))
    por_nombre = [o for o in cand if tk and o[3] and len(tk & o[3]) / len(o[3]) >= 0.6]
    nuevo = None
    if len(por_nombre) == 1:
        o = por_nombre[0]; nuevo = (o[0], o[1], "osm_nombre", f"OpenStreetMap: {o[2]}")
    elif (len(cand) == 1 and osm_coherente(c, cand[0][2]) and not otro_municipio(b) and n_por[(d, c)] <= (6 if c == "JUD" else 3)
          and (c in SEDE_UNICA or (c == "POL" and n_por[(d, c)] == 1 and not re.search(r"SUBESTACI|\bCAI\b|PUESTO", norm(b["nombre"]))))):
        o = cand[0]; nuevo = (o[0], o[1], "osm_unico_municipio", f"OpenStreetMap: {o[2] or 'sin nombre'} (único en el municipio)")
    if nuevo:
        filas[i] = (b, nuevo[0], nuevo[1], nuevo[2], nuevo[3], "https://www.openstreetmap.org/", "inferido_en_municipio"); afinado[nuevo[2]] += 1
# entidades obligatorias que no aparecen en ninguna fuente del municipio pero sí en OpenStreetMap: se agregan como sede nueva
ya = {(b["codigo_dane"], clase_osm(b["codigo_entidad"])) for b, *_ in filas}
for (d, c), lista in sorted(osm.items()):
    if c not in ("ALC", "PER", "REG", "COM", "INS", "POL", "NOT", "JUD") or (d, c) in ya or d not in NOM_MUN: continue
    for k, (la_, lo_, nm, _) in enumerate(lista[:3]):
        dep, mun = NOM_MUN[d]
        b = dict(id=f"OSM-{d}-{c}-{k + 1}", fuente_registro="OpenStreetMap (Geofabrik, ODbL)", codigo_entidad=c,
                 capa=CAPA_EXTRA.get(c) or next((x["capa"] for x in base if x["codigo_entidad"] == c), "Otras"), tipo_institucion=NOMBRE_ENT.get(c, c),
                 nombre=nm or f"{NOMBRE_ENT.get(c, c)} de {mun.title()}", departamento=dep, municipio=mun, codigo_dane=d, localidad="", direccion="",
                 telefono="", correo="", web="", horario="", lat_legalapp="", lon_legalapp="", legalapp_es_centroide="sin dato")
        filas.append((b, la_, lo_, "osm_nombre", "OpenStreetMap (sede que no aparece en LegalApp)", "https://www.openstreetmap.org/", "en_municipio"))
        afinado["sede_nueva_osm"] += 1
dir_real, alc_real = {}, {}
for b, la, lo, prec, *_ in filas:
    if prec not in REALES: continue
    k = dir_clave(b["direccion"])
    if len(k.split()) >= 3 and re.search(r"\d", k): dir_real.setdefault((b["codigo_dane"], k), (la, lo, b["nombre"]))
    if b["codigo_entidad"] == "ALC": alc_real.setdefault(b["codigo_dane"], (la, lo))
PALACIO = re.compile(r"PALACIO MUNICIPAL|ALCALDIA|EDIFICIO MUNICIPAL|CENTRO ADMINISTRATIVO MUNICIPAL|\bCAM\b|PALACIO DE GOBIERNO")
RURAL = re.compile(r"(CORREGIMIENTO|CORREG|CENTRO POBLADO|INSPECCION|CASERIO|VEREDA) (DE |DEL )?")
for i, (b, la, lo, prec, fu, url, met) in enumerate(filas):
    if prec not in ("centroide_municipio", "sin_coordenada", "cabecera_municipal"): continue
    d, k, nuevo = b["codigo_dane"], dir_clave(b["direccion"]), None
    if (d, k) in dir_real:
        la2, lo2, nom = dir_real[(d, k)]; nuevo = (la2, lo2, "misma_direccion", f"Misma dirección que: {nom}")
    elif PALACIO.search(norm(b["direccion"])) and d in alc_real:
        nuevo = (*alc_real[d], "palacio_municipal", "Punto de la alcaldía del municipio")
    else:
        mun_n, nom_n, dir_n = norm(b["municipio"]), " " + norm(b["nombre"]) + " ", " " + norm(b["direccion"]) + " "
        cand = [c for c in CPS.get(d, []) if c[0] not in mun_n and mun_n not in c[0] and c[0] not in DEPTOS and
                (f" {c[0]} " in nom_n or re.search(RURAL.pattern + re.escape(c[0]) + " ", dir_n))]
        if cand:
            c = max(cand, key=lambda c: len(c[0])); nuevo = (c[1], c[2], "centro_poblado", f"DANE, centro poblado {c[3]}")
        elif d in CAB:
            nuevo = (*CAB[d], "cabecera_municipal", "DANE, cabecera municipal (DIVIPOLA)")
    if nuevo:
        filas[i] = (b, nuevo[0], nuevo[1], nuevo[2], nuevo[3], "", "inferido_en_municipio"); afinado[nuevo[2]] += 1

# --- puntos que se repiten entre muchas entidades distintas (posible centroide no detectado)
rep = collections.Counter((round(la, 5), round(lo, 5)) for b, la, lo, prec, *_ in filas if la is not None and prec not in APROX)
out = []
for b, la, lo, prec, fu, url, met in filas:
    sosp = la is not None and prec not in APROX and rep[(round(la, 5), round(lo, 5))] >= 6
    out.append(dict(id=b["id"], codigo_entidad=b["codigo_entidad"], entidad=NOMBRE_ENT.get(b["codigo_entidad"], b["codigo_entidad"]), capa=b["capa"],
        tipo_institucion=b["tipo_institucion"], nombre=b["nombre"], departamento=b["departamento"], municipio=b["municipio"], codigo_dane=b["codigo_dane"],
        localidad=b["localidad"], direccion=b["direccion"], telefono=b["telefono"], correo=b["correo"], web=b["web"], horario=b["horario"],
        lat=f"{la:.6f}" if la is not None else "", lon=f"{lo:.6f}" if lo is not None else "", precision=prec, precision_texto=ETIQUETA.get(prec, "Sin coordenada"),
        sede_compartida="sí" if sosp else "no", validacion=met,
        alerta=(f"El nombre sugiere otro municipio ({dudoso[b['id']]}): confirmar la sede" if b["id"] in dudoso and prec in APROX
               else "La fuente no dice en qué municipio está la sede" if not b["codigo_dane"]
               else "Sede tomada de OpenStreetMap: no aparece en LegalApp; confirmar que sigue abierta" if b["id"].startswith("OSM-")
               else f"El nombre menciona otro municipio ({otro_municipio(b)}): confirmar en cuál está la sede" if prec in APROX and otro_municipio(b) else ""), fuente_coordenada=fu, url_fuente_coordenada=url, fuente_registro=b["fuente_registro"],
        google_maps=gmaps(la, lo) if la is not None else "", google_maps_busqueda=gbusca(b["nombre"], b["direccion"], b["municipio"], b["departamento"], "Colombia")))

# --- fusionar sedes repetidas (la base trae la misma sede desde LegalApp y desde sedes por localidad, y las fuentes se solapan):
# misma entidad y municipio, y nombre casi igual, o nombre parecido y a menos de 150 m. Queda la de mejor ubicación y se completan sus datos.
RK = dict(RANGO, sin_coordenada=10)
GENERICAS = set("COMISARIA FAMILIA INSPECCION POLICIA ESTACION PERSONERIA MUNICIPAL DISTRITAL ALCALDIA NOTARIA REGISTRADURIA CASA JUSTICIA CENTRO ZONAL DEFENSORIA".split())
def distintivos(nombre):
    t = tokens(nombre)
    return {w for w in t if w not in GENERICAS and not w.isdigit()}, frozenset(int(w) for w in re.findall(r"\d+", norm(nombre)))
grupos = collections.defaultdict(list)
for i, x in enumerate(out): grupos[(x["codigo_entidad"], x["codigo_dane"] or x["municipio"])].append(i)
quitar, fusiones = set(), []
for idxs in grupos.values():
    idxs.sort(key=lambda i: RK[out[i]["precision"]])
    for a_i, i in enumerate(idxs):
        if i in quitar: continue
        ti, ni = distintivos(out[i]["nombre"])
        for j in idxs[a_i + 1:]:
            if j in quitar: continue
            tj, nj = distintivos(out[j]["nombre"])
            if ni != nj or not ti or not tj: continue  # "Juzgado 1" y "Juzgado 2" nunca se fusionan
            sim = len(ti & tj) / min(len(ti), len(tj))
            igual = jacc(tokens(out[i]["nombre"]), tokens(out[j]["nombre"])) >= 0.9
            otra_fuente = out[i]["fuente_registro"].split()[0] != out[j]["fuente_registro"].split()[0]
            reales = out[i]["precision"] not in APROX and out[j]["precision"] not in APROX and out[i]["lat"] and out[j]["lat"]
            cerca = reales and km(float(out[i]["lat"]), float(out[i]["lon"]), float(out[j]["lat"]), float(out[j]["lon"])) <= 0.15
            if igual or (otra_fuente and ((sim >= 0.8 and (out[i]["codigo_entidad"] != "FIS" or cerca)) or (sim >= 0.5 and cerca))):
                for k in ("direccion", "telefono", "correo", "web", "horario", "localidad", "departamento"):
                    if not out[i][k] and out[j][k]: out[i][k] = out[j][k]
                quitar.add(j); fusiones.append((out[i]["codigo_entidad"], out[i]["codigo_dane"], out[i]["nombre"], out[j]["nombre"], out[i]["fuente_registro"], out[j]["fuente_registro"], round(sim, 2)))
out = [x for i, x in enumerate(out) if i not in quitar]
os.makedirs(S, exist_ok=True)
with open(os.path.join(S, "fusiones.csv"), "w", encoding="utf-8", newline="") as fh:  # para revisar qué se juntó
    w = csv.writer(fh); w.writerow(["codigo_entidad", "codigo_dane", "queda", "se_fusiona", "fuente_queda", "fuente_fusionada", "similitud"]); w.writerows(fusiones)
for x in out:
    if x["lat"]: x["google_maps_busqueda"] = gbusca(x["nombre"], x["direccion"], x["municipio"], x["departamento"], "Colombia")
COMILLAS = str.maketrans({"«": '"', "»": '"', "“": '"', "”": '"', "‘": "'", "’": "'"})
for x in out:
    for k in ("nombre", "direccion", "horario", "tipo_institucion", "localidad"): x[k] = x[k].translate(COMILLAS)
    if not x["departamento"] and x["codigo_dane"] in NOM_MUN: x["departamento"] = NOM_MUN[x["codigo_dane"]][0].title()
    if x["lat"]: x["google_maps_busqueda"] = gbusca(x["nombre"], x["direccion"], x["municipio"], x["departamento"], "Colombia")
    for k, v in x.items():  # caracteres de control que traen algunas fuentes rompen el XML del KML
        if isinstance(v, str): x[k] = re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", " ", v)).strip().replace("]]>", "]] >")
# Teléfonos en el formato vigente (plan de la CRC: 60X + 7 dígitos, celulares 3XX), con la misma regla que la API
# (apps/api/app/pipeline/contacto.py). Solo cambia la forma de escribir el número; lo dudoso queda como viene.
try:
    import sys; sys.path.insert(0, os.path.join(AQUI, "..", "..", "apps", "api"))
    from app.pipeline.contacto import texto_vigente
    for x in out: x["telefono"] = texto_vigente(x["telefono"], x["codigo_dane"])
except ImportError:  # sin el entorno de la API: corra después scripts/normalizar_telefonos.py
    print("Aviso: teléfonos sin convertir al formato vigente (falta el entorno de apps/api)")
con = [x for x in out if x["lat"]]

for d in ("kml", "mymaps", "geojson"): os.makedirs(os.path.join(S, d), exist_ok=True)
for f in glob.glob(os.path.join(S, "kml", "*.kml")) + glob.glob(os.path.join(S, "mymaps", "*.csv")) + glob.glob(os.path.join(S, "geojson", "*.geojson")) \
        + glob.glob(os.path.join(S, "matriz_puntos*")) + glob.glob(os.path.join(S, "puntos.geojson")): os.remove(f)
cols = list(out[0].keys())
# La matriz se parte en archivos de <= 12.000 filas (cada uno < 10 MB, para poder subirlo por la web de GitHub).
out.sort(key=lambda x: (x["departamento"] or "~", x["municipio"], x["codigo_entidad"], x["nombre"]))
for n, i in enumerate(range(0, len(out), 12000), 1):
    with open(os.path.join(S, f"matriz_puntos_{n}.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(out[i:i + 12000])
con = [x for x in out if x["lat"]]
# GeoJSON por capa, con las propiedades que sirven para mostrar la sede
PROPS = ["id", "codigo_entidad", "entidad", "nombre", "direccion", "municipio", "departamento", "codigo_dane", "telefono", "horario", "precision", "precision_texto", "alerta", "google_maps"]
for capa in sorted({x["capa"] or "Otras" for x in con}):
    xs = [x for x in con if (x["capa"] or "Otras") == capa]
    json.dump({"type": "FeatureCollection", "name": f"{PROYECTO} · {capa}", "features": [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [float(x["lon"]), float(x["lat"])]},
        "properties": {k: x[k] for k in PROPS}} for x in xs]}, open(os.path.join(S, "geojson", re.sub(r"[^a-z0-9]+", "_", norm(capa).lower()).strip("_") + ".geojson"), "w", encoding="utf-8"),
        ensure_ascii=False, separators=(",", ":"))

COLOR = {"sede_oficial": "ff2e8b57", "geocodificado_direccion": "ffd18b2e", "legalapp_sede": "ffb07a2e", "misma_direccion": "ffd18b2e", "geocodificado_nombre": "ff2ea3d1", "osm_nombre": "ff2ea3d1", "osm_unico_municipio": "ff2ea3d1",
         "palacio_municipal": "ff2ea3d1", "centro_poblado": "ffbdbdbd", "cabecera_municipal": "ff9e9e9e", "centroide_municipio": "ff7a7a7a"}
def desc(x):
    p = [f"<b>{escape(x['entidad'])}</b>", escape(x["direccion"]), escape(", ".join(v for v in (x["localidad"], x["municipio"], x["departamento"]) if v))]
    if x["telefono"]: p.append("Tel.: " + escape(x["telefono"]))
    if x["horario"]: p.append("Horario: " + escape(x["horario"]))
    p.append("Ubicación: " + escape(x["precision_texto"]))
    p.append(f'<a href="{escape(x["google_maps_busqueda"])}">Buscar en Google Maps</a>')
    return "<br>".join(v for v in p if v)
por_capa = collections.defaultdict(list)
for x in con: por_capa[x["capa"] or "Otras"].append(x)
def slug(s): return re.sub(r"[^a-z0-9]+", "_", norm(s).lower()).strip("_")
for capa, xs in por_capa.items():
    k = ['<?xml version="1.0" encoding="UTF-8"?>', '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>', f"<name>{escape(PROYECTO)} · {escape(capa)}</name>"]
    for p, c in COLOR.items(): k.append(f'<Style id="{p}"><IconStyle><color>{c}</color></IconStyle></Style>')
    for dep in sorted({x["departamento"] or "Sin departamento" for x in xs}):
        k.append(f"<Folder><name>{escape(dep)}</name>")
        for x in xs:
            if (x["departamento"] or "Sin departamento") != dep: continue
            k.append(f'<Placemark><name>{escape(x["nombre"])}</name><styleUrl>#{x["precision"]}</styleUrl><description><![CDATA[{desc(x)}]]></description>'
                     f'<Point><coordinates>{x["lon"]},{x["lat"]},0</coordinates></Point></Placemark>')
        k.append("</Folder>")
    k.append("</Document></kml>")
    open(os.path.join(S, "kml", f"{slug(capa)}.kml"), "w", encoding="utf-8").write("\n".join(k))
    # Google My Maps: cada capa importa hasta 2.000 filas; se parte por bloques ordenados por departamento.
    xs = sorted(xs, key=lambda x: (x["departamento"], x["municipio"]))
    for i in range(0, len(xs), 2000):
        with open(os.path.join(S, "mymaps", f"{slug(capa)}_{i // 2000 + 1}.csv"), "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh); w.writerow(["Nombre", "Entidad", "Dirección", "Municipio", "Departamento", "Teléfono", "Ubicación", "Latitud", "Longitud", "Google Maps"])
            for x in xs[i:i + 2000]:
                w.writerow([x["nombre"], x["entidad"], x["direccion"], x["municipio"], x["departamento"], x["telefono"], x["precision_texto"], x["lat"], x["lon"], x["google_maps_busqueda"]])

# --- cobertura por municipio: ¿cada municipio tiene ubicadas las puertas que la ley obliga a tener en todos?
OBLIGATORIAS = {"ALC": "Alcaldía", "PER": "Personería", "COM": "Comisaría de familia", "INS": "Inspección de policía",
                "POL": "Policía Nacional", "JCM": "Juzgado civil o promiscuo municipal", "REG": "Registraduría"}
OTRAS_PUERTAS = ["ICBF", "FIS", "CJ", "CC", "NOT"]
TIPO_MUN = {}
f = os.path.join(F, "divipola_centroides.csv")
if os.path.exists(f):
    for x in leer(f): TIPO_MUN[dane5(x["codigo_dane"])] = x.get("tipo_municipio", "")
mejor = collections.defaultdict(dict)
for x in out:
    c, d = x["codigo_entidad"], x["codigo_dane"]
    if not d: continue
    r_ = RANGO.get(x["precision"], 10)
    if r_ < mejor[d].get(c, (99,))[0]: mejor[d][c] = (r_, x["precision"])
    mejor[d].setdefault("_n_" + c, 0); mejor[d]["_n_" + c] += 1
cob, alertas_cob = [], []
for d in sorted(NOM_MUN):
    dep, mun = NOM_MUN[d]; nomun = "no municipalizada" in TIPO_MUN.get(d, "").lower()
    fila = dict(codigo_dane=d, departamento=dep, municipio=mun, tipo=TIPO_MUN.get(d, ""), sedes_total=sum(v for k, v in mejor[d].items() if k.startswith("_n_")))
    faltan, aprox = [], []
    for c, nom in list(OBLIGATORIAS.items()) + [(c, NOMBRE_ENT[c]) for c in OTRAS_PUERTAS]:
        n = mejor[d].get("_n_" + c, 0); pr = mejor[d].get(c, (99, ""))[1]
        fila[f"{c}_sedes"] = n
        fila[f"{c}_ubicacion"] = "sin sede en las fuentes" if not n else ("aproximada" if pr in APROX else "ubicada")
        if c in OBLIGATORIAS and not nomun:
            if not n: faltan.append(nom); alertas_cob.append(dict(codigo_dane=d, departamento=dep, municipio=mun, codigo_entidad=c, entidad=nom, alerta="sin sede en las fuentes"))
            elif pr in APROX: aprox.append(nom); alertas_cob.append(dict(codigo_dane=d, departamento=dep, municipio=mun, codigo_entidad=c, entidad=nom, alerta="solo ubicación aproximada"))
    fila["obligatorias_sin_sede"] = "; ".join(faltan); fila["obligatorias_solo_aproximadas"] = "; ".join(aprox)
    fila["estado"] = ("área no municipalizada" if nomun else "sin sedes" if not fila["sedes_total"] else
                      "completo" if not faltan and not aprox else "con faltantes" if faltan else "completo, con ubicaciones aproximadas")
    cob.append(fila)
with open(os.path.join(S, "cobertura_municipios.csv"), "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(cob[0].keys())); w.writeheader(); w.writerows(cob)
with open(os.path.join(S, "alertas_cobertura.csv"), "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["codigo_dane", "departamento", "municipio", "codigo_entidad", "entidad", "alerta"]); w.writeheader(); w.writerows(alertas_cob)
cobertura = dict(municipios=len(cob), por_estado=dict(collections.Counter(x["estado"] for x in cob)),
                 faltantes_por_entidad=dict(collections.Counter(a["entidad"] for a in alertas_cob if a["alerta"] == "sin sede en las fuentes")),
                 aproximadas_por_entidad=dict(collections.Counter(a["entidad"] for a in alertas_cob if a["alerta"] == "solo ubicación aproximada")))

def pct(v, q): return round(v[min(len(v) - 1, int(q * len(v)))], 3) if v else None
control = dict(sedes_comparadas=len(dist_control), mediana_km=pct(dist_control, .5), p75_km=pct(dist_control, .75), p90_km=pct(dist_control, .9),
               a_menos_de_300m=sum(d <= .3 for d in dist_control), a_menos_de_1km=sum(d <= 1 for d in dist_control))
res = dict(cobertura=cobertura, afinado=dict(afinado), control_geocodificacion_vs_oficial=control, alertas_municipio=sum(1 for x in out if x["alerta"]), total=len(out), con_coordenada=len(con), por_precision=dict(collections.Counter(x["precision"] for x in out)),
    puntos_oficiales_leidos=len(oficiales), emparejados_con_base=len(asignado), oficiales_nuevos=len(nuevos), duplicados_quitados=duplicados_quitados, directorio_ya_ubicado=dir_fusionados, sedes_fusionadas=len(quitar), dane_asignado_por_poligono=dane_asignado, geocodificados_leidos=len(geo),
    municipios_con_poligono=len(poli), municipios_con_centroide=len(cent), descartes_por_validacion=dict(motivos),
    sede_compartida=sum(1 for x in out if x["sede_compartida"] == "sí"),
    por_entidad={c: dict(collections.Counter(x["precision"] for x in out if x["codigo_entidad"] == c)) for c in sorted({x["codigo_entidad"] for x in out})})
json.dump(res, open(os.path.join(S, "resumen.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in res.items() if k != "por_entidad"}, ensure_ascii=False, indent=1))

# --- datos del visor web (visor/puntos.json): una fila por sede, columnas fijas para que pese poco
PREC = sorted(RANGO, key=RANGO.get)
CAPAS = sorted({x["capa"] or "Otras" for x in con})
CODS = sorted({x["codigo_entidad"] for x in con})
os.makedirs(os.path.join(AQUI, "visor"), exist_ok=True)
json.dump({"proyecto": PROYECTO, "aproximadas": [PREC.index(p) for p in PREC if p in APROX], "municipios": len({x["codigo_dane"] for x in con if x["codigo_dane"] in cent}), "precisiones": [ETIQUETA[p] for p in PREC], "capas": CAPAS,
           "entidades": [[c, NOMBRE_ENT.get(c, c), CAPAS.index(next(x["capa"] or "Otras" for x in con if x["codigo_entidad"] == c))] for c in CODS],
           "columnas": ["lat", "lon", "entidad", "precision", "nombre", "direccion", "municipio", "departamento", "telefono", "horario"],
           "filas": [[round(float(x["lat"]), 5), round(float(x["lon"]), 5), CODS.index(x["codigo_entidad"]), PREC.index(x["precision"]),
                      x["nombre"], x["direccion"], x["municipio"], x["departamento"], x["telefono"], x["horario"]] for x in con]},
          open(os.path.join(AQUI, "visor", "puntos.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
