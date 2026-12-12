"""Ubica en el mapa las sedes del directorio oficial de la Registraduría (fuentes/registraduria_sedes.csv), que no trae coordenadas.
Usa el mismo geocodificador local (cruce de vías de OpenStreetMap) y escribe fuentes/nacional_registraduria.csv.
Las sedes que no se logran ubicar quedan en el casco urbano de su municipio (precisión cabecera_municipal), para que ningún municipio quede sin su Registraduría.
Uso: python3 -I scripts/registraduria_geocodificar.py"""
import csv, os, sys
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import geocodificar as gc
F = os.path.join(os.path.dirname(AQUI), "fuentes")
g, _, centros = gc.preparar()
cab = {}
for x in csv.DictReader(open(os.path.join(F, "divipola_centros_poblados.csv"), encoding="utf-8")):
    if x["tipo"] == "CM": cab[x["codigo_dane"].zfill(5)] = (float(x["lat"]), float(x["lon"]))
cab.setdefault("05001", (6.251840, -75.563590))
filas = list(csv.DictReader(open(os.path.join(F, "registraduria_sedes.csv"), encoding="utf-8")))
out, cuenta = [], {}
for x in filas:
    d = x["codigo_dane"].zfill(5); p = prec = det = None
    if x["direccion"] and d in centros:
        f = dict(id=x["fuente_id"], codigo_entidad="REG", tipo_institucion=x["tipo"], nombre=x["nombre"], departamento=x["departamento"],
                 municipio=x["municipio"], codigo_dane=d, direccion=x["direccion"], localidad="")
        try: p, prec, det = g.geocodificar(f, centros[d], gc.radio_de(d))
        except Exception as e: det = f"error: {e}"
    y = dict(x)
    if p:
        y.update(lat=f"{p[0]:.6f}", lon=f"{p[1]:.6f}", precision=prec,
                 fuente=x["fuente"] + f"; punto: OpenStreetMap/Geofabrik ({det})", licencia=x["licencia"] + "; punto: ODbL 1.0 (© colaboradores de OpenStreetMap)")
    elif d in cab:
        y.update(lat=f"{cab[d][0]:.6f}", lon=f"{cab[d][1]:.6f}", precision="cabecera_municipal", fuente=x["fuente"] + "; punto: casco urbano (DANE)")
    else:
        y.update(precision="sin_coordenada")
    cuenta[y["precision"]] = cuenta.get(y["precision"], 0) + 1
    out.append(y)
with open(os.path.join(F, "nacional_registraduria.csv"), "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
print(len(out), cuenta)
