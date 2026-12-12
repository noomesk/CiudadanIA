"""Proveedores de embeddings intercambiables (EMBEDDINGS_PROVIDER).

- lexical: no usa embeddings (el retriever léxico trabaja con raíces de palabras). Sin claves.
- voyage: API de Voyage AI con httpx (VOYAGE_API_KEY, VOYAGE_MODEL). Dimensión 1024.
"""
from __future__ import annotations

from typing import Literal, Protocol

import httpx

from app.config import get_settings

VOYAGE_URL = "https://api.voyageai.com/v1/embeddings"


class EmbeddingsProvider(Protocol):
    dim: int

    def embed(self, texts: list[str], kind: Literal["query", "document"]) -> list[list[float]]: ...


class VoyageEmbeddings:
    dim = 1024

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        s = get_settings()
        self.api_key = api_key or s.voyage_api_key
        self.model = model or s.voyage_model
        if not self.api_key:
            raise RuntimeError("Falta VOYAGE_API_KEY")

    def embed(self, texts: list[str], kind: Literal["query", "document"]) -> list[list[float]]:
        r = httpx.post(
            VOYAGE_URL,
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"input": texts, "model": self.model, "input_type": kind},
            timeout=60,
        )
        r.raise_for_status()
        return [d["embedding"] for d in r.json()["data"]]


def get_embeddings() -> EmbeddingsProvider | None:
    if get_settings().embeddings_provider == "voyage":
        return VoyageEmbeddings()
    return None
