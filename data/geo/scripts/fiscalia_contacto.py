"""Agrega teléfono y horario a fuentes/nacional_fiscalia.csv y a las filas FGN-DEN de fuentes/nacional_policia.csv,
leyéndolos de las capas ArcGIS de la Fiscalía (fuentes/fgn_arcgis/). Repite la agregación por sede de nacional_normalizar.py.
Uso: python3 -I scripts/fiscalia_contacto.py"""
import csv, json, os, collections, unicodedata
AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); F = os.path.join(AQUI, "fuentes")
def norm(s):
    s = unicodedata.normalize("NFD", str(s or "").upper()); return " ".join("".join(c for c in s if unicodedata.category(c) != "Mn").split())
def load(n): return json.load(open(os.path.join(F, "fgn_arcgis", n + ".json"), encoding="utf-8"))["features"]
def tel(a):
    t = str(a.get("TELEFONO") or "").strip(); e = str(a.get("EXTENSION") or "").strip()
    return (t + (f" ext. {e}" if e and e not in ("0", "None") else "")) if t else ""
info = {}
sedes = collections.OrderedDict()
for f in load("directorio_completo"):
    a = f["attributes"]; g = f.get("geometry") or {}
    la, lo = g.get("y", a.get("LATITUD")), g.get("x", a.get("LONGITUD"))
    s = sedes.setdefault((round(la or 0, 5), round(lo or 0, 5), norm(a.get("DIRECCION"))), {"tel": collections.Counter(), "hor": collections.Counter()})
    if tel(a): s["tel"][tel(a).split(" ext.")[0]] += 1
    if str(a.get("HORARIO") or "").strip(): s["hor"][str(a["HORARIO"]).strip()] += 1
for i, s in enumerate(sedes.values()):
    info[f"FGN-DIR-{i+1}"] = (s["tel"].most_common(1)[0][0] if s["tel"] else "", s["hor"].most_common(1)[0][0] if s["hor"] else "")
for n, pre in (("denuncia_fiscalia_policia", "FGN-DEN"), ("recepcion_denuncias_2017", "FGN-REC"), ("caf", "FGN-CAF")):
    for f in load(n):
        a = f["attributes"]; info[f"{pre}-{a['OBJECTID']}"] = (tel(a), str(a.get("HORARIO") or "").strip())
for nombre in ("nacional_fiscalia.csv", "nacional_policia.csv"):
    p = os.path.join(F, nombre); filas = list(csv.DictReader(open(p, encoding="utf-8")))
    cols = list(filas[0].keys())
    for c in ("telefono", "horario"):
        if c not in cols: cols.insert(cols.index("lat"), c)
    n = 0
    for x in filas:
        t, h = info.get(x["fuente_id"], ("", ""))
        x["telefono"] = x.get("telefono") or t; x["horario"] = x.get("horario") or h; n += bool(t or h)
    with open(p, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(filas)
    print(nombre, len(filas), "filas;", n, "con teléfono u horario")
