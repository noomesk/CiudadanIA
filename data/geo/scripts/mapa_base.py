"""Mapa base liviano para el visor: departamentos (disueltos desde el MGN 2023 del DANE) y municipios simplificados.
Requiere shapely. Uso: python mapa_base.py <geo/>"""
import json, os, sys
from shapely.geometry import shape, mapping
from shapely.ops import unary_union
G = sys.argv[1]
gj = json.load(open(os.path.join(G, "fuentes/limites_municipios/municipios_mgn2023_simplificado.geojson"), encoding="utf-8"))
def cod(p):
    for k in ("MPIO_CDPMP", "mpio_cdpmp", "codigo_dane", "COD_DANE"):
        if k in p: return str(p[k]).zfill(5)
    return ""
mun, dep = [], {}
for f in gj["features"]:
    g = shape(f["geometry"]).buffer(0); c = cod(f["properties"])
    dep.setdefault(c[:2], []).append(g)
    mun.append((c, g.simplify(0.012, preserve_topology=True)))
def rings(g, nd=3):
    out = []
    for p in (g.geoms if g.geom_type == "MultiPolygon" else [g]):
        if p.is_empty: continue
        r = [[round(x, nd), round(y, nd)] for x, y in p.exterior.coords]
        if len(r) > 3: out.append(r)
    return out
D = [{"c": k, "r": rings(unary_union(v).simplify(0.02, preserve_topology=True))} for k, v in dep.items()]
M = [{"c": c, "r": rings(g)} for c, g in mun]
json.dump({"dep": D, "mun": M}, open(os.path.join(G, "visor/base.json"), "w"), separators=(",", ":"))
print(len(D), "departamentos,", len(M), "municipios,", os.path.getsize(os.path.join(G, "visor/base.json")) // 1024, "KB")
