"""Proveedores de embeddings intercambiables (EMBEDDINGS_PROVIDER).

- lexical: no usa embeddings (el retriever léxico trabaja con raíces de palabras). Sin claves.
- voyage: API de Voyage AI con httpx (VOYAGE_API_KEY, VOYAGE_MODEL). Dimensión 1024.
  Sin método de pago la cuenta permite 3 llamadas por minuto: al pasarse, quien llama usa su respaldo.
"""
from __future__ import annotations

from typing import Literal, Protocol

import httpx

from app.config import get_settings
from app.observability import meter

VOYAGE_URL = "https://api.voyageai.com/v1/embeddings"


class EmbeddingsProvider(Protocol):
    dim: int

    def embed(self, texts: list[str], kind: Literal["query", "document"], timeout: float = 60) -> list[list[float]]: ...


class VoyageEmbeddings:
    dim = 1024

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        s = get_settings()
        self.api_key = api_key or s.voyage_api_key
        self.model = model or s.voyage_model
        if not self.api_key:
            raise RuntimeError("Falta VOYAGE_API_KEY")

    def embed(self, texts: list[str], kind: Literal["query", "document"], timeout: float = 60) -> list[list[float]]:
        r = httpx.post(
            VOYAGE_URL,
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"input": texts, "model": self.model, "input_type": kind, "output_dimension": self.dim},
            timeout=timeout,
        )
        r.raise_for_status()
        body = r.json()
        meter.call("voyage", tokens_used=int(body.get("usage", {}).get("total_tokens", 0) or 0))
        return [d["embedding"] for d in body["data"]]

