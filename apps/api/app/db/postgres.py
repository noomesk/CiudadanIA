"""Postgres con pgvector: documentos de la base de conocimiento (DB_BACKEND=postgres).

Síncrono a propósito: el orquestador lo llama en un hilo, y así corre igual en Windows y en Linux.
"""
from __future__ import annotations

from functools import lru_cache

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import get_settings


@lru_cache
def get_pool() -> ConnectionPool:
    return ConnectionPool(
        get_settings().database_url, min_size=1, max_size=5, timeout=3, open=True,
        check=ConnectionPool.check_connection,
        kwargs={"row_factory": dict_row, "connect_timeout": 5, "autocommit": True,
                "options": "-c statement_timeout=3000"},
    )


def vector_literal(values: list[float]) -> str:
    return "[" + ",".join(f"{v:.7g}" for v in values) + "]"


def submateria_embedding(submateria_id: str) -> str | None:
    with get_pool().connection() as conn:
        row = conn.execute("select embedding::text as e from documentos where id = %s",
                           (f"submateria:{submateria_id}",)).fetchone()
    return row["e"] if row else None


def search_documents(vector: str | None, words: list[str], k: int) -> list[dict]:
    with get_pool().connection() as conn:
        return conn.execute(
            "select * from buscar_documentos(%s::vector, to_tsquery('spanish', %s), %s)",
            (vector, " | ".join(words), k),
        ).fetchall()


def similar_cases(vector: str, k: int = 5) -> list[dict]:
    with get_pool().connection() as conn:
        rows = conn.execute("select datos from casos_verificados where estado = 'verificado_auto' "
                            "order by embedding <=> %s::vector limit %s", (vector, k)).fetchall()
    return [r["datos"] for r in rows]


def save_case(case_id: str, datos: str, herramienta: str, vector: str) -> None:
    """Una entrada retirada no revive sola; si la ficha oficial cambió, sube la versión."""
    with get_pool().connection() as conn:
        conn.execute(
            "insert into casos_verificados as c (id, datos, herramienta, embedding) "
            "values (%s, %s::jsonb, %s, %s::vector) on conflict (id) do update set "
            "version = c.version + (c.datos is distinct from excluded.datos)::int, "
            "datos = excluded.datos, embedding = excluded.embedding, consultado = now() "
            "where c.estado <> 'retirado'",
            (case_id, datos, herramienta, vector))
