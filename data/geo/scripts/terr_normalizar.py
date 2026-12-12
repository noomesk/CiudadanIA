"""Normaliza fuentes territoriales (Bogota, Medellin, Cali) al formato del BRIEF_GEO.
Uso: <python con shapely> -I scripts/terr_normalizar.py
Solo LEE los archivos descargados en fuentes/<fuente>/ (datos no confiables; nada se ejecuta).
Valida: rango Colombia y que el punto caiga en el poligono de su municipio (MGN DANE 2023, tolerancia ~500 m)."""
import csv, json, os, re, unicodedata
from collections import Counter, defaultdict
from shapely.geometry import shape, Point

GEO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = os.path.join(GEO, "fuentes")
COLS = ["fuente_id", "fuente", "codigo_entidad", "tipo", "nombre", "departamento", "municipio", "codigo_dane",
        "direccion", "lat", "lon", "precision", "fecha_dato", "url_fuente", "licencia"]
MUN = {"11001": ("BOGOTÁ, D.C.", "BOGOTÁ, D.C."), "05001": ("ANTIOQUIA", "MEDELLÍN"), "76001": ("VALLE DEL CAUCA", "CALI")}
CCBYSA = "CC BY-SA 4.0"

# poligonos municipales
POLY = {}
for ft in json.load(open(os.path.join(F, "limites_municipios/municipios_mgn2023_simplificado.geojson"), encoding="utf-8"))["features"]:
    if ft["properties"]["codigo_dane"] in MUN:
        POLY[ft["properties"]["codigo_dane"]] = shape(ft["geometry"]).buffer(0.005)

LOG = defaultdict(Counter)
PEND = []  # registros sin coordenada (para el agente de geocodificacion)


def txt(v):
    if v is None:
        return ""
    return re.sub(r"\s+", " ", str(v)).strip()


def norm(s):
    s = unicodedata.normalize("NFD", txt(s).lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def pt_from_geom(g):
    if not g:
        return None
    if g["type"] == "Point":
        return g["coordinates"][0], g["coordinates"][1]
    p = shape(g).representative_point()  # punto dentro del predio/edificacion
    return p.x, p.y


def merc2wgs(x, y):
    import math
    lon = x / 6378137.0 * 180 / math.pi
    lat = (2 * math.atan(math.exp(y / 6378137.0)) - math.pi / 2) * 180 / math.pi
    return lon, lat


def row(fid, fuente, cod, tipo, nombre, dane, direccion, lon, lat, fecha, url, lic, archivo):
    dep, mun = MUN[dane]
    r = dict(fuente_id=fid, fuente=fuente, codigo_entidad=cod, tipo=tipo, nombre=txt(nombre), departamento=dep,
             municipio=mun, codigo_dane=dane, direccion=txt(direccion), lat="", lon="", precision="",
             fecha_dato=fecha, url_fuente=url, licencia=lic)
    if lon is None or lat is None:
        PEND.append(r); LOG[archivo]["sin_coordenada"] += 1
        return None
    if not (-4.3 <= lat <= 13.5 and -82 <= lon <= -66.8):
        LOG[archivo]["fuera_colombia"] += 1; return None
    if not POLY[dane].contains(Point(lon, lat)):
        LOG[archivo]["fuera_municipio"] += 1; return None
    r.update(lat=f"{lat:.6f}", lon=f"{lon:.6f}", precision="sede_oficial")
    LOG[archivo]["ok"] += 1
    return r


def write(name, rows):
    rows = [r for r in rows if r]
    seen, out = set(), []
    for r in rows:  # quita duplicados exactos (mismo nombre + mismo punto)
        k = (r["codigo_entidad"], norm(r["nombre"]), r["lat"], r["lon"])
        if k in seen:
            LOG[name]["duplicado"] += 1; continue
        seen.add(k); out.append(r)
    p = os.path.join(F, f"territorial_{name}.csv")
    with open(p, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS); w.writeheader(); w.writerows(out)
    LOG[name]["filas_csv"] = len(out)
    LOG[name]["por_codigo"] = dict(Counter(r["codigo_entidad"] for r in out))


def gj(rel):
    return json.load(open(os.path.join(F, rel), encoding="utf-8"))["features"]


# ---------------- BOGOTA ----------------
BOG = "Datos Abiertos Bogotá"
U = "https://datosabiertos.bogota.gov.co/dataset/"

# Comisarias (SDIS)
rs = []
for i, f in enumerate(gj("bogota_comisarias/GEOJSON/ACCESO A LA JUSTICIA - COMISARIAS DE FAMILIA.geojson")):
    p = f["properties"]; x, y = pt_from_geom(f["geometry"])
    rs.append(row(f"bog_com_{p.get('OSSCSirbe') or i}", BOG + " - SDIS", "COM", "Comisaría de familia",
                  p.get("OSSUOpera"), "11001", p.get("OSSDirecc"), x, y, "2026-11-17",
                  U + "acceso-a-la-justicia-comisarias-de-familia-bogota-d-c", CCBYSA, "bogota_comisarias"))
write("bogota_comisarias", rs)

# Equipamientos SCJ (prefijo de 3 letras por capa)
def scj(rel, pref, cod, tipo, slug, fecha, idp):
    out = []
    for i, f in enumerate(gj(rel)):
        p = f["properties"]
        lat, lon = p.get(pref + "LATITUD"), p.get(pref + "LONGITU")
        if lat is None or lon is None:
            lon, lat = pt_from_geom(f["geometry"])
        out.append(row(f"bog_{idp}_{p.get(pref + 'IDENTIF') or i}", BOG + " - SDSCJ", cod, tipo,
                       p.get(pref + "NOMBRE") or p.get(pref + "DESCRIP"), "11001", p.get(pref + "DIR_SIT"),
                       float(lon), float(lat), fecha, U + slug, CCBYSA, idp))
    return out

write("bogota_casas_justicia", scj("bogota_casas_justicia/casajusticia.geojson", "CJU", "CJ", "Casa de justicia",
                                    "casa-justicia-bogota-d-c", "2026-07-31", "cj"))
pol = scj("bogota_estaciones_policia/estacionpolicia.geojson", "EPO", "POL", "Estación de Policía",
          "estacion-de-policia-para-bogota-d-c", "2026-07-31", "epo")
pol += scj("bogota_cai/comandoatencioninmediata.geojson", "CAI", "POL", "CAI - Comando de Atención Inmediata",
           "centro-de-atencion-accion-para-bogota-d-c", "2026-07-31", "cai")
write("bogota_policia", pol)
fis = scj("bogota_uri/unidadreaccioninmediata.geojson", "URI", "FIS", "Fiscalía - Unidad de Reacción Inmediata (URI)",
          "unidad-de-reaccion-inmediata-para-bogota-d-c", "2026-07-30", "uri")
fis += scj("bogota_sau/salaatencionusuario.geojson", "SAU", "FIS", "Fiscalía - Sala de Atención al Usuario (SAU)",
           "sala-de-atencion-al-usuario-bogota-d-c", "2026-07-30", "sau")
fis += scj("bogota_cavif/centroatencionvictimas.geojson", "CAV", "FIS",
           "Fiscalía - Centro de atención a víctimas (CAV/CAVIF/CAIVAS/CAPIV)",
           "centro-de-atencion-a-victimas-de-delito-sexual-y-violencia-intrafamiliar-bogota-d-c", "2026-07-30", "cav")
write("bogota_fiscalia", fis)

# Inspecciones (SDG, Esri JSON EPSG:4686). Se omite NOMBRE_INSPECTOR (dato personal).
rs = []
for f in json.load(open(os.path.join(F, "bogota_inspecciones/GeoJson/inspeccionpolicia.json"), encoding="utf-8"))["features"]:
    a, g = f["attributes"], f["geometry"]
    rs.append(row(f"bog_ins_{a.get('COD_INSPECCION')}", BOG + " - SDG", "INS", "Inspección de policía",
                  f"Inspección de Policía {a.get('COD_INSPECCION')}", "11001", a.get("DIRECCION"),
                  g["x"], g["y"], "2026-01-15", U + "inspeccion-de-policia-sdg-bogota-d-c", CCBYSA, "bogota_inspecciones"))
write("bogota_inspecciones", rs)

# Alcaldias locales (SDG). Se omite NOM_ALCALDE y CORREO_ALCALDE.
rs = []
for f in json.load(open(os.path.join(F, "bogota_alcaldias_locales/GeoJson/alcaldialocal.json"), encoding="utf-8"))["features"]:
    a, g = f["attributes"], f["geometry"]
    rs.append(row(f"bog_alc_{a.get('COD_LOC')}", BOG + " - SDG", "ALC", "Alcaldía local", a.get("NOM_ALCALDIA"),
                  "11001", a.get("DIRECCION"), g["x"], g["y"], "2026-01-15",
                  U + "alcaldia-local-bogota-d-c", CCBYSA, "bogota_alcaldias_locales"))
write("bogota_alcaldias_locales", rs)

# Red CADE (SG Alcaldia Mayor)
rs = []
for f in gj("bogota_redcade/redcade.geojson"):
    p = f["properties"]; x, y = pt_from_geom(f["geometry"])
    t = {1: "SuperCADE", 2: "CADE"}.get(p.get("RCADTIPO"), "Red CADE")
    rs.append(row(f"bog_cade_{p.get('ID')}", BOG + " - Secretaría General", "CADE", t + " (Red CADE)",
                  f"{t} {p.get('RCADNOMBRE')}", "11001", p.get("RCADDIRECC"), x, y, "2026-08-26",
                  U + "red-de-centros-de-atencion-distrital-especializada-red-cade", CCBYSA, "bogota_redcade"))
write("bogota_redcade", rs)

# Casas de Igualdad de Oportunidades para las Mujeres (EPSG:3857)
rs = []
for f in gj("bogota_ciom/ciom_072026.geojson"):
    p = f["properties"]; x, y = merc2wgs(*f["geometry"]["coordinates"][:2])
    rs.append(row(f"bog_ciom_{p.get('CIOIdentif')}", BOG + " - Secretaría de la Mujer", "CIOM",
                  "Casa de Igualdad de Oportunidades para las Mujeres", p.get("CIONombre"), "11001",
                  p.get("CIODirecci"), x, y, "2026-08-19 (corte jul-2026)",
                  U + "casa-de-igualdad-de-oportunidades-para-las-mujeres-para-bogota", CCBYSA, "bogota_ciom"))
write("bogota_ciom", rs)

# Personeria de Bogota (CSV jul-2019; coordenadas con separadores de miles corruptos -> se reconstruyen)
def fixcoord(s, lat):
    d = re.sub(r"\D", "", s or "")
    if len(d) < 4:
        return None
    return float(d[0] + "." + d[1:]) if lat else -float(d[:2] + "." + d[2:])

rs = []
raw = open(os.path.join(F, "bogota_personeria/sedes_personeria_bogota_julio_2019.csv"), encoding="latin-1").read()
for i, r in enumerate(csv.DictReader(raw.splitlines(), delimiter=";")):
    dep, sede = txt(r.get("Servicio_o_Dependencia")), txt(r.get("Nombre_de_la_Sede"))
    nd = norm(dep)
    if any(k in nd for k in ("denuncias", "unpit", "linea 143", "soporte tecnico", "gestion documental")):
        continue  # SAU/CAVIF son de Fiscalia (ya en SDSCJ); Linea 143/archivo no es punto de atencion
    if "victimas)" in nd:
        cod, tipo = "UV", "Centro de atención a víctimas (CLAV / Centro Dignificar) - punto con Personería"
    elif "conciliacion" in nd and "despacho del personero" not in nd:
        cod, tipo = "CC", "Centro de conciliación de la Personería de Bogotá"
    else:
        cod, tipo = "PER", "Personería (sede / personería local)"
    nombre = sede if norm(sede) == nd else f"{dep} - {sede}"
    rs.append(row(f"bog_per_{i+1}", "Personería de Bogotá (Datos Abiertos Bogotá)", cod, tipo, nombre, "11001",
                  r.get("direccion"), fixcoord(r.get("longitud"), False), fixcoord(r.get("latitud"), True),
                  "2019-07", U + "sedes-personeria-de-bogota", "No especificada en el portal", "bogota_personeria"))
# coordenadas repetidas con direcciones distintas = copia de celda en el CSV original: se conserva solo
# la direccion mas frecuente del grupo (empate: la primera) y se descartan las demas
grp = defaultdict(list)
for r in [r for r in rs if r]:
    grp[(r["lat"], r["lon"])].append(r)
keep = []
for g in grp.values():
    dk = lambda r: re.sub(r"[^a-z0-9]", "", norm(r["direccion"]))[:10]
    top = Counter(dk(r) for r in g).most_common(1)[0][0]
    for r in g:
        if dk(r) == top:
            keep.append(r)
        else:
            LOG["bogota_personeria"]["descartado_coord_copiada"] += 1
write("bogota_personeria", keep)

# ---------------- MEDELLIN ----------------
MED = "Geoportal Alcaldía de Medellín (servidormapas)"
UM = "https://www.medellin.gov.co/servidormapas/rest/services/"
LICM = "Datos abiertos Alcaldía de Medellín (licencia no declarada en el servicio)"
rs = []
for f in gj("medellin_comisarias/comisarias.geojson"):
    p = f["properties"]; x, y = pt_from_geom(f["geometry"])
    partes = [t.strip() for t in txt(p.get("nombre")).split("\n")] if p.get("nombre") else []
    lineas = [l.strip() for l in (p.get("nombre") or "").split("\n") if l.strip()]
    dire = next((l for l in lineas if re.match(r"(?i)^(cr|cl|kr|calle|carrera|diag|dg|tv|av|circ)", l)), "")
    sede = " / ".join(l for l in lineas if l != dire)
    rs.append(row(f"med_com_{p.get('codigo')}", MED + " - Secretaría de Inclusión Social", "COM", "Comisaría de familia",
                  f"Comisaría de Familia {p.get('comisaria_familia', '').replace('Comisaría ', '')} - {sede}".strip(" -"),
                  "05001", dire, x, y, "consultado 2026-12-12",
                  UM + "justicia_y_derecho/VC_comisariasfamilia/MapServer/0", LICM, "medellin_comisarias"))
write("medellin_comisarias", rs)

def clas_med(n):
    m = norm(n)
    if "lote" in m or "batall" in m or "militar" in m or "escuela de policia" in m or "inteligencia" in m:
        return None
    if "inspeccion de polic" in m:
        return "INS", "Inspección de policía" + (" (con comisaría de familia)" if "comisar" in m else "")
    if "comisar" in m:
        return "COM", "Comisaría de familia"
    if "casa de justicia" in m:
        return "CJ", "Casa de justicia"
    if m.startswith("cai") or " cai" in m:
        return "POL", "CAI - Comando de Atención Inmediata"
    if "polic" in m or "sijin" in m:
        return "POL", "Policía (estación / subestación / comando)"
    if "fiscal" in m:
        return "FIS", "Fiscalía General de la Nación"
    if "medicina legal" in m:
        return "MED", "Instituto Nacional de Medicina Legal"
    if "oficina del trabajo" in m:
        return "ITR", "Ministerio del Trabajo - oficina / inspección"
    if "cepj" in m:
        return "CJ", "Centro Especial de Protección y Apoyo a la Justicia"
    if "mascerca" in m or "casa de gobierno" in m:
        return "ALC", "Sede de atención de la Alcaldía (MasCerca / Casa de Gobierno)"
    return None

rs = []
for f in gj("medellin_equipamientos_pot/equipamientos_justicia.geojson"):
    p = f["properties"]; c = clas_med(p.get("nombre"))
    if not c:
        LOG["medellin_equipamientos"]["descartado_no_aplica"] += 1; continue
    x, y = pt_from_geom(f["geometry"])
    rs.append(row(f"med_eq_{p.get('objectid')}", MED + " - Equipamientos POT", c[0], c[1], p.get("nombre"), "05001",
                  "", x, y, "2014-12-17 (fecha_actualizacion de la capa)",
                  UM + "ServiciosCiudad/CartografiaBase/MapServer/18", LICM, "medellin_equipamientos"))
write("medellin_equipamientos", rs)

rs = []
for rel, lay in (("medellin_sedes_paz_ddhh/sedes_paz_ddhh.geojson", "justicia_y_derecho/VM_sedes_paz_ddhh/MapServer/0"),
                 ("medellin_sedes_ddhh_paz2/sedes_ddhh_paz.geojson", "inclusion_soc_reconc/Sedes_DDHH_Paz/MapServer/0")):
    for f in gj(rel):
        p = f["properties"]; x, y = pt_from_geom(f["geometry"]); n = p.get("nombre_sede")
        m = norm(n)
        if "cementerio" in m or "albergue" in m:
            continue
        if "casa de justicia" in m:
            c = ("CJ", "Casa de justicia (sede Secretaría de Paz y DDHH)")
        elif "upj" in m or "unidad permanente de justicia" in m:
            c = ("CJ", "Unidad Permanente de Justicia (UPJ) - atención a víctimas")
        else:
            c = ("ALC", "Sede Secretaría de la Paz y Derechos Humanos (Alcaldía)")
        rs.append(row(f"med_paz_{p.get('objectid')}_{lay.split('/')[1][:6]}", MED + " - Secretaría de la Paz y DDHH", c[0], c[1],
                      n, "05001", p.get("direccion"), x, y, "consultado 2026-12-12", UM + lay, LICM, "medellin_sedes_paz"))
write("medellin_sedes_paz_ddhh", rs)

rs = []
for f in gj("medellin_sedes_atencion_ciudadano/sedes_atencion.geojson"):
    p = f["properties"]; x, y = pt_from_geom(f["geometry"])
    rs.append(row(f"med_sac_{p.get('objectid')}", MED + " - Atención a la Ciudadanía", "ALC",
                  txt(p.get("categoria")).capitalize() + " (Alcaldía de Medellín)", f"{txt(p.get('categoria')).title()} {p.get('nomsede')}",
                  "05001", p.get("direccion"), x, y, "consultado 2026-12-12",
                  UM + "funcion_publica/VM_Sedes_Atencion_Ciudadano/MapServer/0", LICM, "medellin_sedes_atencion"))
write("medellin_sedes_atencion_ciudadano", rs)

# ---------------- CALI ----------------
IDESC = "IDESC Cali (geoserver ws-idesc.cali.gov.co)"
UC = "https://ws-idesc.cali.gov.co/geoserver/ows?service=WFS&request=GetFeature&typeName="
LICC = "CC BY-SA (ficha CKAN datos.cali.gov.co de las capas POT)"
TIPOS_CALI = {
    "FISCALIAS": ("FIS", "Fiscalía General de la Nación"), "CTI": ("FIS", "Fiscalía - CTI"),
    "CASAJUST": ("CJ", "Casa de justicia"), "DEFENSORIA": ("DEF", "Defensoría del Pueblo"),
    "CAI": ("POL", "CAI - Comando de Atención Inmediata"), "ESTPOL": ("POL", "Estación de Policía"),
    "SUB-ESTPOL": ("POL", "Subestación de Policía"), "DISTPOL": ("POL", "Distrito de Policía"),
    "INSPEC": ("INS", "Inspección de policía"), "PERSONERIA": ("PER", "Personería de Cali"),
    "PROC": ("PRO", "Procuraduría"), "REGIS": ("REG", "Registraduría"),
    "C.A.L.I.": ("ALC", "Centro de Administración Local Integrada (C.A.L.I.)"),
}
def admjust(n):
    m = norm(n)
    if "juzg" in m or "palacio de justicia" in m or "tribunal" in m:
        return ("JPC", "Sede judicial (Rama Judicial)")
    if "medicina legal" in m:
        return ("MED", "Instituto Nacional de Medicina Legal")
    return None

rs = []
for rel, lay in (("cali_idesc_eqp_uba_administracion_justicia_convivencia/justicia.geojson", "pot_2014:eqp_uba_administracion_justicia_convivencia"),
                 ("cali_idesc_eqp_uba_seguridad_ciudadana/eqp_uba_seguridad_ciudadana.geojson", "pot_2014:eqp_uba_seguridad_ciudadana"),
                 ("cali_idesc_eqp_uba_sedes_administracion_publica/eqp_uba_sedes_administracion_publica.geojson", "pot_2014:eqp_uba_sedes_administracion_publica")):
    for i, f in enumerate(gj(rel)):
        p = f["properties"]; t = p.get("tipo")
        c = TIPOS_CALI.get(t) or (admjust(p.get("nombre")) if t == "ADMJUST" else None)
        if not c:
            LOG["cali_idesc_pot"]["descartado_no_aplica"] += 1; continue
        x, y = pt_from_geom(f["geometry"])
        fid = f.get("id") or f"{lay}.{i}"
        rs.append(row(f"cali_{fid}", IDESC + " - POT 2014 equipamientos", c[0], c[1], p.get("nombre") or c[1], "76001",
                      p.get("localizaci"), x, y, "POT 2014 (capa consultada 2026-12-12)", UC + lay, LICC, "cali_idesc_pot"))
write("cali_equipamientos_pot", rs)

rs = []
for f in gj("cali_idesc_cali_serv_oficinas/cali_serv_oficinas.geojson"):
    p = f["properties"]; x, y = pt_from_geom(f["geometry"])
    rs.append(row(f"cali_cali_{p.get('caliid')}", IDESC + " - Desarrollo Territorial", "ALC",
                  "Centro de Administración Local Integrada (C.A.L.I.)", p.get("calinombre"), "76001",
                  p.get("calidirecc"), x, y, "consultado 2026-12-12",
                  UC + "desarrollo_territorial_pc:cali_serv_oficinas", "No declarada en el servicio (IDESC, datos abiertos)", "cali_oficinas"))
write("cali_centros_administracion_local", rs)

# Cali: listados CSV oficiales SIN coordenadas -> pendientes de geocodificar (no se inventan puntos)
UCC = "https://datos.cali.gov.co/dataset/"
def cali_csv(rel, cod, tipo, nomf, dirf, slug, lic, enc="utf-8"):
    raw = open(os.path.join(F, rel), "rb").read()
    try:
        t = raw.decode("utf-8")
    except UnicodeDecodeError:
        t = raw.decode("latin-1")
    for i, r in enumerate(csv.DictReader(t.splitlines())):
        r = {txt(k): v for k, v in r.items()}
        row(f"cali_csv_{slug[:20]}_{i+1}", "Datos Abiertos Cali", cod, tipo, nomf(r), "76001", r.get(dirf, ""),
            None, None, "2022-09-30 (metadato CKAN)", UCC + slug, lic, rel.split("/")[0])
cali_csv("cali_comisarias/comisarias.csv", "COM", "Comisaría de familia", lambda r: f"{r.get('COMISARIAS')} ({r.get('UBICADA')})",
         "DIRECCIÓN", "comisarias-ciudad", "CC BY 4.0")
cali_csv("cali_casas_justicia/casajusticiacali.csv", "CJ", "Casa de justicia", lambda r: r.get("Despacho"),
         "Direccion", "casas-de-justicia-ciudad_cali", "CC BY 4.0")
cali_csv("cali_insp_especiales/insp_especiales.csv", "INS", "Inspección de policía urbana",
         lambda r: f"Inspección de Policía Comuna {r.get('COMUNA')} - {r.get('BARRIO')}", "DIRECCIÓN",
         "inspecciones-de-policia-especiales-del-municipio-de-santiago-de-cali-2020", "CC BY 4.0")
cali_csv("cali_insp_rurales_corr/insp_rurales_corr.csv", "INS", "Inspección rural de policía (corregimiento)",
         lambda r: f"Inspección de Policía corregimiento {txt(r.get('CORREGIMIENTO')).title()}", "DIRECCION",
         "inspecciones-rurales", "CC BY 4.0")
cali_csv("cali_estaciones_policia/estaciones.csv", "POL", "Policía (estación / distrito / grupo)",
         lambda r: f"{r.get('Tipo')} {r.get('Nombre')}", "Ubicación",
         "equipamientos-de-distritos-estaciones-y-grupos-especiales-de-policia-en-santiago-de-cali-2018", "CC BY 4.0")
cali_csv("cali_subestaciones_policia/subest.csv", "POL", "Subestación de Policía rural",
         lambda r: f"Subestación de Policía {r.get('Nombre')}", "Ubicación",
         "datos-abiertos-de-equipamientos-de-subestaciones-de-policia-rural-en-santiago-de-cali-2018", "CC BY 4.0")
with open(os.path.join(F, "territorial_pendientes_geocodificar.csv"), "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=COLS); w.writeheader(); w.writerows(PEND)

for k, v in LOG.items():
    print(k, dict(v))
print("pendientes_geocodificar", len(PEND), dict(Counter(r["codigo_entidad"] for r in PEND)))
