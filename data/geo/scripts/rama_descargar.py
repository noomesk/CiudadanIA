#!/usr/bin/env python3
"""Descarga el Directorio Nacional de Despachos Judiciales (SIERJU, Rama Judicial).

Fuente: consulta externa pública https://directoriojudicial.ramajudicial.gov.co/consulta-despachos
(enlazada como "Directorio Nacional" desde ramajudicial.gov.co). La página llama sin login a
<apiUrl>dispatch-resolution/sierju/api/public/judicial-directory/{dispatches,municipalities,...}.

Guarda crudos en fuentes/rama_crudo/ SIN nombres de funcionarios ni correos (datos de personas).
Uso:  python3 -I scripts/rama_descargar.py            (descarga + construye CSV)
      python3 -I scripts/rama_descargar.py --solo-csv (reconstruye CSV desde los crudos)
"""
import csv, json, re, sys, time, unicodedata, urllib.request
from datetime import date
from pathlib import Path

GEO = Path(__file__).resolve().parent.parent
CRUDO = GEO / "fuentes" / "rama_crudo"
SALIDA = GEO / "fuentes" / "rama_despachos.csv"
DIVIPOLA = GEO / "fuentes" / "divipola_centroides.csv"
LIMITES = GEO / "fuentes" / "limites_municipios" / "municipios_mgn2023_simplificado.geojson"
DESCARTES = CRUDO / "coordenadas_descartadas.csv"
API = ("https://pzyajsnfrnos52m4x26dwhwnvq.apigateway.us-ashburn-1.oci.customer-oci.com/"
       "dispatch-resolution/sierju/api/public/judicial-directory/")
URL_FUENTE = "https://directoriojudicial.ramajudicial.gov.co/consulta-despachos"
FUENTE = "Rama Judicial - Directorio Nacional de Despachos (SIERJU, consulta externa)"
LICENCIA = ("Información pública institucional (Ley 1712 de 2014); sin licencia abierta explícita: "
            "uso informativo con atribución a la Rama Judicial / CSJ")
HDR = {"User-Agent": "Mozilla/5.0 (datos abiertos hackaton)", "Content-Type": "application/json",
       "Origin": "https://directoriojudicial.ramajudicial.gov.co",
       "Referer": "https://directoriojudicial.ramajudicial.gov.co/"}
PERSONALES = {"nombreFuncionario", "correoDespacho"}


def pedir(ruta, cuerpo=None, params=""):
    url = API + ruta + (("?" + params) if params else "")
    data = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(url, data=data, headers=HDR, method="POST" if data else "GET")
    for i in range(4):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                d = json.load(r)
            while isinstance(d, list):
                d = d[0]
            return d.get("response")
        except Exception as e:  # reintento simple
            print("  reintento", ruta, e); time.sleep(3 * (i + 1))
    raise SystemExit("falló " + ruta)


def descargar():
    CRUDO.mkdir(parents=True, exist_ok=True)
    filtro = dict.fromkeys(["codigoDespacho", "entidad", "especialidad", "codigoDepartamento",
                            "codigoMunicipio", "jurisdiccion", "consejo", "distrito", "circuito", "area"])
    todos, pag, total = [], 1, None
    while True:
        r = pedir("dispatches", filtro, f"pageNumber={pag}&pageSize=1000")
        lote = r.get("listaDespachos") or []
        total = r.get("totalDespachos", total)
        todos += [{k: v for k, v in d.items() if k not in PERSONALES} for d in lote]
        print(f"pág {pag}: {len(lote)} (acum {len(todos)}/{total})")
        if not lote or len(todos) >= (total or 0):
            break
        pag += 1
    meta = {"fecha_descarga": date.today().isoformat(), "url_fuente": URL_FUENTE, "api": API + "dispatches",
            "totalDespachos": total, "campos_omitidos_por_privacidad": sorted(PERSONALES)}
    (CRUDO / "despachos.json").write_text(json.dumps({"meta": meta, "listaDespachos": todos},
                                                       ensure_ascii=False, indent=1), encoding="utf-8")
    loc = dict.fromkeys(["codDane", "codDaneDepartamento", "nombre", "localidad", "estado",
                         "indicativoTelefonico", "idDistrito", "idCircuito"])
    mun = pedir("municipalities", loc, "pageNumber=1&pageSize=5000")
    (CRUDO / "municipios.json").write_text(json.dumps(mun, ensure_ascii=False, indent=1), encoding="utf-8")
    dep = pedir("departments", loc, "pageNumber=1&pageSize=1000")
    (CRUDO / "departamentos.json").write_text(json.dumps(dep, ensure_ascii=False, indent=1), encoding="utf-8")
    esp = pedir("lists/LIST_SPECIALITY", None, "pageNumber=1&pageSize=1000")
    (CRUDO / "especialidades.json").write_text(json.dumps(esp, ensure_ascii=False, indent=1), encoding="utf-8")
    ent = pedir("entities", dict.fromkeys(["codigo", "nombre", "estado", "acuerdo", "acuerdoNumero",
                "fechaAcuerdo", "nombreJurisdiccion", "clasificacion", "mascara", "idAgrupacion",
                "lstResponseEntityDto", "idJurisdiccion"]), "pageNumber=1&pageSize=1000")
    (CRUDO / "entidades.json").write_text(json.dumps(ent, ensure_ascii=False, indent=1), encoding="utf-8")


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().upper()
    s = re.sub(r"\(.*?\)", " ", s)
    return re.sub(r"[^A-Z0-9 ]", " ", re.sub(r"\s+", " ", s)).split() and " ".join(
        re.sub(r"[^A-Z0-9 ]", " ", s).split())


def clasificar(nombre, codigo=""):
    """Código de entidad según el nombre oficial del despacho (especialidad = primera palabra tras el número)."""
    n = norm(nombre)
    if not n.startswith("JUZGADO"):
        return "CSJ"  # despachos de tribunal, consejos/comisiones seccionales, centros de servicios, oficinas, DSAJ
    if "RESTITUCION DE TIERRAS" in n: return "JRT"
    if "EJECUCION DE PENAS" in n: return "JEP"
    if "ADOLESCENTE" in n or "MENORES" in n: return "JPA"
    if "ADMINISTRATIV" in n: return "JAD"
    base = re.sub(r"\b(TRANSITORIO|ADJUNTO|AMBULANTE|MUNICIPAL|DE EJECUCION EN ASUNTOS)\b", " ", n)
    m = re.match(r"JUZGADO(?: \d+)?(?: DE| DEL)? (\w+)", " ".join(base.split()))
    esp = m.group(1) if m else ""
    if esp == "PEQUENAS":
        return "JLA" if "LABORAL" in n else "JCM"
    if esp == "CIVIL": return "JCM"
    if esp == "PENAL": return "JPE"
    if esp == "FAMILIA": return "JFA"
    if esp == "LABORAL": return "JLA"
    if esp == "PROMISCUO":
        if "FAMILIA" in n: return "JFA"
        return "JPC" if "CIRCUITO" in n else "JCM"
    # respaldo: dígitos 8-9 del código de despacho = especialidad SIERJU (03 civil, 04 penal, 05 laboral, 10 familia)
    return {"03": "JCM", "04": "JPE", "05": "JLA", "10": "JFA"}.get((codigo or "")[7:9], "")


ALIAS = {  # (dep, mun SIERJU) -> codigo DANE, revisados a mano
    ("11", "011"): "11001",  # BOGOTÁ: SIERJU usa 011 para Bogotá D.C.
    ("25", "000"): "11001",  # Tribunal / sedes de Cundinamarca con localización BOGOTÁ (sede en Bogotá D.C.)
    ("05", "000"): "05001",  # Tribunal Superior y sedes "ANTIOQUIA" (Carrera 52 # 42-73, Medellín; coordenadas en Medellín)
    ("27", "086"): "27493",  # BELÉN DE BAJIRÁ: SIERJU usa 27086; en divipola_centroides.csv es 27493 NUEVO BELÉN DE BAJIRÁ
}


def cargar_limites():
    if not LIMITES.exists():
        return {}
    pol = {}
    for f in json.loads(LIMITES.read_text(encoding="utf-8"))["features"]:
        g = f["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        pol[f["properties"]["codigo_dane"]] = polys
    return pol


def dentro(lon, lat, polys):
    """Ray casting sobre anillo exterior (resta huecos)."""
    def en_anillo(ring):
        c, j = False, len(ring) - 1
        for i in range(len(ring)):
            xi, yi = ring[i][0], ring[i][1]; xj, yj = ring[j][0], ring[j][1]
            if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-12) + xi:
                c = not c
            j = i
        return c
    for p in polys:
        if p and en_anillo(p[0]) and not any(en_anillo(h) for h in p[1:]):
            return True
    return False


def km(a, b, c, d):
    import math
    return 6371 * 2 * math.asin(math.sqrt(math.sin(math.radians(c - a) / 2) ** 2 + math.cos(math.radians(a))
                                          * math.cos(math.radians(c)) * math.sin(math.radians(d - b) / 2) ** 2))


def km_al_borde(la, lo, polys):
    best = 1e9
    for p in polys:
        ring = p[0]
        for i in range(len(ring) - 1):
            (x1, y1), (x2, y2) = ring[i][:2], ring[i + 1][:2]
            dx, dy = x2 - x1, y2 - y1
            t = 0 if dx == dy == 0 else max(0, min(1, ((lo - x1) * dx + (la - y1) * dy) / (dx * dx + dy * dy)))
            best = min(best, km(la, lo, y1 + t * dy, x1 + t * dx))
    return best


TOLERANCIA_KM = 3  # límites MGN simplificados: se acepta un punto hasta 3 km por fuera del borde


def limpiar_tel(t):
    t = re.sub(r"\s+", " ", t or "").strip()
    return t if len(re.sub(r"\D", "", t)) >= 7 else ""  # descarta marcadores tipo "1-", "NR", "N/A-"


def limpiar_dir(t):
    t = re.sub(r"\s+", " ", t or "").strip()
    if re.fullmatch(r"(?i)(null|n\.?\s?a\.?|nr|n/a|ninguna)?\s*#?-?", t):
        return ""
    return re.sub(r"(?i)^null\s+", "", t)


def construir():
    limites = cargar_limites()
    descartes = []
    d = json.loads((CRUDO / "despachos.json").read_text(encoding="utf-8"))
    fecha = d["meta"]["fecha_descarga"]
    rows = d["listaDespachos"]
    mun_rama = {}
    for m in json.loads((CRUDO / "municipios.json").read_text(encoding="utf-8")).get(
            "listaDirectorioJudicialLocalizacionMun", []):
        mun_rama[(m.get("codDaneDepartamento"), m.get("codDane"))] = m.get("nombre")
    dv, dv_nom = {}, {}
    with open(DIVIPOLA, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            dv[r["codigo_dane"]] = r
            dv_nom.setdefault((r["codigo_departamento"], norm(r["municipio"])), r["codigo_dane"])
    dep_cap = {}  # capital por departamento (código XX001) para sedes con municipio 000
    out, sin_dane, sin_tipo = [], {}, {}
    for r in rows:
        cd, cm = (r.get("codigoDepartamento") or "").zfill(2), (r.get("codigoMunicipio") or "")
        nombre_loc = r.get("nombreLocalizacion") or mun_rama.get((cd, cm)) or ""
        dane = cd + cm if (cd + cm) in dv else ""
        if not dane:
            dane = ALIAS.get((cd, cm)) or dv_nom.get((cd, norm(nombre_loc)), "")
        if not dane:
            sin_dane[(cd, cm, nombre_loc)] = sin_dane.get((cd, cm, nombre_loc), 0) + 1
        ref = dv.get(dane, {})
        nombre = re.sub(r"\s+", " ", (r.get("nombreDespacho") or "")).strip()
        tipo_cod = clasificar(nombre, r.get("codigo"))
        if not tipo_cod:
            sin_tipo[nombre] = 1
        lat, lon = (r.get("latitud") or "").strip(), (r.get("longitud") or "").strip()
        try:
            la, lo = float(lat), float(lon)
            ok = -4.5 < la < 13.6 and -82 < lo < -66.5
        except ValueError:
            ok = False
        if ok and dane in limites and not dentro(lo, la, limites[dane]) \
                and km_al_borde(la, lo, limites[dane]) > TOLERANCIA_KM:
            # coordenada fuera del municipio del despacho (geocodificación errada en la fuente): se descarta
            cen = dv.get(dane)
            dist = km(la, lo, float(cen["lat"]), float(cen["lon"])) if cen else 999
            descartes.append({"fuente_id": "RAMA-" + (r.get("codigo") or ""), "codigo_dane": dane,
                              "lat_fuente": lat, "lon_fuente": lon, "km_al_centroide": round(dist, 1)})
            ok = False
        if not ok:
            lat = lon = ""
        out.append({
            "fuente_id": "RAMA-" + (r.get("codigo") or ""), "fuente": FUENTE, "codigo_entidad": tipo_cod,
            "tipo": " / ".join(x for x in [r.get("nombreJurisdiccion") or "", r.get("nombreCircuito") or ""] if x),
            "nombre": nombre,
            "departamento": ref.get("departamento") or (r.get("nombreDepartamento") or "").strip(),
            "municipio": ref.get("municipio") or nombre_loc.strip().upper(), "codigo_dane": dane,
            "direccion": limpiar_dir(r.get("direccionDespacho")),
            "telefono": limpiar_tel(r.get("telefonoDespacho")),
            "lat": lat, "lon": lon, "precision": "sede_oficial" if lat else "sin_coordenada",
            "fecha_dato": fecha + " (descarga)", "url_fuente": URL_FUENTE, "licencia": LICENCIA})
    cols = ["fuente_id", "fuente", "codigo_entidad", "tipo", "nombre", "departamento", "municipio", "codigo_dane",
            "direccion", "telefono", "lat", "lon", "precision", "fecha_dato", "url_fuente", "licencia"]
    with open(SALIDA, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(out)
    with open(DESCARTES, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["fuente_id", "codigo_dane", "lat_fuente", "lon_fuente", "km_al_centroide"])
        w.writeheader(); w.writerows(descartes)
    print("coordenadas fuera del municipio (descartadas):", len(descartes))
    print("filas", len(out), "| con teléfono", sum(1 for o in out if o["telefono"]),
          "| con dirección", sum(1 for o in out if o["direccion"]),
          "| con coord", sum(1 for o in out if o["lat"]), "| municipios", len({o["codigo_dane"] for o in out if o["codigo_dane"]}))
    print("sin DANE:", sum(sin_dane.values()), sorted(sin_dane.items(), key=lambda x: -x[1])[:60])
    print("sin tipo:", len(sin_tipo), list(sin_tipo)[:40])


if __name__ == "__main__":
    if "--solo-csv" not in sys.argv:
        descargar()
    construir()
