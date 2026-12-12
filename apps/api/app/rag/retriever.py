"""Recuperación de fuentes (LegalApp) para citar y para "qué llevar".

- LexicalRetriever (por defecto): puntaje por raíces de palabras sobre título, tema y subcategoría
  de data/json/legalapp_rutas.json, filtrado por la categoría LegalApp de la rama. Sin claves.
- VectorRetriever: embeddings (Voyage) + función SQL `match_documents` en Supabase/pgvector.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

from app.config import get_settings
from app.db.local_store import LocalStore, get_store
from app.utils.text import norm, roots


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


class Retriever(Protocol):
    def search(self, query: str, categoria: str | None = None, k: int = 3) -> list[Doc]: ...


class LexicalRetriever:
    def __init__(self, store: LocalStore | None = None) -> None:
        self.store = store or get_store()
        self._index = [
            (r, roots(f"{r['titulo']} {r.get('tema', '')} {r.get('subcategoria', '')}"))
            for r in self.store.legalapp_rutas
        ]

    def search(self, query: str, categoria: str | None = None, k: int = 3) -> list[Doc]:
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
                ref=f"data/json/legalapp_rutas.json id {r['id']}",
            )
            for s, r in scored[:k]
        ]


class VectorRetriever:
    def __init__(self) -> None:
        from app.db.supabase_client import SupabaseClient
        from app.rag.embeddings import VoyageEmbeddings

        self.emb = VoyageEmbeddings()
        self.db = SupabaseClient()

    def search(self, query: str, categoria: str | None = None, k: int = 3) -> list[Doc]:
        vec = self.emb.embed([query], "query")[0]
        rows = self.db.rpc("match_documents", {"query_embedding": vec, "match_count": k})
        return [
            Doc(id=r["id"], title=r["title"], url=r.get("source_url") or "", normas=r.get("normas") or "",
                requisitos=r["content"], categoria=categoria or "", score=r["similarity"], ref=r["source_file"])
            for r in rows
        ]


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
    if s.embeddings_provider == "voyage" and s.db_backend == "supabase":
        return VectorRetriever()
    return LexicalRetriever()
