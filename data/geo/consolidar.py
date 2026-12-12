"""Consolida la matriz de puntos georreferenciados de CiudadanIA (12-dic-2026). El nombre del proyecto vive solo en PROYECTO.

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

PROYECTO = "CiudadanIA"  # nombre del proyecto: cambiar solo aquí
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
RANGO = {"sede_oficial": 0, "geocodificado_direccion": 1, "legalapp_sede": 2, "geocodificado_nombre": 3, "centroide_municipio": 9}
ETIQUETA = {"sede_oficial": "Sede (fuente oficial)", "geocodificado_direccion": "Cuadra de la dirección (cruce de sus vías)", "legalapp_sede": "Sede según LegalApp",
            "geocodificado_nombre": "Ubicada por el nombre en OpenStreetMap", "centroide_municipio": "Aproximada: centro del municipio"}

def norm(s):
    s = unicodedata.normalize("NFD", (s or "").upper()); s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9 ]", " ", s)).strip()
VACIAS = set("DE LA EL LOS LAS DEL Y EN MUNICIPAL MUNICIPIO OFICINA SEDE".split())
def tokens(s): return {t for t in norm(s).split() if t not in VACIAS and len(t) > 1}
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
def es_centroide(x):
    c = cent.get(x["codigo_dane"])
    return rep[(round(x["_lat"], 5), round(x["_lon"], 5), x["_archivo"])] >= 4 and c is not None and km(x["_lat"], x["_lon"], *c) <= 0.3
oficiales = [x for x in oficiales if not es_centroide(x)] + geo_externos

# --- emparejar puntos oficiales con la base (mismo código de entidad y municipio; nombre o dirección parecidos)
por_cm = collections.defaultdict(list)
for b in base: por_cm[(b["codigo_entidad"], b["codigo_dane"])].append(b)
asignado, nuevos, pares = {}, [], []
n_of = collections.Counter((o["codigo_entidad"], o["codigo_dane"]) for o in oficiales)
for k, o in enumerate(oficiales):
    cands = por_cm.get((o["codigo_entidad"], o["codigo_dane"]), [])
    to, do = tokens(o.get("nombre")), set(dir_clave(o.get("direccion")).split())
    for b in cands:
        sc = max(jacc(to, tokens(b["nombre"])), jacc(do, set(dir_clave(b["direccion"]).split())) if len(do) >= 3 else 0)
        if sc >= 0.45 or (len(cands) == 1 and n_of[(o["codigo_entidad"], o["codigo_dane"])] == 1): pares.append((sc, k, b["id"]))
usado = set()
for sc, k, bid in sorted(pares, key=lambda t: -t[0]):  # emparejamiento uno a uno, primero los más parecidos
    if k in usado or bid in asignado: continue
    asignado[bid] = (oficiales[k], sc); usado.add(k)
nuevos = [o for k, o in enumerate(oficiales) if k not in usado]
# Duplicados entre fuentes: misma entidad a menos de ~50 m de un punto ya tomado. Gana la fuente oficial sobre OpenStreetMap.
def celda(o): return (o["codigo_entidad"], round(o["_lat"] / 0.0005), round(o["_lon"] / 0.0005))
ocupadas = {celda(o): o["_archivo"] for o, _ in asignado.values()}
antes, quedan = len(nuevos), []
for o in sorted(nuevos, key=lambda o: ("osm" in (o["_archivo"] + o.get("fuente", "")).lower(), o["_archivo"] == "geocodificado.csv")):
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
        o = asignado[b["id"]][0]; op.append((o["_lat"], o["_lon"], o.get("_prec", "sede_oficial"), o.get("fuente", o["_archivo"]), o.get("url_fuente", "")))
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
             direccion=o.get("direccion", ""), telefono="", correo="", web="", horario="", lat_legalapp="", lon_legalapp="", legalapp_es_centroide="sin dato")
    la, lo, prec, fu, url, met = resolver(b, [(o["_lat"], o["_lon"], o.get("_prec", "sede_oficial"), o.get("fuente", o["_archivo"]), o.get("url_fuente", ""))])
    filas.append((b, la, lo, prec, fu, url, met))

# --- puntos que se repiten entre muchas entidades distintas (posible centroide no detectado)
rep = collections.Counter((round(la, 5), round(lo, 5)) for b, la, lo, prec, *_ in filas if la is not None and prec != "centroide_municipio")
out = []
for b, la, lo, prec, fu, url, met in filas:
    sosp = la is not None and prec != "centroide_municipio" and rep[(round(la, 5), round(lo, 5))] >= 6
    out.append(dict(id=b["id"], codigo_entidad=b["codigo_entidad"], entidad=NOMBRE_ENT.get(b["codigo_entidad"], b["codigo_entidad"]), capa=b["capa"],
        tipo_institucion=b["tipo_institucion"], nombre=b["nombre"], departamento=b["departamento"], municipio=b["municipio"], codigo_dane=b["codigo_dane"],
        localidad=b["localidad"], direccion=b["direccion"], telefono=b["telefono"], correo=b["correo"], web=b["web"], horario=b["horario"],
        lat=f"{la:.6f}" if la is not None else "", lon=f"{lo:.6f}" if lo is not None else "", precision=prec, precision_texto=ETIQUETA.get(prec, "Sin coordenada"),
        sede_compartida="sí" if sosp else "no", validacion=met,
        alerta=(f"El nombre sugiere otro municipio ({dudoso[b['id']]}): confirmar la sede" if b["id"] in dudoso and prec == "centroide_municipio" else ""), fuente_coordenada=fu, url_fuente_coordenada=url, fuente_registro=b["fuente_registro"],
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
            reales = "centroide_municipio" not in (out[i]["precision"], out[j]["precision"]) and out[i]["lat"] and out[j]["lat"]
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

COLOR = {"sede_oficial": "ff2e8b57", "geocodificado_direccion": "ffd18b2e", "legalapp_sede": "ffb07a2e", "geocodificado_nombre": "ff2ea3d1", "centroide_municipio": "ff9e9e9e"}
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

def pct(v, q): return round(v[min(len(v) - 1, int(q * len(v)))], 3) if v else None
control = dict(sedes_comparadas=len(dist_control), mediana_km=pct(dist_control, .5), p75_km=pct(dist_control, .75), p90_km=pct(dist_control, .9),
               a_menos_de_300m=sum(d <= .3 for d in dist_control), a_menos_de_1km=sum(d <= 1 for d in dist_control))
res = dict(control_geocodificacion_vs_oficial=control, alertas_municipio=sum(1 for x in out if x["alerta"]), total=len(out), con_coordenada=len(con), por_precision=dict(collections.Counter(x["precision"] for x in out)),
    puntos_oficiales_leidos=len(oficiales), emparejados_con_base=len(asignado), oficiales_nuevos=len(nuevos), duplicados_quitados=duplicados_quitados, sedes_fusionadas=len(quitar), dane_asignado_por_poligono=dane_asignado, geocodificados_leidos=len(geo),
    municipios_con_poligono=len(poli), municipios_con_centroide=len(cent), descartes_por_validacion=dict(motivos),
    sede_compartida=sum(1 for x in out if x["sede_compartida"] == "sí"),
    por_entidad={c: dict(collections.Counter(x["precision"] for x in out if x["codigo_entidad"] == c)) for c in sorted({x["codigo_entidad"] for x in out})})
json.dump(res, open(os.path.join(S, "resumen.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in res.items() if k != "por_entidad"}, ensure_ascii=False, indent=1))

# --- datos del visor web (visor/puntos.json): una fila por sede, columnas fijas para que pese poco
PREC = ["sede_oficial", "geocodificado_direccion", "legalapp_sede", "geocodificado_nombre", "centroide_municipio"]
CAPAS = sorted({x["capa"] or "Otras" for x in con})
CODS = sorted({x["codigo_entidad"] for x in con})
os.makedirs(os.path.join(AQUI, "visor"), exist_ok=True)
json.dump({"proyecto": PROYECTO, "municipios": len({x["codigo_dane"] for x in con if x["codigo_dane"] in cent}), "precisiones": [ETIQUETA[p] for p in PREC], "capas": CAPAS,
           "entidades": [[c, NOMBRE_ENT.get(c, c), CAPAS.index(next(x["capa"] or "Otras" for x in con if x["codigo_entidad"] == c))] for c in CODS],
           "columnas": ["lat", "lon", "entidad", "precision", "nombre", "direccion", "municipio", "departamento", "telefono", "horario"],
           "filas": [[round(float(x["lat"]), 5), round(float(x["lon"]), 5), CODS.index(x["codigo_entidad"]), PREC.index(x["precision"]),
                      x["nombre"], x["direccion"], x["municipio"], x["departamento"], x["telefono"], x["horario"]] for x in con]},
          open(os.path.join(AQUI, "visor", "puntos.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
