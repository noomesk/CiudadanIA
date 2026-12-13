"""Deja del directorio de Medicina Legal (fuentes/medicina_sedes.csv) solo las sedes que atienden al público:
direcciones regionales, seccionales, unidades básicas y puntos de atención (no los grupos y laboratorios internos,
que repiten la dirección de su sede). Escribe fuentes/nacional_medicina.csv. Uso: python3 -I scripts/medicina_normalizar.py"""
import csv, os
F = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fuentes")
r = list(csv.DictReader(open(os.path.join(F, "medicina_sedes.csv"), encoding="utf-8")))
out = []
for x in r:
    if x["tipo"] in ("Grupo o dependencia interna", "Otra dependencia"): continue
    y = dict(x); y["fuente_id"] = "INMLCF-" + x["fuente_id"]
    if "MEDICINA LEGAL" not in x["nombre"].upper(): y["nombre"] = "Medicina Legal - " + x["nombre"].strip().title()
    out.append(y)
with open(os.path.join(F, "nacional_medicina.csv"), "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
print(len(out), "sedes de atención de", len(r))
