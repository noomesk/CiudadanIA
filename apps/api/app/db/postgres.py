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
    """Filas `{id, version, datos}`: trámites de SUIT (`suit:`) y casos enriquecidos (`caso:`)."""
    with get_pool().connection() as conn:
        return conn.execute("select id, version, datos, 1 - (embedding <=> %s::vector) as sim from casos_verificados "
                            "where estado = 'verificado_auto' order by embedding <=> %s::vector limit %s",
                            (vector, vector, k)).fetchall()


def nearest_case(vector: str) -> tuple[str, float] | None:
    """El caso enriquecido más parecido y su similitud coseno (0 a 1)."""
    with get_pool().connection() as conn:
        row = conn.execute("select id, 1 - (embedding <=> %s::vector) as sim from casos_verificados "
                           "where id like 'caso:%%' and estado = 'verificado_auto' "
                           "order by embedding <=> %s::vector limit 1", (vector, vector)).fetchone()
    return (row["id"], float(row["sim"])) if row else None


def log_enrichment(row: dict) -> None:
    cols = ("clave", "rama", "resultado", "caso_id", "herramientas", "autoridades", "normas", "descartadas", "ms")
    with get_pool().connection() as conn:
        conn.execute(f"insert into enriquecimientos ({', '.join(cols)}) values ({', '.join(['%s'] * len(cols))})",
                     tuple(row.get(c) for c in cols))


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
