"""Carga la matriz de materias por entidades en Postgres (tabla matriz_materias_entidades).

Lee data/json/matriz_materias_entidades.json sin modificarlo, valida cada fila (códigos, rol, largos)
y la guarda en una sola transacción. Al final compara la base con el archivo fila por fila.

    cd apps/api && uv run python ../../scripts/cargar_entidades.py            # aplica la migración y carga
    cd apps/api && uv run python ../../scripts/cargar_entidades.py --verificar # solo compara
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.config import get_settings  # noqa: E402
from app.db.entities import COLUMNS, MatrizFila, from_json  # noqa: E402

MIGRATION = ROOT / "apps" / "api" / "app" / "db" / "migrations" / "004_matriz_entidades.sql"
SOURCE = ROOT / "data" / "json" / "matriz_materias_entidades.json"


def same(conn: psycopg.Connection, rows: list[MatrizFila]) -> bool:
    got = {(r["materia_id"], r["entidad_id"]): MatrizFila(**r) for r in
           conn.execute(f"select {', '.join(COLUMNS)} from matriz_materias_entidades").fetchall()}
    want = {(r.materia_id, r.entidad_id): r for r in rows}
    diff = [k for k in want.keys() | got.keys() if want.get(k) != got.get(k)]
    print(f"{len(want)} filas en el archivo, {len(got)} en la base, {len(diff)} distintas {sorted(diff)[:5]}")
    return not diff


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verificar", action="store_true")
    args = ap.parse_args()
    rows = from_json(SOURCE)  # falla aquí si alguna fila no cumple el esquema
    with psycopg.connect(get_settings().database_url, connect_timeout=15, autocommit=True, row_factory=dict_row) as conn:
        if not args.verificar:
            conn.execute(MIGRATION.read_text(encoding="utf-8"))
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
        ok = same(conn, rows)
    print("La base coincide con data/" if ok else "La base NO coincide con data/")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
