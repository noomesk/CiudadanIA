"""Geocodificación de sedes sin coordenada real (ENTIAPP, equipo CiudadanIA, hackatón GovTech, 12-dic-2026).

Fuente de calles y sedes: extracto de OpenStreetMap para Colombia de Geofabrik (shapefile "free",
capas gis_osm_roads_free_1 y gis_osm_pois[_a]_free_1), licencia ODbL. Se procesa en local: no se
consulta ningún servicio en línea por fila (overpass-api.de bloqueó la IP durante el piloto).

Método por fila:
  1. Dirección con nomenclatura ("Carrera 73 # 59-12 SUR", "Calle 16 con Carrera 15") -> CRUCE de la
     vía principal (Carrera 73) con la vía generadora (Calle 59 Sur) buscadas por nombre exacto en OSM
     dentro de la caja del municipio. Nodo compartido o, si no se tocan, punto medio de la menor
     distancia si es < 60 m. Un solo lugar de cruce (si hay dos o más lugares a > 300 m, se descarta).
     precision = geocodificado_direccion (el punto queda en la esquina de la cuadra: error típico < 100 m).
  2. Si no hay cruce: sede por nombre o tipo en los POI de OSM (police, town_hall, courthouse o nombre con
     "Registraduría", "Comisaría", "Notaría 5"...). Debe ser inequívoca. precision = geocodificado_nombre.
  3. Todo punto debe caer dentro del polígono del municipio (fuentes/limites_municipios, MGN 2023).
     Calle suelta, municipio o región: se descarta.

Colas (en este orden): puertas de primer nivel de base_entidades.csv (ciudades principales, capitales,
resto), luego datos.gov.co (DG-*) y sedes territoriales de Cali (TP-*), luego el resto de la base.

Reanudable: cada intento queda en fuentes/geocodificacion_estado.csv; los puntos en fuentes/geocodificado.csv
(se escriben cada 100 filas). Comando: python3 -I scripts/geocodificar.py   (opciones: --limite N, --reiniciar)
"""
import csv, json, math, os, pickle, re, struct, sys, time, unicodedata, zlib, collections

AQUI = os.path.dirname(os.path.abspath(__file__)); GEO = os.path.dirname(AQUI); FUENTES = os.path.join(GEO, "fuentes")
BASE = os.path.join(GEO, "base_entidades.csv")
SALIDA = os.path.join(FUENTES, "geocodificado.csv")
ESTADO = os.path.join(FUENTES, "geocodificacion_estado.csv")
DIR_OSM = os.path.join(FUENTES, "osm_geofabrik")  # rango de bytes del zip de Geofabrik con vías y POI + directorio central
INDICE = os.path.join(AQUI, "_indice_osm.pkl")  # generado por este script a partir del zip (no es dato descargado)
LIMITES = os.path.join(FUENTES, "limites_municipios", "municipios_mgn2023_simplificado.geojson")
CAMPOS = ["fuente_id", "fuente", "codigo_entidad", "tipo", "nombre", "departamento", "municipio", "codigo_dane",
          "direccion", "lat", "lon", "precision", "fecha_dato", "url_fuente", "licencia"]
HOY = time.strftime("%Y-%m-%d")
FECHA_OSM = "2026-12-10 (extracto Geofabrik)"
URL_OSM = "https://download.geofabrik.de/south-america/colombia/colombia-latest-free.shp.zip"

PRIMER_NIVEL = {"COM", "INS", "PER", "CJ", "CC", "CJU", "ICBF", "ITR", "DEF", "FIS", "MED", "UV", "REG", "JFA", "JCM", "ALC"}
GRANDES = {"11001": 25000, "05001": 13000, "76001": 13000, "08001": 11000, "13001": 12000}
CAPITALES = {"05001", "08001", "11001", "13001", "15001", "17001", "18001", "19001", "20001", "23001", "25001", "27001",
             "41001", "44001", "47001", "50001", "52001", "54001", "63001", "66001", "68001", "70001", "73001", "76001",
             "81001", "85001", "86001", "88001", "91001", "94001", "95001", "97001", "99001"}
CIUDADES_TOP = {"11001", "05001", "76001", "08001"}


def norm(s):
    s = unicodedata.normalize("NFD", (s or "").upper())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9#\- ]", " ", s)).strip()


# ---------------------------------------------------------------- análisis de la dirección
TIPOS = [(r"AVENIDA CALLE|AV CALLE|AV CL|AC", "C"), (r"AVENIDA CARRERA|AV CARRERA|AV KR|AV CRA|AK", "K"),
         (r"CALLE|CALLLE|CLLE|CLL|CL", "C"), (r"DIAGONAL|DIAG|DG", "C"),
         (r"CARRERA|CARRRERA|CRA|KRA|KR|CR|K", "K"), (r"TRANSVERSAL|TRANSV|TV|TR", "K"), (r"AVENIDA|AV", "A")]
RX_TIPO = "|".join(p for p, _ in TIPOS)
NOMBRE_OSM = {"C": "Calle|Diagonal|Avenida Calle|Av\\.? Calle", "K": "Carrera|Transversal|Avenida Carrera|Av\\.? Carrera",
              "A": "Avenida|Av\\.?", "X": "Calle|Diagonal|Avenida Calle|Carrera|Transversal|Avenida Carrera|Avenida"}
LET = r"(?P<l{0}>[A-H](?![A-Z]))?\s*(?P<b{0}>BIS)?\s*(?:[A-H](?![A-Z]))?\s*(?P<c{0}>SUR|ESTE|NORTE|OESTE|N(?![A-Z]))?"
RX_PLACA = re.compile(rf"\b(?P<tipo>{RX_TIPO})\b\s*(?P<n1>\d{{1,3}})\s*{LET.format(1)}"
                      rf"\s*(?:#|NO\b|N\b|NUMERO|NRO)?\s*(?P<n2>\d{{1,3}})\s*{LET.format(2)}\s*-\s*\d+(?P<resto>.*)$")
RX_NUMERAL = re.compile(rf"\b(?P<tipo>{RX_TIPO})\b\s*(?P<n1>\d{{1,3}})\s*{LET.format(1)}\s*#\s*(?P<n2>\d{{1,3}})\s*{LET.format(2)}(?P<resto>(?:\s.*)?)$")
RX_CRUCE = re.compile(rf"\b(?P<tipo>{RX_TIPO})\b\s*(?P<n1>\d{{1,3}})\s*{LET.format(1)}\s*(?:CON|Y|,|X|CRUCE)?\s*"
                      rf"\b(?P<tipo2>{RX_TIPO})\b\s*(?P<n2>\d{{1,3}})\s*{LET.format(2)}")


def clase_de(t):
    return next(c for p, c in TIPOS if re.fullmatch(p, t))


def analizar(direccion):
    d = norm(direccion).replace(" - ", "-")
    d = re.sub(r"\bN[O]?\s*\.?\s*(?=\d)", "# ", d)
    m = RX_PLACA.search(d) or RX_NUMERAL.search(d); cruce = False
    if not m:
        m = RX_CRUCE.search(d); cruce = True
        if not m: return None
    c1 = clase_de(m.group("tipo"))
    c2 = clase_de(m.group("tipo2")) if cruce else {"C": "K", "K": "C", "A": "X"}[c1]
    if c1 == c2 and c1 != "A": return None
    def card(k):
        v = m.group(f"c{k}")
        return {"N": "NORTE"}.get(v, v) if v else None
    resto = "" if cruce else (m.group("resto") or "")
    extra = set(re.findall(r"\b(SUR|ESTE|NORTE|OESTE)\b", resto[:14]))
    return {"c1": c1, "n1": m.group("n1").lstrip("0") or "0", "l1": m.group("l1") or "", "b1": bool(m.group("b1")), "k1": card(1),
            "c2": c2, "n2": m.group("n2").lstrip("0") or "0", "l2": m.group("l2") or "", "b2": bool(m.group("b2")), "k2": card(2),
            "extra": extra}


# Nombres propios de vías arteriales con número (solo cuando la dirección no trae letra ni cardinal).
ALIAS = {
    "11001": {("K", "14"): "Avenida Caracas", ("K", "30"): "Avenida Norte[ -]Quito[ -]Sur|Avenida Ciudad de Quito|Avenida NQS",
              ("K", "7"): "Carrera S.ptima|Avenida Alberto Lleras Camargo", ("K", "10"): "Avenida Fernando Mazuera",
              ("K", "45"): "Autopista Norte|Avenida Paseo de los Libertadores", ("K", "68"): "Avenida Congreso Eucar.stico",
              ("K", "72"): "Avenida Boyac.", ("K", "86"): "Avenida Ciudad de Cali", ("C", "26"): "Avenida El Dorado|Avenida Jorge Eli.cer Gait.n",
              ("C", "13"): "Avenida Centenario", ("C", "6"): "Avenida de los Comuneros|Avenida Los Comuneros", ("C", "80"): "Autopista Medell.n|Avenida Medell.n",
              ("K", "50"): "Avenida Batallón Caldas", ("C", "1"): "Avenida Primera", ("K", "15"): "Avenida Carrera 15", ("K", "9"): "Avenida Carrera 9"},
    "05001": {("K", "80"): "Avenida 80", ("K", "43A"): "Avenida El Poblado", ("K", "46"): "Avenida Oriental", ("C", "44"): "Avenida San Juan",
              ("C", "50"): "Avenida Colombia", ("K", "52"): "Avenida Carabobo", ("K", "48"): "Avenida Las Vegas", ("C", "33"): "Avenida 33",
              ("C", "30"): "Avenida 30", ("C", "10"): "Avenida 10", ("K", "65"): "Avenida 65", ("K", "70"): "Avenida 70", ("C", "80"): "Avenida 80"},
}


def regex_vias(a, dane=None):
    """Expresiones para el nombre OSM de la vía principal y de la generadora.
    SUR modifica la vía tipo calle; ESTE la tipo carrera; NORTE/OESTE se aplican a la vía que los trae."""
    def una(i):
        clase, num, letra, bis, k = a[f"c{i}"], a[f"n{i}"], a[f"l{i}"], a[f"b{i}"], a[f"k{i}"]
        cards = {k} if k else set()
        for e in a["extra"]:
            if (e == "SUR" and clase in ("C", "X")) or (e == "ESTE" and clase in ("K", "X")): cards.add(e)
        letra_rx = f" ?{letra}" if letra else ""
        bis_rx = " ?Bis" if bis else ""
        if cards:
            suf = " " + sorted(cards)[0].capitalize()
        else:
            suf = "( Norte| Oeste)?" if clase in ("A", "X") else "( Norte)?"
        rx = f"^({NOMBRE_OSM[clase]}) 0*{num}{letra_rx}{bis_rx}{suf}$"
        al = ALIAS.get(dane, {}).get((clase, num + letra))
        if al and not cards and not bis: rx += f"|^({al})$"
        return rx
    return una(1), una(2)


# ---------------------------------------------------------------- lectura del shapefile (sin dependencias)
def leer_dbf(b, campos):
    n, hlen, rlen = struct.unpack("<IHH", b[4:12])
    defs, pos, off = {}, 32, 1
    while b[pos] != 0x0D:
        nombre = b[pos:pos + 11].split(b"\0")[0].decode("latin-1"); ln = b[pos + 16]
        defs[nombre] = (off, ln); off += ln; pos += 32
    sel = [(c, defs[c]) for c in campos]
    for i in range(n):
        base = hlen + i * rlen
        yield {c: b[base + o:base + o + l].decode("utf-8", "replace").strip() for c, (o, l) in sel}


def leer_shp(b):
    pos = 100
    while pos < len(b):
        _, clen = struct.unpack(">ii", b[pos:pos + 8]); rec = b[pos + 8:pos + 8 + clen * 2]; pos += 8 + clen * 2
        st = struct.unpack("<i", rec[:4])[0]
        if st == 1:
            x, y = struct.unpack("<dd", rec[4:20]); yield [[(y, x)]]
        elif st in (3, 5):
            nparts, npts = struct.unpack("<ii", rec[36:44])
            partes = list(struct.unpack(f"<{nparts}i", rec[44:44 + 4 * nparts])) + [npts]
            p0 = 44 + 4 * nparts
            xy = struct.unpack(f"<{2 * npts}d", rec[p0:p0 + 16 * npts])
            yield [[(round(xy[2 * j + 1], 7), round(xy[2 * j], 7)) for j in range(partes[k], partes[k + 1])] for k in range(nparts)]
        else:
            yield []


RX_VIA_OSM = re.compile(r"^(Avenida|Av\.?|Calle|Carrera|Diagonal|Transversal)\b", re.I)
KEYWORDS = re.compile(r"Registradur|Comisar|Inspecci|Personer|Casa de (la )?Justicia|Centro de Convivencia|Conciliaci|Consultorio Jur|"
                      r"ICBF|Bienestar Familiar|Ministerio del Trabajo|Defensor|Fiscal|Medicina Legal|V.ctimas|Notar|Procuradur|"
                      r"Instrumentos P|Alcald|Palacio|Polic|Juzgado|Tr.nsito|INPEC|Penitenciari|C.rcel|Colpensiones|Secretar|CAI\b", re.I)
CELDA = 0.05


def construir_indice():
    print("construyendo índice OSM desde el zip (una sola vez)...", flush=True)
    directorio = json.load(open(os.path.join(DIR_OSM, "directorio_zip.json")))
    inicio = int(open(os.path.join(DIR_OSM, "rango_inicio.txt")).read())
    rango = open(os.path.join(DIR_OSM, "rango_vias_pois.bin"), "rb").read()
    class Z:
        @staticmethod
        def read(nombre):
            lo, csize, usize, metodo = directorio[nombre]; o = lo - inicio
            if rango[o:o + 4] != b"PK\x03\x04": raise ValueError("cabecera local no encontrada: " + nombre)
            nl, el = struct.unpack("<HH", rango[o + 26:o + 30]); d = rango[o + 30 + nl + el:o + 30 + nl + el + csize]
            out = zlib.decompressobj(-15).decompress(d) if metodo == 8 else d
            if len(out) != usize: raise ValueError("tamaño inesperado: " + nombre)
            return out
    z = Z()
    vias = collections.defaultdict(list)  # celda -> [(nombre, polilínea)]
    shp = z.read("gis_osm_roads_free_1.shp"); dbf = z.read("gis_osm_roads_free_1.dbf")
    for geo, at in zip(leer_shp(shp), leer_dbf(dbf, ["name"])):
        nm = at["name"]
        if not nm or not RX_VIA_OSM.match(nm): continue
        for parte in geo:
            if len(parte) < 2: continue
            for c in {(math.floor(p[0] / CELDA), math.floor(p[1] / CELDA)) for p in parte}: vias[c].append((nm, parte))
    del shp, dbf
    pois = collections.defaultdict(list)
    for capa in ("gis_osm_pois_free_1", "gis_osm_pois_a_free_1"):
        shp = z.read(capa + ".shp"); dbf = z.read(capa + ".dbf")
        for geo, at in zip(leer_shp(shp), leer_dbf(dbf, ["fclass", "name"])):
            if not geo or not geo[0]: continue
            if at["fclass"] in ("police", "town_hall", "courthouse") or (at["name"] and KEYWORDS.search(at["name"])):
                pts = geo[0]; p = (sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts))
                pois[(math.floor(p[0] / CELDA), math.floor(p[1] / CELDA))].append((p, at["fclass"], at["name"]))
    with open(INDICE, "wb") as fh: pickle.dump((dict(vias), dict(pois)), fh, protocol=4)
    print("índice listo", sum(len(v) for v in vias.values()), "tramos;", sum(len(v) for v in pois.values()), "POI", flush=True)


# ---------------------------------------------------------------- geometría
def dist_m(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(min(1, h)))


def seg_cercanos(ga, gb):
    k = math.cos(math.radians(ga[0][0][0]))
    def p(q): return (q[1] * k * 111320, q[0] * 110540)
    def proy(pt, s1, s2):
        (x, y), (x1, y1), (x2, y2) = pt, s1, s2; dx, dy = x2 - x1, y2 - y1; L = dx * dx + dy * dy
        t = 0 if L == 0 else max(0, min(1, ((x - x1) * dx + (y - y1) * dy) / L)); return (x1 + t * dx, y1 + t * dy)
    mejor = (1e18, None)
    for a in ga:
        pa = [p(q) for q in a]
        for b in gb:
            pb = [p(q) for q in b]
            for i in range(len(pa) - 1):
                for j in range(len(pb) - 1):
                    for pt, s1, s2 in ((pa[i], pb[j], pb[j + 1]), (pa[i + 1], pb[j], pb[j + 1]), (pb[j], pa[i], pa[i + 1]), (pb[j + 1], pa[i], pa[i + 1])):
                        q = proy(pt, s1, s2); d = math.hypot(pt[0] - q[0], pt[1] - q[1])
                        if d < mejor[0]: mejor = (d, ((pt[1] + q[1]) / 2 / 110540, (pt[0] + q[0]) / 2 / (k * 111320)))
    return mejor


def en_poligono(p, geom):
    y, x = p
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    for poly in polys:
        dentro = False
        for anillo in poly:
            j = len(anillo) - 1
            for i in range(len(anillo)):
                xi, yi = anillo[i][0], anillo[i][1]; xj, yj = anillo[j][0], anillo[j][1]
                if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi: dentro = not dentro
                j = i
        if dentro: return True
    return False


def agrupar(pts, umbral=300):
    grupos = []
    for p in pts:
        for gr in grupos:
            if dist_m(gr[0], p) < umbral: gr.append(p); break
        else: grupos.append([p])
    return grupos


# ---------------------------------------------------------------- geocodificador
PALABRA = {"REG": "Registradur", "COM": "Comisar", "INS": "Inspecci", "PER": "Personer", "CJ": "Casa de (la )?Justicia|Centro de Convivencia",
           "CC": "Conciliaci", "CJU": "Consultorio Jur", "ICBF": "ICBF|Bienestar Familiar", "ITR": "Ministerio del Trabajo|Inspecci.n de Trabajo",
           "DEF": "Defensor.a del Pueblo", "FIS": "Fiscal.a", "MED": "Medicina Legal", "UV": "V.ctimas", "NOT": "Notar", "PRO": "Procuradur",
           "ORIP": "Instrumentos P", "ALC": "Alcald.a|Palacio Municipal", "POL": "Polic.a|CAI\\b", "TTO": "Tr.nsito", "INPEC": "INPEC|Penitenciari|C.rcel",
           "COLP": "Colpensiones", "SED": "Secretar.a de Educaci", "SSM": "Secretar.a de Salud"}
FCLASS = {"ALC": "town_hall", "POL": "police"}
GENERICAS = set("DE DEL LA LAS LOS EL Y EN PARA CON MUNICIPAL MUNICIPIO JUZGADO PROMISCUO CIRCUITO PENAL CIVIL FAMILIA SEDE OFICINA "
                "REGISTRADURIA COMISARIA INSPECCION POLICIA PERSONERIA CENTRO CONCILIACION ARBITRAJE ESTACION NOTARIA ALCALDIA "
                "SECRETARIA SALUD CASA JUSTICIA CONSULTORIO JURIDICO UNIVERSIDAD REGIONAL ZONAL SUBESTACION ESPECIAL DISTRITAL "
                "NACIONAL COLOMBIA COLOMBIANO INSTITUTO BIENESTAR FAMILIAR DEFENSORIA PUEBLO FISCALIA GENERAL NACION".split())


class Geo:
    def __init__(self):
        if not os.path.exists(INDICE): construir_indice()
        with open(INDICE, "rb") as fh: self.vias, self.pois = pickle.load(fh)
        feats = json.load(open(LIMITES, encoding="utf-8"))["features"]
        self.limites = {f["properties"]["codigo_dane"]: f["geometry"] for f in feats}
        # nombres de municipio para detectar filas cuyo nombre apunta a OTRO municipio (error de origen en LegalApp)
        ambiguos = {"BOLIVAR", "SUCRE", "CORDOBA", "CALDAS", "NARINO", "SANTANDER", "SAN CRISTOBAL", "CANDELARIA", "LA UNION", "CENTRO",
                    "LA PAZ", "EL CARMEN", "LA VEGA", "GUADALUPE", "SANTA ROSA", "RICAURTE", "ARGELIA", "BELEN", "LA VICTORIA", "TOLEDO", "COLOMBIA", "CIUDAD BOLIVAR", "SAN JUAN", "SAN LUIS", "SAN JOSE", "SANTA ANA", "VILLA RICA"}
        self.nom_mpio = {}
        for f in feats:
            m = re.sub(r" D C$", "", norm(f["properties"]["mpio_cnmbr"]).replace("-", " "))
            if len(m) >= 5 and m not in ambiguos: self.nom_mpio.setdefault(m, set()).add(f["properties"]["codigo_dane"])
        self.rx_mpio = re.compile(r"(?:^|\s)(" + "|".join(sorted(map(re.escape, self.nom_mpio), key=len, reverse=True)) + r")(?:\s*-\s*[A-Z ]+)?$")

    def otro_municipio(self, fila):
        if fila["codigo_entidad"] in ("POL", "INS", "COM"): return None  # suelen llevar nombre de corregimiento o barrio
        n = norm(fila["nombre"]).replace("#", " ")
        m = self.rx_mpio.search(n)
        if not m: return None
        codes = self.nom_mpio[m.group(1)]
        if fila["codigo_dane"] in codes: return None
        if m.group(1) in norm(fila.get("localidad", "")) or m.group(1) in norm(fila["municipio"]): return None
        return m.group(1)

    def caja(self, centro, radio):
        dlat = radio / 110540; dlon = radio / (111320 * math.cos(math.radians(centro[0])))
        for i in range(math.floor((centro[0] - dlat) / CELDA), math.floor((centro[0] + dlat) / CELDA) + 1):
            for j in range(math.floor((centro[1] - dlon) / CELDA), math.floor((centro[1] + dlon) / CELDA) + 1):
                yield (i, j)

    def dentro(self, p, dane):
        g = self.limites.get(dane)
        return True if g is None else en_poligono(p, g)

    def geocodificar(self, fila, centro, radio):
        dane, cod = fila["codigo_dane"], fila["codigo_entidad"]
        otro = self.otro_municipio(fila)
        if otro: return None, None, f"el nombre apunta a otro municipio ({otro}); municipio de origen dudoso"
        celdas = list(self.caja(centro, radio))
        a = analizar(fila["direccion"]); motivo = "dirección sin nomenclatura"
        if a:
            r1, r2 = (re.compile(x, re.I) for x in regex_vias(a, dane))
            ga, gb, vistos = [], [], set()
            for c in celdas:
                for nm, parte in self.vias.get(c, ()):
                    if id(parte) in vistos: continue
                    if r1.match(nm): ga.append(parte); vistos.add(id(parte))
                    elif r2.match(nm): gb.append(parte); vistos.add(id(parte))
            ga = [g for g in ga if self.dentro(g[len(g) // 2], dane) or self.dentro(g[0], dane)]
            gb = [g for g in gb if self.dentro(g[len(g) // 2], dane) or self.dentro(g[0], dane)]
            if ga and gb:
                sa = {p for g in ga for p in g}
                comunes = [p for g in gb for p in g if p in sa and self.dentro(p, dane)]
                if comunes:
                    gr = agrupar(comunes)
                    if len(gr) == 1: return gr[0][0], "geocodificado_direccion", "cruce de vías, nodo compartido"
                    motivo = f"cruce ambiguo ({len(gr)} lugares)"
                else:
                    d, p = seg_cercanos(ga, gb)
                    if d < 60 and self.dentro(p, dane): return p, "geocodificado_direccion", f"cruce de vías, separación {d:.0f} m"
                    motivo = f"las vías no se cruzan ({d:.0f} m)"
            else:
                motivo = f"vías en OSM: principal={len(ga)} generadora={len(gb)}"
        pal = PALABRA.get(cod, "Juzgado|Palacio de Justicia" if cod.startswith("J") else None)
        fcl = FCLASS.get(cod, "courthouse" if cod.startswith("J") else None)
        cands = []
        for c in celdas:
            for p, fc, nm in self.pois.get(c, ()):
                if (pal and nm and re.search(pal, nm, re.I)) or (fcl and fc == fcl):
                    if self.dentro(p, dane) and dist_m(p, centro) <= radio: cands.append((p, nm or ""))
        if cands:
            excl = GENERICAS | set(norm(fila["municipio"]).split()) | set(norm(fila["departamento"]).split())
            toks = [t for t in norm(fila["nombre"]).replace("#", " ").replace("-", " ").split() if t.isdigit() or (len(t) > 2 and t not in excl)]
            nums = {t.lstrip("0") for t in toks if t.isdigit()}
            def puntaje(nm):
                ns = set(norm(nm).replace("#", " ").replace("-", " ").split()); nn = {y.lstrip("0") for y in ns if y.isdigit()}
                if nums and not (nums & nn): return -1
                if not nums and nn and cod in ("NOT", "COM", "JCM", "JPE", "JFA", "JLA", "JAD", "FIS", "INS", "CJU"): return -1
                return sum(1 for x in toks if not x.isdigit() and x in ns) + (1 if nums else 0)
            pun = [(puntaje(nm), p, nm) for p, nm in cands]; pun = [x for x in pun if x[0] >= 0]
            grande = dane in CAPITALES or dane in GRANDES
            fuertes = sorted([x for x in pun if x[0] >= 1], key=lambda x: -x[0])
            if fuertes and (len(fuertes) == 1 or fuertes[0][0] > fuertes[1][0] or dist_m(fuertes[0][1], fuertes[1][1]) < 150):
                return fuertes[0][1], "geocodificado_nombre", f"por nombre: {fuertes[0][2][:60]}"
            if not grande and not nums and pun and all(dist_m(pun[0][1], x[1]) < 150 for x in pun):
                return pun[0][1], "geocodificado_nombre", f"por tipo, única en el municipio: {pun[0][2][:60]}"
            motivo += f"; {len(pun)} candidatos por nombre sin coincidencia inequívoca"
        return None, None, motivo


# ---------------------------------------------------------------- colas
def cargar_base():
    filas = list(csv.DictReader(open(BASE, encoding="utf-8")))
    cent = collections.defaultdict(collections.Counter)
    for f in filas:
        if f["legalapp_es_centroide"] == "sí" and f["lat_legalapp"]:
            cent[f["codigo_dane"]][(round(float(f["lat_legalapp"]), 6), round(float(f["lon_legalapp"]), 6))] += 1
    return filas, {k: v.most_common(1)[0][0] for k, v in cent.items()}


def indice_municipios():
    lim = json.load(open(LIMITES, encoding="utf-8"))["features"]
    por_par, por_mpio = {}, collections.defaultdict(set)
    for f in lim:
        pr = f["properties"]; m = norm(pr["mpio_cnmbr"]).replace("-", " "); d = norm(pr["dpto_cnmbr"])
        m = re.sub(r"\s+", " ", m)
        por_par[(d, m)] = pr["codigo_dane"]; por_mpio[m].add(pr["codigo_dane"])
    alias = {"BOGOTA": "BOGOTA D C", "CARTAGENA": "CARTAGENA DE INDIAS", "CUCUTA": "SAN JOSE DE CUCUTA", "TUMACO": "SAN ANDRES DE TUMACO",
             "MOMPOX": "SANTA CRUZ DE MOMPOX", "MOMPOS": "SANTA CRUZ DE MOMPOX", "SAN ANDRES": "SAN ANDRES", "UBATE": "VILLA DE SAN DIEGO DE UBATE",
             "GUADALAJARA DE BUGA": "GUADALAJARA DE BUGA", "BUGA": "GUADALAJARA DE BUGA", "TOLU": "SANTIAGO DE TOLU", "PURIFICACION": "PURIFICACION"}
    def buscar(dpto, mpio):
        m = re.sub(r"\s*\(.*$", "", mpio or ""); m = norm(m).replace("-", " "); m = re.sub(r",.*$", "", m).strip()
        m = re.sub(r" D C$| DISTRITO.*$", "", m).strip()
        dn = norm(dpto)
        if m.startswith("BOGOTA") or dn.startswith("BOGOTA"): return "11001"
        m = re.sub(r"^(\w+) O (EL|LA) \1$", r"\2 \1", m)  # "Doncello o el Doncello"
        for cand in dict.fromkeys([m, alias.get(m, m)]):
            sc = cand.replace(" ", "")
            for (d, mm), code in por_par.items():
                if mm.replace(" ", "") == sc and d[:5] == dn[:5]: return code
            if len(por_mpio.get(cand, ())) == 1: return next(iter(por_mpio[cand]))
            pref = [code for (d, mm), code in por_par.items() if d[:5] == dn[:5] and (mm.startswith(cand + " ") or cand.startswith(mm + " "))]
            if len(pref) == 1: return pref[0]
        return None
    return buscar


def cargar_extras():
    buscar = indice_municipios(); out = []; sin = collections.Counter()
    defs = [("casas_justicia", "CJ", "bmcc-69wd", "casa_de_justicia", "direcci_n", "municipio", "Casa de justicia / centro de convivencia"),
            ("centros_conciliacion", "CC", "7p9a-zd9k", "nombre", "direcci_n_centro", "ciudad", "Centro de conciliación"),
            ("consultorios", "CJU", "4cym-4b76", "universidad", "direccion", "ciudad", "Consultorio jurídico"),
            ("policia_atencion", "POL", "wh4c-p92i", "oficina", "direcci_n", "municipio", "Atención al ciudadano Policía")]
    for nom, cod, did, cnom, cdir, cmun, tipo in defs:
        ruta = os.path.join(FUENTES, f"datosgov_{nom}", "datos.json")
        if not os.path.exists(ruta): continue
        lic = ""
        try: lic = (json.load(open(os.path.join(FUENTES, f"datosgov_{nom}", "metadata.json"), encoding="utf-8")).get("license") or {}).get("name", "")
        except Exception: pass
        for i, x in enumerate(json.load(open(ruta, encoding="utf-8"))):
            dire = (x.get(cdir) or "").strip()
            if not dire or norm(dire) in ("SIN REGISTRO", "NULL", "N A"): continue
            nombre = (x.get(cnom) or "").strip()
            if nom == "consultorios": nombre = f"Consultorio jurídico {nombre}"
            if nom == "policia_atencion": nombre = f"{nombre.title()} - {x.get('unidad', '').title()}".strip(" -")
            mpio = x.get(cmun) or ""; dpto = x.get("departamento") or ""
            dane = buscar(dpto, mpio)
            if not dane: sin[nom] += 1; continue
            out.append({"id": f"DG-{nom}-{i}", "codigo_entidad": cod, "tipo_institucion": tipo, "nombre": nombre, "departamento": dpto.upper(),
                        "municipio": mpio.upper(), "codigo_dane": dane, "direccion": dire, "url_fuente": f"https://www.datos.gov.co/d/{did}",
                        "fuente": f"datos.gov.co {did}", "licencia_fuente": lic})
    ruta = os.path.join(FUENTES, "territorial_pendientes_geocodificar.csv")
    if os.path.exists(ruta):
        for i, x in enumerate(csv.DictReader(open(ruta, encoding="utf-8")), 1):
            if not x.get("direccion"): continue
            out.append({"id": f"TP-{i}", "codigo_entidad": x["codigo_entidad"], "tipo_institucion": x.get("tipo", ""), "nombre": x["nombre"],
                        "departamento": x["departamento"], "municipio": x["municipio"], "codigo_dane": x["codigo_dane"].zfill(5),
                        "direccion": x["direccion"], "url_fuente": x.get("url_fuente", ""), "fuente": x.get("fuente", ""), "licencia_fuente": x.get("licencia", "")})
    if sin: print("extras sin código DANE (omitidas):", dict(sin), flush=True)
    return out


def centro_poligono(geom):
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    anillo = max((p[0] for p in polys), key=len)
    return (sum(q[1] for q in anillo) / len(anillo), sum(q[0] for q in anillo) / len(anillo))


def radio_de(dane):
    return GRANDES.get(dane, 7000 if dane in CAPITALES else 3500)


def fila_salida(f, p, prec, det):
    extra = f.get("fuente")
    fuente = f"OpenStreetMap/Geofabrik ({det})" + (f"; dirección de {extra}" if extra else "; dirección de LegalApp")
    url = URL_OSM + (f" | dirección: {f['url_fuente']}" if f.get("url_fuente") else "")
    lic = "ODbL 1.0 (© colaboradores de OpenStreetMap)" + (f"; dirección: {f['licencia_fuente']}" if f.get("licencia_fuente") else "")
    return {"fuente_id": f["id"], "fuente": fuente, "codigo_entidad": f["codigo_entidad"], "tipo": f.get("tipo_institucion", ""),
            "nombre": f["nombre"], "departamento": f["departamento"], "municipio": f["municipio"], "codigo_dane": f["codigo_dane"].zfill(5),
            "direccion": f["direccion"], "lat": f"{p[0]:.6f}", "lon": f"{p[1]:.6f}", "precision": prec, "fecha_dato": FECHA_OSM,
            "url_fuente": url, "licencia": lic}


def preparar():
    g = Geo()
    filas, centros = cargar_base()
    for dane, geom in g.limites.items(): centros.setdefault(dane, centro_poligono(geom))
    return g, filas, centros


def principal():
    args = sys.argv[1:]
    limite = int(args[args.index("--limite") + 1]) if "--limite" in args else None
    if "--reiniciar" in args:
        for r in (SALIDA, ESTADO):
            if os.path.exists(r): os.remove(r)
    g, filas, centros = preparar()
    extras = cargar_extras()
    def prio(f):
        if f["id"].startswith(("DG-", "TP-")): return 3
        dane, pn = f["codigo_dane"], f["codigo_entidad"] in PRIMER_NIVEL
        if pn and dane in CIUDADES_TOP: return 0
        if pn and dane in CAPITALES: return 1
        if pn: return 2
        return 4 if dane in CAPITALES else 5
    hechos = {r["id"] for r in csv.DictReader(open(ESTADO, encoding="utf-8"))} if os.path.exists(ESTADO) else set()
    todas = [f for f in filas if f["legalapp_es_centroide"] != "no"] + extras
    pend = [f for f in todas if f["id"] not in hechos and f["codigo_dane"] in centros]
    pend.sort(key=lambda f: (prio(f), f["codigo_dane"], f["id"]))
    if limite: pend = pend[:limite]
    print(f"pendientes: {len(pend)} (ya intentadas: {len(hechos)}; extras DG/TP: {len(extras)})", flush=True)
    nuevo_e, nuevo_s = not os.path.exists(ESTADO), not os.path.exists(SALIDA)
    est = open(ESTADO, "a", encoding="utf-8", newline=""); sal = open(SALIDA, "a", encoding="utf-8", newline="")
    we = csv.writer(est); ws = csv.DictWriter(sal, fieldnames=CAMPOS)
    if nuevo_e: we.writerow(["id", "codigo_entidad", "codigo_dane", "resultado", "detalle", "fecha"])
    if nuevo_s: ws.writeheader()
    be, bs, ok = [], [], 0
    for i, f in enumerate(pend, 1):
        dane = f["codigo_dane"]
        try:
            p, prec, det = g.geocodificar(f, centros[dane], radio_de(dane))
        except Exception as e:
            p, prec, det = None, None, f"error: {e}"
        if p and not (-4.3 <= p[0] <= 13.5 and -82 <= p[1] <= -66.8): p, prec, det = None, None, "fuera de Colombia"
        if p: ok += 1; bs.append(fila_salida(f, p, prec, det))
        be.append([f["id"], f["codigo_entidad"], dane, prec or "no_encontrado", det, HOY])
        if i % 100 == 0 or i == len(pend):
            ws.writerows(bs); we.writerows(be); sal.flush(); est.flush(); bs, be = [], []
            print(f"{time.strftime('%H:%M:%S')} {i}/{len(pend)} con punto: {ok}", flush=True)
    sal.close(); est.close()


if __name__ == "__main__":
    principal()
