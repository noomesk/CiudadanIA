"""Calcula las métricas de metricas.json para cualquier entidad y territorio.

Uso:
  python3 -I calcular_metricas.py --entidad COM --dane 11001
  python3 -I calcular_metricas.py --entidad POL --dane 05 --eventos eventos.jsonl --desde 2026-12-01 --hasta 2026-12-31
  python3 -I calcular_metricas.py --entidad todas --resumen        (tabla del directorio para las 67 entidades)

--dane acepta códigos de 2 dígitos (departamento) o 5 (municipio), separados por coma; vacío = nacional.
--eventos es un JSONL con los eventos anónimos de la API (campos de ALLOWED_FIELDS). Sin eventos solo salen
las métricas del directorio (DIR, ACC04, REF01). Las celdas con menos de k orientaciones se ocultan.
"""
import argparse, csv, glob, json, os, statistics, collections, datetime

AQUI = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(AQUI)
GEO = os.path.join(KIT, "geo", "salida")
CAT = json.load(open(os.path.join(AQUI, "metricas.json"), encoding="utf-8"))
APROX = set(next(m for m in CAT["metricas"] if m["id"] == "DIR02")["parametros"]["aproximadas"])


def en_ambito(dane, ambito):
    return not ambito or any(dane.startswith(a) for a in ambito)


def pct(a, b):
    return round(a / b, 4) if b else None


def semaforo(mid, valor):
    m = next(x for x in CAT["metricas"] if x["id"] == mid)
    u = m.get("umbral")
    if valor is None or not u:
        return ""
    alto = m["mejor_si"] == "alto"
    if (valor >= u["verde"]) if alto else (valor <= u["verde"]):
        return "verde"
    if (valor >= u["amarillo"]) if alto else (valor <= u["amarillo"]):
        return "amarillo"
    return "rojo"


def directorio(entidades, ambito):
    filas = [x for f in sorted(glob.glob(os.path.join(GEO, "matriz_puntos_*.csv"))) for x in csv.DictReader(open(f, encoding="utf-8"))]
    filas = [x for x in filas if (not entidades or x["codigo_entidad"] in entidades) and en_ambito(x["codigo_dane"], ambito)]
    n = len(filas)
    r = {"DIR01": n,
         "DIR02": pct(sum(x["precision"] not in APROX for x in filas), n),
         "DIR03": pct(sum(bool(x["telefono"].strip()) for x in filas), n),
         "DIR04": pct(sum(bool(x["horario"].strip()) for x in filas), n),
         "DIR05": pct(sum(bool(x["direccion"].strip()) for x in filas), n),
         "DIR06": pct(sum(bool(x["alerta"].strip()) for x in filas), n),
         "DIR07": pct(sum(x["precision"] == "sede_oficial" for x in filas), n)}
    alertas = [{"id": x["id"], "nombre": x["nombre"], "municipio": x["municipio"], "alerta": x["alerta"]} for x in filas if x["alerta"].strip()]
    sedes_por_dane = collections.Counter(x["codigo_dane"] for x in filas)
    # ACC04: solo para las entidades que tiene la tabla de cobertura
    cob = list(csv.DictReader(open(os.path.join(GEO, "cobertura_municipios.csv"), encoding="utf-8")))
    acc04 = {}
    for e in entidades or []:
        col = f"{e}_ubicacion"
        if cob and col in cob[0]:
            c = collections.Counter((x[col] or "sin dato") for x in cob if en_ambito(x["codigo_dane"], ambito) and x["tipo"] == "Municipio")
            acc04[e] = dict(c)
    return r, alertas, sedes_por_dane, acc04


def eventos(ruta, entidades, ambito, desde, hasta, k, sedes_por_dane):
    ev = [json.loads(l) for l in open(ruta, encoding="utf-8") if l.strip()]
    ev = [e for e in ev if desde <= (e.get("ts") or "")[:10] <= hasta]
    del_ambito = [e for e in ev if en_ambito(e.get("codigo_dane") or "", ambito)]
    mias = [e for e in del_ambito if not entidades or set(e.get("primary_doors") or []) & set(entidades)]
    n, N = len(mias), len(del_ambito)
    ocultar = lambda c: {kk: (v if v >= k else f"menos de {k}") for kk, v in c.most_common()}
    lat = [((e.get("latency_ms") or {}).get("total") or 0) / 1000 for e in mias if e.get("latency_ms")]
    con_ubic = [e for e in mias if e.get("has_location")]
    por_mun = collections.Counter(e["codigo_dane"] for e in con_ubic if e.get("codigo_dane"))
    r = {"DEM01": n, "DEM02": pct(n, N),
         "DEM03": ocultar(collections.Counter(dict(collections.Counter(e.get("submateria_id") for e in mias).most_common(10)))),
         "DEM04": ocultar(por_mun),
         "DEM06": ocultar(collections.Counter("foto" if e.get("foto") else (e.get("channel") or "sin dato") for e in mias)),
         "ORI01": pct(sum(e.get("certeza") == "alta" for e in mias), n),
         "ORI02": pct(sum(bool(e.get("referred")) for e in mias), n),
         "ORI03": round(statistics.mean([e.get("clarify_count") or 0 for e in mias]), 2) if mias else None,
         "ORI04": pct(sum(bool(e.get("error_code")) for e in mias), n),
         "ORI05": pct(sum((e.get("verify_dropped") or 0) > 0 for e in mias), n),
         "ORI06": {"p50": round(statistics.median(lat), 1), "p95": round(sorted(lat)[int(0.95 * (len(lat) - 1))], 1)} if lat else None,
         "URG01": ocultar(collections.Counter(m for e in mias if e.get("triage_triggered") for m in (e.get("triage_reasons") or ["sin motivo"]))),
         "ACC01": pct(sum(bool(e.get("has_office")) for e in con_ubic), len(con_ubic)),
         "ACC02": sorted(d for d, c in por_mun.items() if c >= k and not sedes_por_dane.get(d))}
    # campos nuevos: se calculan solo si el evento ya los trae
    if any("conciliacion_indicada" in e for e in mias):
        r["CON01"] = pct(sum(bool(e.get("conciliacion_indicada")) for e in mias), n)
    if any("util" in e for e in mias):
        resp = [e for e in mias if e.get("util") in ("sí", "si", "no")]
        r["ORI07"] = pct(sum(e["util"] in ("sí", "si") for e in resp), len(resp))
    if any("dist_km_sede" in e for e in mias):
        d = [e["dist_km_sede"] for e in mias if e.get("dist_km_sede") is not None]
        r["ACC03"] = statistics.median(d) if d else None
    if any("enfoques" in e for e in mias):
        r["ENF01"] = {"con_enfoque": pct(sum(bool(e.get("enfoques")) for e in mias), n),
                      "por_enfoque": ocultar(collections.Counter(c for e in mias for c in (e.get("enfoques") or [])))}
    if any("other_doors" in e for e in ev):
        r["DEM07"] = sum(1 for e in del_ambito if set(e.get("other_doors") or []) & set(entidades or []))
    return r


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--entidad", default="todas")
    p.add_argument("--dane", default="")
    p.add_argument("--eventos")
    hoy = datetime.date.today()
    p.add_argument("--desde", default=str(hoy - datetime.timedelta(days=30)))
    p.add_argument("--hasta", default=str(hoy))
    p.add_argument("--k", type=int, default=CAT["parametros_globales"]["k_minimo"]["por_defecto"])
    p.add_argument("--resumen", action="store_true", help="tabla del directorio para cada entidad")
    a = p.parse_args()
    ambito = [d.strip() for d in a.dane.split(",") if d.strip()]
    if a.resumen:
        filas = [x for f in sorted(glob.glob(os.path.join(GEO, "matriz_puntos_*.csv"))) for x in csv.DictReader(open(f, encoding="utf-8"))]
        cods = sorted({x["codigo_entidad"] for x in filas})
        w = csv.writer(open(1, "w", closefd=False))
        w.writerow(["entidad", "DIR01_sedes", "DIR02_exacto", "DIR03_telefono", "DIR04_horario", "DIR05_direccion", "DIR06_alerta", "DIR07_oficial"])
        for c in cods:
            r, *_ = directorio({c}, ambito)
            w.writerow([c] + [r[k] for k in ("DIR01", "DIR02", "DIR03", "DIR04", "DIR05", "DIR06", "DIR07")])
        return
    entidades = None if a.entidad == "todas" else {e.strip() for e in a.entidad.split(",")}
    r, alertas, sedes_por_dane, acc04 = directorio(entidades, ambito)
    out = {"parametros": {"entidad": a.entidad, "ambito": ambito or "nacional", "desde": a.desde, "hasta": a.hasta, "k_minimo": a.k},
           "metricas": {**r, "ACC04": acc04}, "sedes_con_alerta": alertas[:50]}
    if a.eventos:
        out["metricas"].update(eventos(a.eventos, entidades, ambito, a.desde, a.hasta, a.k, sedes_por_dane))
    out["semaforo"] = {m: semaforo(m, v) for m, v in out["metricas"].items() if isinstance(v, (int, float)) and m in {x["id"] for x in CAT["metricas"]}}
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
