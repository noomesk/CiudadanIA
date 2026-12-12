"""Piloto: compara OSM local (cruce de vías + nombre, extracto Geofabrik), Nominatim y Photon sobre 60 sedes variadas.
Verdad: filas con legalapp_es_centroide = "no" cuya coordenada cae a < 15 km del centro del municipio.
Salida: fuentes/piloto_geocodificacion.csv. Ejecutar: python3 -I scripts/piloto_geocodificacion.py"""
import csv, json, os, random, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geocodificar as g

UA = "CiudadanIA-hackaton-govtech"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "es"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode("utf-8"))


def nominatim(f):
    d = g.analizar(f["direccion"])
    calle = f["direccion"].split(",")[0]
    calle = calle.replace("#", " ").replace(" No. ", " ")
    q = {"street": calle, "city": f["municipio"].title(), "state": f["departamento"].title(), "country": "Colombia",
         "format": "jsonv2", "limit": 1, "addressdetails": 1}
    time.sleep(1.1)
    r = get("https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(q))
    if not r: return None
    x = r[0]
    return (float(x["lat"]), float(x["lon"])), f'{x.get("category")}/{x.get("type")}/{x.get("addresstype")}'


def photon(f, centro):
    q = {"q": f'{f["direccion"]}, {f["municipio"].title()}, {f["departamento"].title()}, Colombia', "limit": 1,
         "lat": centro[0], "lon": centro[1]}
    time.sleep(1.1)
    r = get("https://photon.komoot.io/api/?" + urllib.parse.urlencode(q))
    if not r.get("features"): return None
    x = r["features"][0]; p = x["properties"]
    return (x["geometry"]["coordinates"][1], x["geometry"]["coordinates"][0]), f'{p.get("osm_key")}/{p.get("osm_value")}/{p.get("type")}/{p.get("city", "")}'


def main():
    geo, filas, centros = g.preparar()
    random.seed(7)
    verdad = []
    for f in filas:
        if f["legalapp_es_centroide"] == "no" and f["codigo_dane"] in centros and f["lat_legalapp"]:
            p = (float(f["lat_legalapp"]), float(f["lon_legalapp"]))
            if g.dist_m(p, centros[f["codigo_dane"]]) < 15000: verdad.append(f)
    grupos = {"bogota": [f for f in verdad if f["codigo_dane"] == "11001"],
              "medellin": [f for f in verdad if f["codigo_dane"] == "05001"],
              "cali": [f for f in verdad if f["codigo_dane"] == "76001"],
              "barranquilla": [f for f in verdad if f["codigo_dane"] == "08001"],
              "capital": [f for f in verdad if f["codigo_dane"] in g.CAPITALES and f["codigo_dane"] not in g.CIUDADES_TOP],
              "municipio": [f for f in verdad if f["codigo_dane"] not in g.CAPITALES]}
    cuota = {"bogota": 12, "medellin": 12, "cali": 0, "barranquilla": 8, "capital": 12, "municipio": 16}
    muestra = []
    for k, n in cuota.items():
        gr = grupos[k]; random.shuffle(gr); muestra += [(k, f) for f in gr[:n]]
    print({k: len(v) for k, v in grupos.items()}, "muestra", len(muestra), flush=True)
    out = []
    for k, f in muestra:
        c = centros[f["codigo_dane"]]; v = (float(f["lat_legalapp"]), float(f["lon_legalapp"]))
        fila = {"grupo": k, "id": f["id"], "codigo": f["codigo_entidad"], "municipio": f["municipio"], "direccion": f["direccion"],
                "verdad_lat": v[0], "verdad_lon": v[1], "dist_verdad_centro_m": round(g.dist_m(v, c))}
        try:
            p, prec, det = geo.geocodificar(f, c, g.radio_de(f["codigo_dane"]))
        except Exception as e:
            p, prec, det = None, None, f"error {e}"
        fila.update(ovp_prec=prec or "", ovp_det=det, ovp_err_m=round(g.dist_m(p, v)) if p else "",
                    ovp_dist_centro_m=round(g.dist_m(p, c)) if p else "")
        for nom, fn in (("nom", lambda: nominatim(f)), ("pho", lambda: photon(f, c))):
            try:
                r = fn()
            except Exception as e:
                r = None; fila[f"{nom}_tipo"] = f"error {e}"
            if r:
                fila[f"{nom}_tipo"] = r[1]; fila[f"{nom}_err_m"] = round(g.dist_m(r[0], v)); fila[f"{nom}_dist_centro_m"] = round(g.dist_m(r[0], c))
        out.append(fila)
        print(k, f["id"], f["direccion"][:40], "| ovp", prec, fila.get("ovp_err_m"), "| nom", fila.get("nom_tipo"), fila.get("nom_err_m"),
              "| pho", fila.get("pho_tipo"), fila.get("pho_err_m"), flush=True)
    campos = sorted({k for r in out for k in r}, key=lambda x: list(out[0].keys()).index(x) if x in out[0] else 99)
    with open(os.path.join(g.GEO, "fuentes", "piloto_geocodificacion.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=campos); w.writeheader(); w.writerows(out)


if __name__ == "__main__":
    main()
