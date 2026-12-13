"""Deja en el formato vigente (plan de marcación de la CRC) los teléfonos de los archivos de datos que lee la API.

Fijos de 10 dígitos 60X + 7, celulares 3XX, líneas 01 8000. Lo que no se puede convertir con seguridad (un
número de 6 dígitos, uno de 7 sin municipio) queda como viene; un texto sin números ('NO REPORTA') no cambia.
Usa la misma función que la API (`app.pipeline.contacto.texto_vigente`), así que correrlo dos veces no cambia nada.

Archivos:
- data/geo/salida/matriz_puntos_*.csv                       columna telefono
- data/json/directorio_puertas.json y data/csv/directorio_puertas.csv   columnas *_telefono
- data/entidades/centros_conciliacion_sicaac_datosgovco.json            tel_fono_centro
- los mapas que se generan de la matriz: data/geo/salida/{geojson,kml,mymaps} y data/geo/visor/puntos.json

Antes, revisa los números de 7 dígitos escritos sin indicativo: si el mismo número aparece así en varias regiones
es una línea nacional y el indicativo del departamento no sirve. Si los datos lo traen con indicativo explícito en
otro registro (un solo indicativo), se usa ese; si no, queda sin convertir y la API no lo ofrece para marcar. La
lista queda en apps/api/app/pipeline/telefonos_sin_indicativo.json (la usa la API también al responder).

Las fuentes crudas (data/geo/fuentes) no se tocan: son la copia de lo descargado. data/geo/consolidar.py ya escribe
los teléfonos convertidos al regenerar las salidas, y la API convierte también al responder. Solo cambia el valor del teléfono; el resto del archivo queda igual
byte a byte. Después, `scripts/cargar_entidades.py` lleva los centros convertidos a Postgres.

    cd apps/api && uv run python ../../scripts/normalizar_telefonos.py            # escribe
    cd apps/api && uv run python ../../scripts/normalizar_telefonos.py --revisar  # solo cuenta lo que cambiaría
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.db import directorio as dirx  # noqa: E402
from app.pipeline import contacto  # noqa: E402
from app.pipeline.contacto import texto_vigente  # noqa: E402

DATA = ROOT / "data"


def _csv(path: Path, columns, convert, write: bool) -> int:
    """convert(fila como dict, valor) -> valor nuevo."""
    raw = path.read_bytes().decode("utf-8")
    newline = "\r\n" if "\r\n" in raw else "\n"
    rows = list(csv.reader(io.StringIO(raw, newline="")))

    def dump(rs) -> str:
        buf = io.StringIO(newline="")
        csv.writer(buf, lineterminator=newline).writerows(rs)
        return buf.getvalue()

    if dump(rows) != raw:  # el writer no reproduce el archivo tal cual: mejor no tocarlo
        raise SystemExit(f"{path}: el CSV no se puede reescribir sin cambiar otras cosas")
    head = rows[0]
    cols = [head.index(c) for c in head if columns(c)]
    changed = 0
    for row in rows[1:]:
        rec = dict(zip(head, row))
        for i in cols:
            new = convert(rec, row[i])
            if new != row[i]:
                row[i], changed = new, changed + 1
    if write and changed:
        path.write_bytes(dump(rows).encode("utf-8"))
    return changed


def _json(path: Path, records, columns, dane_of, write: bool) -> int:
    """Reemplaza cada valor en su lugar dentro del texto, en orden, para no cambiar el formato del archivo."""
    text = path.read_bytes().decode("utf-8")  # sin traducir los saltos de línea: el archivo queda igual
    out, cursor, changed = [], 0, 0
    for rec in records(json.loads(text)):
        for key, old in rec.items():
            if not columns(key) or not isinstance(old, str):
                continue
            new = texto_vigente(old, dane_of(rec))
            needle = f"{json.dumps(key)}: {json.dumps(old, ensure_ascii=False)}"
            at = text.find(needle, cursor)
            if at < 0:
                raise SystemExit(f"{path}: no encontré {needle[:80]!r} en el texto")
            end = at + len(needle)
            if new != old:
                out.append(text[cursor:at] + f"{json.dumps(key)}: {json.dumps(new, ensure_ascii=False)}")
                changed += 1
            else:
                out.append(text[cursor:end])
            cursor = end
    out.append(text[cursor:])
    if write and changed:
        new_text = "".join(out)
        json.loads(new_text)  # sigue siendo JSON válido
        path.write_text(new_text, encoding="utf-8", newline="")
    return changed


def _compacto(path: Path, transform, write: bool) -> int:
    """JSON escrito en una sola línea (json.dump con separators=(',', ':')): transform(datos) cambia en el lugar."""
    text = path.read_bytes().decode("utf-8")
    data = json.loads(text)
    dump = lambda d: json.dumps(d, ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    if dump(data) != text:
        raise SystemExit(f"{path}: el JSON no se puede reescribir sin cambiar otras cosas")
    changed = transform(data)
    if write and changed:
        path.write_bytes(dump(data).encode("utf-8"))
    return changed


def _kml(path: Path, mapa: dict[tuple[str, str], str], write: bool) -> int:
    """Una marca por línea: '<Placemark><name>NOMBRE</name>…Tel.: TELÉFONO<br>…'."""
    from xml.sax.saxutils import escape, unescape

    lines = path.read_bytes().decode("utf-8").split("\n")
    changed = 0
    for i, line in enumerate(lines):
        m = re.match(r"<Placemark><name>(.*?)</name>.*?Tel\.: (.*?)<br>", line)
        if not m:
            continue
        new = mapa.get((unescape(m.group(1)), unescape(m.group(2))))
        if new is not None and escape(new) != m.group(2):
            lines[i] = line[:m.start(2)] + escape(new) + line[m.end(2):]
            changed += 1
    if write and changed:
        path.write_bytes("\n".join(lines).encode("utf-8"))
    return changed


def _mapa_matriz() -> dict[tuple[str, str], str]:
    """(nombre, teléfono como está en la matriz) -> teléfono convertido; solo las claves sin ambigüedad."""
    vistos: dict[tuple[str, str], set[str]] = {}
    for path in sorted((DATA / "geo" / "salida").glob("matriz_puntos_*.csv")):
        for r in csv.DictReader(path.open(encoding="utf-8", newline="")):
            vistos.setdefault((r["nombre"], r["telefono"]), set()).add(texto_vigente(r["telefono"], r["codigo_dane"]))
    return {k: next(iter(v)) for k, v in vistos.items() if len(v) == 1}


def _mapas(write: bool) -> int:
    """Los mapas que data/geo/consolidar.py genera de la matriz (se convierten antes que la matriz)."""
    mapa = _mapa_matriz()
    geo, total = DATA / "geo", 0

    def geojson(data) -> int:
        n = 0
        for f in data["features"]:
            p = f["properties"]
            new = texto_vigente(p["telefono"], p["codigo_dane"])
            if new != p["telefono"]:
                p["telefono"], n = new, n + 1
        return n

    def visor(data) -> int:
        i_nom, i_tel = data["columnas"].index("nombre"), data["columnas"].index("telefono")
        n = 0
        for fila in data["filas"]:
            new = mapa.get((fila[i_nom], fila[i_tel]), fila[i_tel])
            if new != fila[i_tel]:
                fila[i_tel], n = new, n + 1
        return n

    hechos = [(path, _compacto(path, geojson, write)) for path in sorted((geo / "salida" / "geojson").glob("*.geojson"))]
    hechos += [(path, _kml(path, mapa, write)) for path in sorted((geo / "salida" / "kml").glob("*.kml"))]
    hechos += [(path, _csv(path, lambda c: c == "Teléfono", lambda r, v: mapa.get((r["Nombre"], v), v), write))
               for path in sorted((geo / "salida" / "mymaps").glob("*.csv"))]
    hechos += [(geo / "visor" / "puntos.json", _compacto(geo / "visor" / "puntos.json", visor, write))]
    for path, n in hechos:
        total += n
    print(f"Mapas (geojson, kml, mymaps y visor, {len(hechos)} archivos): {total}")
    return total


def _sin_indicativo(textos: list[tuple[str, str | None]]) -> dict[str, str | None]:
    """Números de 7 dígitos que aparecen sin indicativo en varias regiones -> indicativo probado o None."""
    regiones: dict[str, set[str]] = {}
    prueba: dict[str, set[str]] = {}
    for texto, dane in textos:
        dep, previo = contacto.indicativo(dane), None
        for parte in contacto._trozos(texto or "")[::2]:
            num = contacto._NUM.search(contacto._EXT.split(parte, maxsplit=1)[0])
            dig = re.sub(r"\D", "", num.group(0)) if num else ""
            if len(dig) == 7 and dig[0] in "2345678":
                if previo:  # "(574)4165566, 4093440": el segundo lleva el indicativo del primero
                    prueba.setdefault(dig, set()).add(previo)
                elif dep:
                    regiones.setdefault(dig, set()).add(dep)
                continue
            hit = contacto._numero(dig, None) if len(dig) > 7 else None
            if hit and hit[1] == "fijo":
                previo = hit[0][3:6]
                prueba.setdefault(hit[0][-7:], set()).add(previo)
    out: dict[str, str | None] = {}
    for dig, regs in regiones.items():
        if len(regs) < 2:
            continue
        ev = prueba.get(dig, set())
        out[dig] = next(iter(ev)) if len(ev) == 1 else None
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--revisar", action="store_true", help="solo cuenta lo que cambiaría")
    write = not ap.parse_args().revisar

    by_dane = lambda rec: rec.get("codigo_dane")  # noqa: E731
    puertas = lambda c: c.endswith("_telefono")  # noqa: E731

    directorio = json.loads((DATA / "json" / "directorio_puertas.json").read_text(encoding="utf-8"))
    dane = dirx.DaneIndex({r["codigo_dane"]: r for r in directorio})
    sicaac = json.loads((DATA / "entidades" / dirx.CENTROS_FILE).read_text(encoding="utf-8"))
    textos = [(r["telefono"], r["codigo_dane"]) for path in sorted((DATA / "geo" / "salida").glob("matriz_puntos_*.csv"))
              for r in csv.DictReader(path.open(encoding="utf-8", newline=""))]
    textos += [(v, r["codigo_dane"]) for r in directorio for k, v in r.items() if puertas(k) and isinstance(v, str)]
    textos += [(r.get("tel_fono_centro") or "", dane.code(r.get("ciudad", ""), r.get("departamento", ""))) for r in sicaac]
    lista = Path(contacto.__file__).with_name(contacto.SIN_INDICATIVO_FILE)
    previos = json.loads(lista.read_text(encoding="utf-8"))["numeros"] if lista.exists() else {}
    nuevos = {**previos, **_sin_indicativo(textos)}  # lo ya convertido deja de verse sin indicativo: se conserva
    contacto.SIN_INDICATIVO.clear()
    contacto.SIN_INDICATIVO.update(nuevos)
    probados = sum(v is not None for v in nuevos.values())
    print(f"Líneas sin indicativo en varias regiones: {len(nuevos)} ({probados} con indicativo probado, "
          f"{len(nuevos) - probados} se dejan sin convertir)")
    if write:
        lista.write_text(json.dumps({
            "descripcion": "Números de 7 dígitos que las fuentes escriben sin indicativo en varias regiones (líneas "
                           "nacionales). Valor: indicativo probado por otro registro con indicativo explícito, o null "
                           "si no hay prueba (no se convierte ni se ofrece para marcar). Generado por "
                           "scripts/normalizar_telefonos.py.",
            "numeros": dict(sorted(nuevos.items()))}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    vigente = lambda rec, v: texto_vigente(v, by_dane(rec))  # noqa: E731
    total = _mapas(write)
    for path in sorted((DATA / "geo" / "salida").glob("matriz_puntos_*.csv")):
        total += (n := _csv(path, lambda c: c == "telefono", vigente, write))
        print(f"{path.relative_to(ROOT)}: {n}")
    path = DATA / "csv" / "directorio_puertas.csv"
    total += (n := _csv(path, puertas, vigente, write))
    print(f"{path.relative_to(ROOT)}: {n}")
    path = DATA / "json" / "directorio_puertas.json"
    total += (n := _json(path, lambda d: d, puertas, by_dane, write))
    print(f"{path.relative_to(ROOT)}: {n}")

    path = DATA / "entidades" / dirx.CENTROS_FILE
    total += (n := _json(path, lambda d: d, lambda c: c == "tel_fono_centro",
                         lambda r: dane.code(r.get("ciudad", ""), r.get("departamento", "")), write))
    print(f"{path.relative_to(ROOT)}: {n}")
    print(f"{'Cambiados' if write else 'Cambiarían'}: {total} teléfonos")


if __name__ == "__main__":
    main()
