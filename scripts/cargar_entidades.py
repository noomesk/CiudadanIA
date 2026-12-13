"""Carga en Postgres los datos de entidades que se cruzan con la ruta.

- matriz_materias_entidades  <- data/json/matriz_materias_entidades.json
- centros_conciliacion       <- data/entidades/centros_conciliacion_sicaac_datosgovco.json (cruzado con el código DANE)
- plataformas_radicacion     <- data/entidades/directorio_plataformas_radicacion_ciudadania.json

Lee los archivos sin modificarlos, valida cada fila con el mismo esquema que usa la API, guarda todo en
una transacción y al final compara la base con los archivos fila por fila.

    cd apps/api && uv run python ../../scripts/cargar_entidades.py            # aplica la migración y carga
    cd apps/api && uv run python ../../scripts/cargar_entidades.py --verificar # solo compara
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.config import get_settings  # noqa: E402
from app.db import directorio as dirx  # noqa: E402
from app.db.entities import COLUMNS, MatrizFila, from_json  # noqa: E402

MIGRATIONS = [ROOT / "apps" / "api" / "app" / "db" / "migrations" / f for f in
              ("004_matriz_entidades.sql", "005_directorio_entidades.sql")]
SOURCE = ROOT / "data" / "json" / "matriz_materias_entidades.json"


def same(conn: psycopg.Connection, rows: list[MatrizFila]) -> bool:
    got = {(r["materia_id"], r["entidad_id"]): MatrizFila(**r) for r in
           conn.execute(f"select {', '.join(COLUMNS)} from matriz_materias_entidades").fetchall()}
    want = {(r.materia_id, r.entidad_id): r for r in rows}
    diff = [k for k in want.keys() | got.keys() if want.get(k) != got.get(k)]
    print(f"{len(want)} filas en el archivo, {len(got)} en la base, {len(diff)} distintas {sorted(diff)[:5]}")
    return not diff


def same_table(conn: psycopg.Connection, table: str, model, rows: list) -> bool:
    cols = list(model.model_fields)
    got = {r["id"]: model(**r) for r in conn.execute(f"select {', '.join(cols)} from {table}").fetchall()}
    want = {r.id: r for r in rows}
    diff = [k for k in want.keys() | got.keys() if want.get(k) != got.get(k)]
    print(f"{table}: {len(want)} en los archivos, {len(got)} en la base, {len(diff)} distintas {sorted(diff)[:3]}")
    return not diff


def upsert(cur, table: str, model, rows: list) -> None:
    cols = list(model.model_fields)
    cur.executemany(
        f"""insert into {table} ({', '.join(cols)}) values ({', '.join(f'%({c})s' for c in cols)})
            on conflict (id) do update set {', '.join(f'{c} = excluded.{c}' for c in cols[1:])}, cargado = now()""",
        [{**r.model_dump(), **({"datos": Jsonb(r.datos)} if "datos" in cols else {})} for r in rows])
    cur.execute(f"delete from {table} where id <> all(%s)", ([r.id for r in rows],))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verificar", action="store_true")
    args = ap.parse_args()
    rows = from_json(SOURCE)  # falla aquí si alguna fila no cumple el esquema
    found = dirx.from_files()
    sin_dane = [c for c in found.centros if not c.codigo_dane]
    print(f"Centros sin municipio en nuestro directorio: {len(sin_dane)} {[(c.municipio, c.departamento) for c in sin_dane][:3]}")
    with psycopg.connect(get_settings().database_url, connect_timeout=15, autocommit=True, row_factory=dict_row) as conn:
        if not args.verificar:
            for m in MIGRATIONS:
                conn.execute(m.read_text(encoding="utf-8"))
            with conn.transaction(), conn.cursor() as cur:
                cur.executemany(
                    f"""insert into matriz_materias_entidades ({', '.join(COLUMNS)})
                        values ({', '.join(f'%({c})s' for c in COLUMNS)})
                        on conflict (materia_id, entidad_id) do update set
                        {', '.join(f'{c} = excluded.{c}' for c in COLUMNS[1:])}, cargado = now()""",
                    [r.model_dump() for r in rows])
                cur.execute("delete from matriz_materias_entidades where (materia_id, entidad_id) not in "
                            "(select * from unnest(%s::text[], %s::text[]))",
                            ([r.materia_id for r in rows], [r.entidad_id for r in rows]))
                upsert(cur, "centros_conciliacion", dirx.Centro, found.centros)
                upsert(cur, "plataformas_radicacion", dirx.Plataforma, found.plataformas)
        ok = same(conn, rows)
        ok = same_table(conn, "centros_conciliacion", dirx.Centro, found.centros) and ok
        ok = same_table(conn, "plataformas_radicacion", dirx.Plataforma, found.plataformas) and ok
    print("La base coincide con data/" if ok else "La base NO coincide con data/")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
