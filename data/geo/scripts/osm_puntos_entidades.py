"""Saca del extracto local de OpenStreetMap (Geofabrik, ODbL) los edificios que sirven para ubicar sedes:
alcaldías, estaciones de policía, palacios de justicia y lugares cuyo nombre dice la entidad.
Lee scripts/_indice_osm.pkl (lo genera geocodificar.py) y escribe fuentes/osm_puntos_entidades.csv.
Uso: python3 -I scripts/osm_puntos_entidades.py"""
import csv, os, pickle, re, unicodedata
AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def norm(s):
    s = unicodedata.normalize("NFD", (s or "").upper()); return "".join(c for c in s if unicodedata.category(c) != "Mn")
REGLAS = [(r"REGISTRADUR", "REG"), (r"NOTAR", "NOT"), (r"PERSONER", "PER"), (r"COMISAR", "COM"), (r"INSPECCION", "INS"),
          (r"ICBF|BIENESTAR FAMILIAR", "ICBF"), (r"MEDICINA LEGAL", "MED"), (r"FISCAL", "FIS"), (r"CASA DE (LA )?JUSTICIA", "CJ"),
          (r"DEFENSOR", "DEF"), (r"PROCURADUR", "PRO"), (r"INSTRUMENTOS P", "ORIP"), (r"TRANSITO", "TTO"), (r"INPEC|PENITENCIAR|CARCEL", "INPEC"),
          (r"JUZGADO|PALACIO DE JUSTICIA|TRIBUNAL", "JUD"), (r"ALCALDIA|PALACIO MUNICIPAL|EDIFICIO MUNICIPAL", "ALC"), (r"POLICIA|\bCAI\b|ESTACION DE POL", "POL")]
POR_CLASE = {"town_hall": "ALC", "police": "POL", "courthouse": "JUD", "prison": "INPEC"}
_, pois = pickle.load(open(os.path.join(AQUI, "scripts", "_indice_osm.pkl"), "rb"))
filas, vistos = [], set()
for lista in pois.values():
    for (la, lo), fc, nm in lista:
        n = norm(nm); cod = next((c for rx, c in REGLAS if re.search(rx, n)), None) or POR_CLASE.get(fc)
        if not cod: continue
        if fc == "town_hall" and nm and cod == "ALC" and not re.search(r"ALCALD|MUNICIPAL|PALACIO|GOBERNACI|CONCEJO|ADMINISTRATIV", n) and len(n) > 3:
            continue  # town_hall con nombre que no es de gobierno (errores de etiquetado)
        k = (round(la, 5), round(lo, 5), cod)
        if k in vistos: continue
        vistos.add(k); filas.append(dict(codigo_entidad=cod, nombre=nm or "", clase_osm=fc, lat=f"{la:.6f}", lon=f"{lo:.6f}"))
with open(os.path.join(AQUI, "fuentes", "osm_puntos_entidades.csv"), "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(filas[0])); w.writeheader(); w.writerows(filas)
import collections; print(len(filas), collections.Counter(f["codigo_entidad"] for f in filas).most_common())
