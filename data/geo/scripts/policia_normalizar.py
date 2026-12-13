"""Junta las dos fuentes de Policía de fuentes/policia_estaciones.csv sin repetir:
- todas las unidades de policia.gov.co (traen dirección) que tienen municipio;
- del directorio de cuadrantes (datos.gov.co jwvi-unqh, sin dirección) solo las de municipios que policia.gov.co no cubre.
Las filas sin municipio (subestaciones de corregimiento sin estación madre) quedan fuera: no hay cómo ubicarlas.
Escribe fuentes/policia_unidades.csv, que luego ubica scripts/directorio_geocodificar.py (salida: fuentes/nacional_policia_directorio.csv). Uso: python3 -I scripts/policia_normalizar.py"""
import csv, os
F = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fuentes")
r = list(csv.DictReader(open(os.path.join(F, "policia_estaciones.csv"), encoding="utf-8")))
web = [x for x in r if x["fuente"].startswith("Policía Nacional") and x["codigo_dane"].strip()]
cub = {x["codigo_dane"] for x in web}
jw = [x for x in r if x["fuente"].startswith("datos.gov.co") and x["codigo_dane"].strip() and x["codigo_dane"] not in cub]
out = web + jw
with open(os.path.join(F, "policia_unidades.csv"), "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(r[0])); w.writeheader(); w.writerows(out)
print(f"{len(web)} de policia.gov.co + {len(jw)} de cuadrantes en {len({x['codigo_dane'] for x in jw})} municipios más; fuera {len(r)-len(out)-sum(1 for x in r if x['fuente'].startswith('datos.gov.co') and x['codigo_dane'] in cub)} sin municipio")
