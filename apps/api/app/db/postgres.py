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
