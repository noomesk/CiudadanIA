"""Junta las búsquedas puntuales en sitios oficiales (fuentes/busqueda_*.csv) en fuentes/busqueda_unida.csv, que luego ubica
scripts/directorio_geocodificar.py (salida: fuentes/nacional_busqueda.csv).
- Solo entran las filas con dirección: una fila sin dirección no prueba que la sede exista en ese municipio.
- San Andrés no tiene personería: la fila de la Defensoría del Pueblo regional se deja como Defensoría (DEF), no como personería.
Uso: python3 -I scripts/busqueda_normalizar.py"""
import csv, glob, os
F = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fuentes")
out = []
for f in sorted(glob.glob(os.path.join(F, "busqueda_*.csv"))):
    if f.endswith("busqueda_unida.csv"): continue
    for x in csv.DictReader(open(f, encoding="utf-8")):
        if not x.get("direccion", "").strip(): continue
        if x["codigo_entidad"] == "PER" and x["codigo_dane"] == "88001" and "DEFENSOR" in x["nombre"].upper(): x["codigo_entidad"] = "DEF"
        out.append(x)
cols = list(out[0])
with open(os.path.join(F, "busqueda_unida.csv"), "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(out)
print(len(out), "sedes con dirección")
