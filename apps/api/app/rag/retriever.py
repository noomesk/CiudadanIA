"""Recuperación de fuentes (LegalApp) para citar y para "qué llevar".

- LexicalRetriever (por defecto): puntaje por raíces de palabras sobre título, tema y subcategoría
  de data/json/legalapp_rutas.json, filtrado por la categoría LegalApp de la rama. Sin claves.
- PostgresRetriever (DB_BACKEND=postgres): Voyage + texto con la función SQL `buscar_documentos`.
"""
from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

import httpx
import psycopg
from psycopg_pool import PoolTimeout

from app.config import get_settings
from app.db import postgres
from app.db.local_store import LocalStore, get_store
from app.observability import usage
from app.rag.embeddings import VoyageEmbeddings
from app.utils.text import norm, roots

log = logging.getLogger(__name__)


@dataclass
class Doc:
    id: str
    title: str
    url: str
    normas: str
    requisitos: str
    categoria: str
    score: float
    ref: str
    autoridad: str = ""


class Retriever(Protocol):
    external: bool  # envía la consulta fuera de la API

    def search(self, query: str, categoria: str | None = None, k: int = 3, submateria_id: str = "") -> list[Doc]: ...


class LexicalRetriever:
    external = False

    def __init__(self, store: LocalStore | None = None) -> None:
        self.store = store or get_store()
        self._index = [
            (r, roots(f"{r['titulo']} {r.get('tema', '')} {r.get('subcategoria', '')}"))
            for r in self.store.legalapp_rutas
        ]

    def search(self, query: str, categoria: str | None = None, k: int = 3, submateria_id: str = "") -> list[Doc]:
        q = roots(query)
        cat = norm(categoria) if categoria else None
        scored = []
        for r, words in self._index:
            if cat and cat not in norm(r.get("categoria", "")):
                continue
            s = len(q & words)
            if s:
                scored.append((s, r))
        scored.sort(key=lambda x: -x[0])
        return [
            Doc(
                id=r["id"], title=r["titulo"], url=r.get("url", ""), normas=r.get("normas", ""),
                requisitos=r.get("requisitos", ""), categoria=r.get("categoria", ""), score=float(s),
                ref=f"data/json/legalapp_rutas.json id {r['id']}", autoridad=r.get("autoridad", ""),
            )
            for s, r in scored[:k]
        ]


class PostgresRetriever:
    """Búsqueda híbrida (vector + texto). Respaldos: si Voyage no responde usa el vector guardado de la
    submateria; si Postgres no responde, el buscador léxico local."""

    external = True

    def __init__(self, fallback: LexicalRetriever | None = None) -> None:
        self.fallback = fallback or LexicalRetriever()
        s = get_settings()
        self.emb = VoyageEmbeddings() if s.embeddings_provider == "voyage" and s.voyage_api_key else None
        self._voyage_paused_until = 0.0

    def _vector(self, query: str, submateria_id: str) -> str | None:
        if self.emb and time.monotonic() >= self._voyage_paused_until:
            try:
                vec = postgres.vector_literal(self.emb.embed([query], "query", timeout=2)[0])
                usage.ok("voyage")
                return vec
            except (httpx.HTTPError, KeyError, ValueError) as exc:
                self._voyage_paused_until = time.monotonic() + 20  # límite por minuto o caída
                log.warning("Voyage no disponible: %s", type(exc).__name__)
        if self.emb:
            usage.fallback("voyage")
        return postgres.submateria_embedding(submateria_id) if submateria_id else None

    def search(self, query: str, categoria: str | None = None, k: int = 3, submateria_id: str = "") -> list[Doc]:
        words = sorted(roots(query, size=40))
        try:
            rows = postgres.search_documents(self._vector(query, submateria_id), words, k)
        except (psycopg.Error, PoolTimeout) as exc:
            log.warning("Postgres no disponible, se usa la búsqueda local: %s", type(exc).__name__)
            usage.fallback("postgres")
            return self.fallback.search(query, categoria, k)
        usage.ok("postgres")
        return [Doc(id=r["id"], title=r["titulo"], url=r["url"], normas=r["normas"], requisitos=r["requisitos"],
                    categoria=r["categoria"], score=r["puntaje"], ref=r["ref"],
                    autoridad=r["autoridad"]) for r in rows]


def split_items(text: str, limit: int = 4, max_len: int = 160) -> list[str]:
    """Parte un texto numerado de LegalApp ("1. ... 2. ...") en ítems cortos."""
    parts = [p.strip(" .;\n") for p in re.split(r"(?:^|\s)\d+\s?\.\s", text or "") if p.strip(" .;\n")]
    out = []
    for p in parts[:limit]:
        out.append(p if len(p) <= max_len else p[: max_len - 1].rsplit(" ", 1)[0] + "…")
    return out


@lru_cache
def get_retriever() -> Retriever:
    s = get_settings()
    if s.db_backend == "postgres" and s.database_url:
        return PostgresRetriever()
    return LexicalRetriever()
