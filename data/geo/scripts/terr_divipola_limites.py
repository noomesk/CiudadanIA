"""Capa de respaldo: centroides DIVIPOLA (municipios y centros poblados) y límites municipales MGN DANE 2023 simplificados.
Uso: <python con pyshp+shapely> -I scripts/terr_divipola_limites.py
Lee solo datos de fuentes/divipola_raw y fuentes/mgn_dane_2023_raw (no ejecuta nada descargado)."""
import csv, json, os, sys
GEO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = os.path.join(GEO, "fuentes")

def num(s):
    return float(str(s).replace(",", "."))

def ok(lat, lon):
    return -4.3 <= lat <= 13.5 and -82 <= lon <= -66.8

# 1. municipios
rows = list(csv.DictReader(open(os.path.join(F, "divipola_raw/municipios.csv"), encoding="utf-8")))
out = []
for r in rows:
    lat, lon = num(r["latitud"]), num(r["longitud"])
    out.append({"codigo_dane": r["cod_mpio"].zfill(5), "codigo_departamento": r["cod_dpto"].zfill(2),
                "departamento": r["dpto"], "municipio": r["nom_mpio"], "tipo_municipio": r["tipo_municipio"],
                "lat": f"{lat:.6f}", "lon": f"{lon:.6f}", "en_colombia": ok(lat, lon)})
with open(os.path.join(F, "divipola_centroides.csv"), "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
print("municipios", len(out), "fuera", sum(not o["en_colombia"] for o in out))

rows = list(csv.DictReader(open(os.path.join(F, "divipola_raw/centros_poblados.csv"), encoding="utf-8")))
cp = []
for r in rows:
    try:
        lat, lon = num(r["latitud"]), num(r["longitud"])
    except Exception:
        continue
    cp.append({"codigo_centro_poblado": r["codigo_centro_poblado"].zfill(8), "codigo_dane": r["codigo_municipio"].zfill(5),
               "departamento": r["nombre_departamento"], "municipio": r["nombre_municipio"],
               "centro_poblado": r["nombre_centro_poblado"], "tipo": r["tipo_centro_poblado"],
               "lat": f"{lat:.6f}", "lon": f"{lon:.6f}", "en_colombia": ok(lat, lon)})
with open(os.path.join(F, "divipola_centros_poblados.csv"), "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(cp[0].keys())); w.writeheader(); w.writerows(cp)
from collections import Counter
print("centros poblados", len(rows), "con coord", len(cp), Counter(c["tipo"] for c in cp), "fuera", sum(not c["en_colombia"] for c in cp))

# 2. limites
import shapefile
from shapely.geometry import shape, mapping, Point
from shapely import set_precision
shp = os.path.join(F, "mgn_dane_2023_raw/MGN_ADM_MPIO_GRAFICO.shp")
sf = shapefile.Reader(shp, encoding="utf-8")
print("campos", [f[0] for f in sf.fields[1:]])
print(open(shp[:-4] + ".prj").read()[:120])
D = os.path.join(F, "limites_municipios"); os.makedirs(D, exist_ok=True)
feats = []
cent = {o["codigo_dane"]: o for o in out}
inside = 0; checked = 0; bad = []
for sr in sf.iterShapeRecords():
    rec = sr.record.as_dict()
    g = shape(sr.shape.__geo_interface__)
    if not g.is_valid:
        g = g.buffer(0)
    gs = g.simplify(0.001, preserve_topology=True)  # ~110 m
    gs = set_precision(gs, 1e-5)
    code = str(rec.get("mpio_cdpmp") or rec.get("MPIO_CDPMP")).zfill(5)
    props = {"codigo_dane": code}
    for k in ("dpto_ccdgo", "dpto_cnmbr", "mpio_cnmbr", "mpio_tipo", "mpio_narea", "DPTO_CCDGO", "DPTO_CNMBR", "MPIO_CNMBR", "MPIO_TIPO", "MPIO_NAREA"):
        if k in rec: props[k.lower()] = rec[k]
    feats.append({"type": "Feature", "properties": props, "geometry": mapping(gs)})
    if code in cent:
        checked += 1
        if g.buffer(0.01).contains(Point(float(cent[code]["lon"]), float(cent[code]["lat"]))):
            inside += 1
        else:
            bad.append(code)
fc = {"type": "FeatureCollection", "name": "MGN2023_municipios_simplificado_0.001deg",
      "crs_nota": "WGS84 / MAGNA-SIRGAS geograficas (EPSG:4686 ~ EPSG:4326)", "features": feats}
p = os.path.join(D, "municipios_mgn2023_simplificado.geojson")
json.dump(fc, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("poligonos", len(feats), "MB", round(os.path.getsize(p) / 1e6, 1))
print("centroides DIVIPOLA dentro de su poligono (+~1 km):", inside, "/", checked, "fuera:", bad[:30])
