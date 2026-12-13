"""Ubica en el mapa un directorio oficial de sedes (formato normalizado de fuentes/) y escribe un archivo fuentes/nacional_<nombre>.csv
que consolidar.py lee como fuente oficial.
- Si la fila trae coordenadas, se conservan (precisión sede_oficial).
- Si no, se geocodifica la dirección con el mismo geocodificador local (cruce de vías de OpenStreetMap).
- Si no se logra, queda en el casco urbano de su municipio (cabecera_municipal), para que ningún municipio quede sin esa sede.
Uso: python3 -I scripts/directorio_geocodificar.py fuentes/rama_despachos.csv fuentes/nacional_rama.csv"""
import csv, os, sys
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import geocodificar as gc
F = os.path.join(os.path.dirname(AQUI), "fuentes")

def principal(entrada, salida):
    g, _, centros = gc.preparar()
    cab = {}
    for x in csv.DictReader(open(os.path.join(F, "divipola_centros_poblados.csv"), encoding="utf-8")):
        if x["tipo"] == "CM": cab[x["codigo_dane"].zfill(5)] = (float(x["lat"]), float(x["lon"]))
    cab.setdefault("05001", (6.251840, -75.563590))  # Medellín: falta en el archivo DIVIPOLA descargado
    filas = list(csv.DictReader(open(entrada, encoding="utf-8")))
    out, cuenta = [], {}
    for x in filas:
        y, d = dict(x), (x.get("codigo_dane") or "").zfill(5)
        y["codigo_dane"] = d if d.strip("0") else ""
        try: la, lo = float(x.get("lat") or ""), float(x.get("lon") or "")
        except ValueError: la = lo = None
        if la is not None and -4.3 <= la <= 13.5 and -82 <= lo <= -66.8:
            y["precision"] = "sede_oficial"
        else:
            p = prec = det = None
            if x.get("direccion") and d in centros:
                f = dict(id=x["fuente_id"], codigo_entidad=x["codigo_entidad"], tipo_institucion=x.get("tipo", ""), nombre=x["nombre"],
                         departamento=x.get("departamento", ""), municipio=x.get("municipio", ""), codigo_dane=d, direccion=x["direccion"], localidad="")
                try: p, prec, det = g.geocodificar(f, centros[d], gc.radio_de(d))
                except Exception as e: det = f"error: {e}"
            if p:
                y.update(lat=f"{p[0]:.6f}", lon=f"{p[1]:.6f}", precision=prec, fuente=x["fuente"] + f"; punto: OpenStreetMap/Geofabrik ({det})",
                         licencia=x.get("licencia", "") + "; punto: ODbL 1.0 (© colaboradores de OpenStreetMap)")
            elif d in cab:
                y.update(lat=f"{cab[d][0]:.6f}", lon=f"{cab[d][1]:.6f}", precision="cabecera_municipal", fuente=x["fuente"] + "; punto: casco urbano (DANE)")
            else:
                y.update(lat="", lon="", precision="sin_coordenada")
        cuenta[y["precision"]] = cuenta.get(y["precision"], 0) + 1
        out.append(y)
    with open(salida, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    print(os.path.basename(salida), len(out), cuenta)

if __name__ == "__main__":
    principal(sys.argv[1], sys.argv[2])
