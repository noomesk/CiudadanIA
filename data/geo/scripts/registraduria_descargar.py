"""Directorio oficial de sedes de la Registraduría Nacional del Estado Civil -> registraduria_sedes.csv

Fuente (oficial, pública, sin login):
  - https://wapp.registraduria.gov.co/GTH/directorio/buscar.php
    "SEDES DE LA REGISTRADURÍA NACIONAL DEL ESTADO CIVIL EN COLOMBIA": registradurías
    especiales, municipales, auxiliares y del Distrito Capital (nombre, teléfono,
    correo institucional, dirección). Sin coordenadas.
  - https://wapp.registraduria.gov.co/GTH/directorio/directorio.php?codigo=..&d=..
    Cabecera de cada delegación departamental (nombre, teléfono, dirección, ciudad).
    De esas páginas SOLO se guarda la cabecera: el resto es un directorio de
    servidores (personas) y no se descarga ni se usa.

Descarga: el sitio responde 403 ("Verifiquemos tu conexión", Cloudflare) a clientes
sin navegador (curl/urllib). No se intenta saltar esa verificación. Los crudos se
guardaron el 2026-12-12 desde el navegador integrado (página cargada normalmente,
sin resolver ningún reto) en fuentes/registraduria_crudo/:
  - buscar_php.html            copia del DOM de buscar.php (1.211 filas <tr>)
  - delegaciones_cabeceras.txt cabeceras de las 33 delegaciones (h2/h4)
Este script intenta primero una descarga directa; si recibe 403 usa los crudos.

Uso:  python3 -I scripts/registraduria_descargar.py
"""
import csv
import html
import os
import re
import sys
import unicodedata
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FUENTES = os.path.join(BASE, "fuentes")
CRUDO = os.path.join(FUENTES, "registraduria_crudo")
SALIDA = os.path.join(FUENTES, "registraduria_sedes.csv")
DIVIPOLA = os.path.join(FUENTES, "divipola_centroides.csv")

URL_SEDES = "https://wapp.registraduria.gov.co/GTH/directorio/buscar.php"
URL_DELEG = "https://wapp.registraduria.gov.co/GTH/directorio/directorio.php"
FECHA = "2026-12-12"  # fecha de descarga (la página no trae fecha de corte)
LICENCIA = ("Directorio público del sitio oficial wapp.registraduria.gov.co; sin licencia "
            "explícita: uso informativo con atribución a la Registraduría Nacional del Estado Civil")
COLS = ["fuente_id", "fuente", "codigo_entidad", "tipo", "nombre", "departamento", "municipio",
        "codigo_dane", "direccion", "telefono", "lat", "lon", "precision", "fecha_dato",
        "url_fuente", "licencia"]


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().upper()
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def limpiar(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or "")).replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip(" ,;")


def intentar_descarga():
    """Descarga directa (normalmente 403 por la verificación de Cloudflare)."""
    destino = os.path.join(CRUDO, "buscar_php.html")
    try:
        req = urllib.request.Request(URL_SEDES, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
        if b"myTable" in data:
            with open(destino, "wb") as f:
                f.write(data)
            print("descarga directa OK")
            return
    except Exception as e:  # 403 esperado
        print(f"descarga directa no disponible ({e}); se usan los crudos guardados")


# ---------------------------------------------------------------- DIVIPOLA
DEP_ALIAS = {
    "DISTRITO": "BOGOTA D C", "BOGOTA D C": "BOGOTA D C", "BOGOTA": "BOGOTA D C",
    "SAN ANDRES": "ARCHIPIELAGO DE SAN ANDRES PROVIDENCIA Y SANTA CATALINA",
    "N DE SANTANDER": "NORTE DE SANTANDER",
}
# nombre en la Registraduría -> nombre DIVIPOLA (ambos normalizados), por departamento
MUN_ALIAS = {
    ("ANTIOQUIA", "SAN ANDRES"): "SAN ANDRES DE CUERQUIA",
    ("ANTIOQUIA", "SAN PEDRO"): "SAN PEDRO DE LOS MILAGROS",
    ("ANTIOQUIA", "SANTA FE DE ANTIOQUIA"): "SANTA FE DE ANTIOQUIA",
    ("ANTIOQUIA", "CAROLINA DEL PRINCIPE"): "CAROLINA",
    ("ANTIOQUIA", "SAN VICENTE"): "SAN VICENTE FERRER",
    ("ANTIOQUIA", "PUEBLORRICO"): "PUEBLORRICO",
    ("ANTIOQUIA", "EL SANTUARIO"): "EL SANTUARIO",
    ("BOLIVAR", "CARTAGENA DE INDIAS"): "CARTAGENA DE INDIAS",
    ("BOLIVAR", "MOMPOS"): "SANTA CRUZ DE MOMPOX",
    ("BOLIVAR", "EL GUAMO"): "EL GUAMO",
    ("BOYACA", "GUICAN DE LA SIERRA"): "GUICAN DE LA SIERRA",
    ("BOYACA", "CIENAGA"): "CIENEGA",
    ("CAQUETA", "PUERTO MILAN"): "MILAN",
    ("CUNDINAMARCA", "UBATE"): "VILLA DE SAN DIEGO DE UBATE",
    ("MAGDALENA", "CHIBOLO"): "CHIVOLO",
    ("MAGDALENA", "PUEBLO VIEJO"): "PUEBLOVIEJO",
    ("META", "VISTA HERMOSA"): "VISTAHERMOSA",
    ("NARINO", "TUMACO"): "SAN ANDRES DE TUMACO",
    ("NORTE DE SANTANDER", "CUCUTA"): "SAN JOSE DE CUCUTA",
    ("SUCRE", "SINCE"): "SAN LUIS DE SINCE",
    ("SUCRE", "TOLUVIEJO"): "SAN JOSE DE TOLUVIEJO",
    ("TOLIMA", "MARIQUITA"): "SAN SEBASTIAN DE MARIQUITA",
    ("VALLE DEL CAUCA", "BUGA"): "GUADALAJARA DE BUGA",
    ("VALLE DEL CAUCA", "CALI"): "SANTIAGO DE CALI",
}


def cargar_divipola():
    deps, idx = {}, {}
    with open(DIVIPOLA, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            d, m = norm(r["departamento"]), norm(r["municipio"])
            deps.setdefault(d, r["departamento"])
            idx[(d, m)] = (r["codigo_dane"].zfill(5), r["departamento"], r["municipio"])
            # sin artículos/paréntesis para emparejar variantes
            idx.setdefault((d, re.sub(r"\b(DE|DEL|LA|EL|LOS|LAS)\b", "", m).replace("  ", " ").strip()),
                           idx[(d, m)])
    return deps, idx


def resolver(deps, idx, dep_raw, mun_raw):
    d = norm(dep_raw)
    d = DEP_ALIAS.get(d, d)
    if d not in deps:
        cand = [k for k in deps if k.startswith(d) or d.startswith(k)]
        d = cand[0] if len(cand) == 1 else d
    m = norm(mun_raw)
    # Bogotá (y la Delegación de Cundinamarca, que funciona en Bogotá)
    if d == "BOGOTA D C" or m == "BOGOTA D C":
        return idx.get(("BOGOTA D C", "BOGOTA D C"))
    m = MUN_ALIAS.get((d, m), m)
    hit = idx.get((d, m))
    if hit:
        return hit
    m2 = re.sub(r"\b(DE|DEL|LA|EL|LOS|LAS)\b", "", m).replace("  ", " ").strip()
    hit = idx.get((d, m2))
    if hit:
        return hit
    # coincidencia por prefijo única dentro del departamento
    cand = [v for (dd, mm), v in idx.items() if dd == d and (mm.startswith(m + " ") or m.startswith(mm + " "))]
    cand = list(dict.fromkeys(cand))
    return cand[0] if len(cand) == 1 else None


# ---------------------------------------------------------------- PARSEO
RE_TD = re.compile(r"<td>(.*?)</td>", re.S | re.I)
RE_HDR = re.compile(r"<b>\s*(\d+)\.\s*(.*?)\s*</b>", re.S | re.I)
RE_TEL = re.compile(r"TEL[ÉE]FONO:\s*</b>(.*?)<br", re.S | re.I)
RE_DIR = re.compile(r"DIRECCI[ÓO]N:\s*</b>(.*)$", re.S | re.I)


def tipo_de(cab):
    c = norm(cab)
    if c.startswith("REGISTRADURIA DEL DISTRITO CAPITAL"):
        return "Registraduría del Distrito Capital"
    if c.startswith("REGISTRADURIA ESPECIAL"):
        return "Registraduría Especial"
    if c.startswith("REGISTRADURIA AUXILIAR"):
        return "Registraduría Auxiliar"
    if c.startswith("REGISTRADURIA MUNICIPAL"):
        return "Registraduría Municipal"
    return "Registraduría"


def parsear_sedes():
    raw = open(os.path.join(CRUDO, "buscar_php.html"), encoding="utf-8").read()
    filas = []
    for td in RE_TD.findall(raw):
        h = RE_HDR.search(td)
        if not h:
            continue
        num, cab = h.group(1), limpiar(h.group(2))
        # "<TIPO>[ DE <SEDE>] de <Municipio> - <DEPARTAMENTO>"
        m = re.match(r"^(.*?)\s+de\s+(.+?)\s+-\s+(.+)$", cab)  # primer " de " en minúscula
        if not m:
            print("sin patrón:", cab, file=sys.stderr)
            continue
        prefijo, mun, dep = m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
        tel = RE_TEL.search(td)
        dire = RE_DIR.search(td)
        filas.append(dict(num=num, cab=cab, prefijo=prefijo, mun=mun, dep=dep,
                          tel=limpiar(tel.group(1)) if tel else "",
                          dir=limpiar(dire.group(1)) if dire else ""))
    return filas


def parsear_delegaciones():
    out = []
    for line in open(os.path.join(CRUDO, "delegaciones_cabeceras.txt"), encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        codigo, d, nombre, tel, dire, ciudad = [x.strip() for x in line.rstrip("\n").split("|")]
        mun, _, dep = ciudad.rpartition(" - ")
        out.append(dict(codigo=codigo, d=d, nombre=nombre, tel=tel, dir=dire, mun=mun, dep=dep))
    return out


def titulo(s):
    return " ".join(w if w.isupper() and len(w) <= 3 and w not in ("DE", "DEL", "LA", "EL") else w.capitalize()
                    if w.isupper() else w for w in s.split())


def main():
    os.makedirs(CRUDO, exist_ok=True)
    intentar_descarga()
    deps, idx = cargar_divipola()
    rows, sin_dane = [], []

    for s in parsear_sedes():
        tipo = tipo_de(s["prefijo"])
        hit = resolver(deps, idx, s["dep"], s["mun"])
        es_bog = norm(s["dep"]) in ("DISTRITO", "BOGOTA D C")
        if not hit:
            sin_dane.append(s["cab"])
        # nombre legible: el encabezado oficial sin el número de fila
        nombre = re.sub(r"^REGISTRADURIA", "Registraduría", s["cab"])
        if es_bog and tipo == "Registraduría Auxiliar":
            nombre += " (localidad, Bogotá D.C.)"
        rows.append({
            "fuente_id": f"RNEC-SEDE-{s['num']}",
            "fuente": "Registraduría Nacional del Estado Civil - Sedes en Colombia (wapp.registraduria.gov.co/GTH/directorio)",
            "codigo_entidad": "REG",
            "tipo": tipo,
            "nombre": nombre,
            "departamento": hit[1] if hit else s["dep"],
            "municipio": hit[2] if hit else s["mun"],
            "codigo_dane": hit[0] if hit else "",
            "direccion": s["dir"],
            "telefono": s["tel"],
            "lat": "", "lon": "", "precision": "sin_coordenada",
            "fecha_dato": FECHA, "url_fuente": URL_SEDES, "licencia": LICENCIA,
        })

    for d in parsear_delegaciones():
        hit = resolver(deps, idx, d["dep"], d["mun"])
        if not hit:
            sin_dane.append(d["nombre"])
        rows.append({
            "fuente_id": f"RNEC-DELEG-{d['codigo']}",
            "fuente": "Registraduría Nacional del Estado Civil - Directorio de delegaciones (wapp.registraduria.gov.co/GTH/directorio)",
            "codigo_entidad": "REG",
            "tipo": "Delegación Departamental",
            "nombre": d["nombre"].replace("DELEGACIÓN DEPARTAMENTAL DE", "Delegación Departamental de"),
            "departamento": hit[1] if hit else d["dep"],
            "municipio": hit[2] if hit else d["mun"],
            "codigo_dane": hit[0] if hit else "",
            "direccion": d["dir"],
            "telefono": d["tel"],
            "lat": "", "lon": "", "precision": "sin_coordenada",
            "fecha_dato": FECHA,
            "url_fuente": f"{URL_DELEG}?codigo={d['codigo']}&d={d['d'].replace(' ', '%20')}",
            "licencia": LICENCIA,
        })

    with open(SALIDA, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)

    n = len(rows)
    print(f"filas: {n}")
    print(f"con dirección: {sum(1 for r in rows if r['direccion'])}")
    print(f"con teléfono: {sum(1 for r in rows if r['telefono'])}")
    print(f"con coordenadas: {sum(1 for r in rows if r['lat'])}")
    print(f"con codigo_dane: {sum(1 for r in rows if r['codigo_dane'])}")
    print(f"municipios distintos: {len({r['codigo_dane'] for r in rows if r['codigo_dane']})}")
    for t in sorted({r['tipo'] for r in rows}):
        print(f"  {t}: {sum(1 for r in rows if r['tipo'] == t)}")
    if sin_dane:
        print(f"sin codigo_dane ({len(sin_dane)}):")
        for c in sin_dane:
            print("  -", c)


if __name__ == "__main__":
    main()
