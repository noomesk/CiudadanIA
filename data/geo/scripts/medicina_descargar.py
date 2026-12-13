"""Directorio oficial de sedes del Instituto Nacional de Medicina Legal y Ciencias Forenses.

Fuente: Directorio Institucional (SICLICO), enlazado desde
https://www.medicinalegal.gov.co/servicios-a-la-ciudadania/directorio
-> https://siclico.medicinalegal.gov.co/directorioML

La página trae embebidos:
  - la tabla de 283 dependencias (departamento, municipio, nombre, id)
  - el arreglo JS `dependencias` con latitud/longitud de cada una.
La dirección, el teléfono y el horario se muestran al seleccionar una fila
(petición AJAX de lectura de PrimeFaces, la misma que hace el clic en la tabla).
No se guardan nombres de funcionarios: el bloque "Responsable" se elimina de
los crudos y no pasa al CSV. Tampoco se guardan correos.

Uso: python3 -I medicina_descargar.py [--limite N] [--sin-red]
  --sin-red  reconstruye el CSV con los crudos ya guardados.
"""
import csv
import datetime as dt
import html
import http.cookiejar
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

GEO = Path(__file__).resolve().parent.parent
CRUDO = GEO / "fuentes" / "medicina_crudo"
SALIDA = GEO / "fuentes" / "medicina_sedes.csv"
DIVIPOLA = GEO / "fuentes" / "divipola_centroides.csv"
URL = "https://siclico.medicinalegal.gov.co/directorioML"
POST = "https://siclico.medicinalegal.gov.co/directorioML/faces/directorio/directorio.xhtml"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"
COLS = ["fuente_id", "fuente", "codigo_entidad", "tipo", "nombre", "departamento", "municipio",
        "codigo_dane", "direccion", "telefono", "lat", "lon", "precision", "fecha_dato",
        "url_fuente", "licencia"]

RE_RESP = re.compile(r'<tr>\s*<td class="label">\s*Responsable:.*?</tr>', re.S)
RE_MAIL = re.compile(r'<a href="/cdn-cgi/l/email-protection[^"]*">.*?</a>', re.S)


def limpiar_crudo(t: str) -> str:
    t = RE_RESP.sub("<!-- responsable omitido -->", t)
    return RE_MAIL.sub("[correo omitido]", t)


def texto(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().upper()
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def abrir():
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.addheaders = [("User-Agent", UA), ("Accept-Language", "es-CO,es;q=0.9")]
    return op


def leer_pagina(op):
    with op.open(URL, timeout=60) as r:
        return r.read().decode("utf-8")


def parse_tabla(h):
    filas = []
    for rk, cuerpo in re.findall(r'<tr data-ri="\d+" data-rk="([^"]+)"[^>]*>(.*?)</tr>', h, re.S):
        tds = [texto(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", cuerpo, re.S)]
        filas.append({"id": rk, "departamento": tds[0], "municipio": tds[1], "nombre": tds[2]})
    m = re.search(r"var dependencias\s*=\s*(\[.*?\]);", h, re.S)
    coords = {d["consecutivo"]: d for d in json.loads(m.group(1))}
    vs = re.search(r'name="javax.faces.ViewState"[^>]*value="([^"]+)"', h).group(1)
    return filas, coords, vs


def detalle(op, vs, rk):
    datos = {
        "javax.faces.partial.ajax": "true",
        "javax.faces.source": "tableForm:tabla",
        "javax.faces.partial.execute": "tableForm:tabla",
        "javax.faces.partial.render": "detailForm",
        "javax.faces.behavior.event": "rowSelect",
        "javax.faces.partial.event": "rowSelect",
        "tableForm:tabla_instantSelectedRowKey": rk,
        "tableForm": "tableForm",
        "tableForm:tabla:j_idt25": "",
        "tableForm:tabla:j_idt28": "",
        "tableForm:tabla:j_idt31": "",
        "tableForm:tabla_selection": rk,
        "tableForm:tabla_scrollState": "0,0",
        "javax.faces.ViewState": vs,
    }
    req = urllib.request.Request(POST, data=urllib.parse.urlencode(datos).encode(), headers={
        "Faces-Request": "partial/ajax", "X-Requested-With": "XMLHttpRequest",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", "Referer": URL})
    with op.open(req, timeout=60) as r:
        return r.read().decode("utf-8")


def parse_detalle(t):
    out = {}
    for lab, val in re.findall(r'<td class="label">\s*(.*?)\s*</td>\s*<td>(.*?)</td>', t, re.S):
        out[texto(lab).rstrip(":")] = texto(val)
    m = re.search(r'<tr class="tituloDetalle">\s*<td[^>]*>(.*?)</td>', t, re.S)
    out["_titulo"] = texto(m.group(1)) if m else ""
    return out


def tipo_de(nombre):
    n = norm(nombre)
    if n == "DIRECCION GENERAL":
        return "Dirección General"
    if n.startswith("DIRECCION REGIONAL"):
        return "Dirección Regional"
    if n.startswith("DIRECCION SECCIONAL") or n.startswith("SECCIONAL"):
        return "Dirección Seccional"
    if n.startswith("UNIDAD BASICA"):
        return "Unidad Básica"
    if n.startswith("UNIDAD"):
        return "Unidad / punto de atención"
    if n.split()[0] in {"GRUPO", "OFICINA", "SUBDIRECCION", "ESCUELA"}:
        return "Grupo o dependencia interna"
    return "Otra dependencia"


def divipola():
    idx = {}
    with open(DIVIPOLA, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            idx[(norm(r["departamento"]), norm(r["municipio"]))] = r["codigo_dane"].zfill(5)
    alias_dep = {"BOGOTA D C": "BOGOTA D C", "SAN ANDRES": "ARCHIPIELAGO DE SAN ANDRES PROVIDENCIA Y SANTA CATALINA",
                 "SAN ANDRES Y PROVIDENCIA": "ARCHIPIELAGO DE SAN ANDRES PROVIDENCIA Y SANTA CATALINA",
                 "VALLE": "VALLE DEL CAUCA", "NORTE SANTANDER": "NORTE DE SANTANDER"}
    deps = {d for d, _ in idx}

    def buscar(dep, mun):
        d, m = norm(dep), norm(mun)
        d = alias_dep.get(d, d)
        if d not in deps:
            cand = [x for x in deps if x.startswith(d) or d.startswith(x)]
            d = cand[0] if len(cand) == 1 else d
        if (d, m) in idx:
            return idx[(d, m)]
        if d == "BOGOTA D C" or m.startswith("BOGOTA"):
            return "11001"
        if d.startswith("ARCHIPIELAGO") and m == "SAN ANDRES":
            return "88001"
        for regla in (lambda mm: mm.replace(" ", "") == m.replace(" ", ""),
                      lambda mm: mm.endswith(" " + m),
                      lambda mm: mm.startswith(m) or m.startswith(mm)):
            cand = [c for (dd, mm), c in idx.items() if dd == d and regla(mm)]
            if len(cand) == 1:
                return cand[0]
        return ""
    return buscar


def main():
    args = sys.argv[1:]
    limite = int(args[args.index("--limite") + 1]) if "--limite" in args else None
    sin_red = "--sin-red" in args
    CRUDO.mkdir(parents=True, exist_ok=True)
    (CRUDO / "detalle").mkdir(exist_ok=True)
    pag = CRUDO / "directorioML.html"
    op = abrir()
    if sin_red:
        h = pag.read_text(encoding="utf-8")
    else:
        h = leer_pagina(op)
        pag.write_text(limpiar_crudo(h), encoding="utf-8")
    filas, coords, vs = parse_tabla(h)
    json.dump({"fecha_descarga": dt.date.today().isoformat(), "url": URL,
               "dependencias": list(coords.values())},
              open(CRUDO / "dependencias_coordenadas.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"filas tabla: {len(filas)}  con coordenadas: {len(coords)}")

    buscar = divipola()
    hoy = dt.date.today().isoformat()
    salida, fallos = [], []
    for i, f in enumerate(filas[:limite] if limite else filas):
        arch = CRUDO / "detalle" / f"{f['id']}.xml"
        if not arch.exists() and not sin_red:
            for intento in range(3):
                try:
                    t = detalle(op, vs, f["id"])
                    m = re.search(r'ViewState:0"><!\[CDATA\[([^\]]+)\]\]>', t)
                    if m:
                        vs = m.group(1)
                    break
                except Exception as e:  # noqa: BLE001
                    print("reintento", f["id"], e)
                    time.sleep(3)
            else:
                fallos.append(f["id"])
                continue
            arch.write_text(limpiar_crudo(t), encoding="utf-8")
            time.sleep(0.4)
        d = parse_detalle(arch.read_text(encoding="utf-8")) if arch.exists() else {}
        if d.get("_titulo") and norm(d["_titulo"]) != norm(f["nombre"]):
            print("AVISO detalle no coincide:", f["nombre"], "|", d["_titulo"])
            d = {}
        c = coords.get(f["id"], {})
        lat, lon = (c.get("latitud") or "").strip(), (c.get("longitud") or "").strip()
        salida.append({
            "fuente_id": f["id"], "fuente": "INMLCF - Directorio Institucional (SICLICO)",
            "codigo_entidad": "MED", "tipo": tipo_de(f["nombre"]), "nombre": f["nombre"],
            "departamento": f["departamento"], "municipio": f["municipio"],
            "codigo_dane": buscar(f["departamento"], f["municipio"]),
            "direccion": d.get("Dirección", ""), "telefono": d.get("Teléfono", ""),
            "lat": lat, "lon": lon, "precision": "sede_oficial" if lat and lon else "sin_coordenada",
            "fecha_dato": hoy, "url_fuente": URL,
            "licencia": "Información pública institucional (Ley 1712 de 2014); sin licencia abierta explícita",
        })
        if (i + 1) % 50 == 0:
            print(i + 1, "listas")
    with open(SALIDA, "w", encoding="utf-8", newline="") as fo:
        w = csv.DictWriter(fo, fieldnames=COLS)
        w.writeheader()
        w.writerows(salida)
    print(f"escritas {len(salida)} filas en {SALIDA}; fallos: {len(fallos)}")
    sin_dane = sorted({(r['departamento'], r['municipio']) for r in salida if not r['codigo_dane']})
    if sin_dane:
        print("sin codigo_dane:", sin_dane)


if __name__ == "__main__":
    main()
