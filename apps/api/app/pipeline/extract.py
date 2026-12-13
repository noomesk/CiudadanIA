"""Paso 2 · Extracción: relato -> Extraction (LLM rápido).

El LLM solo extrae. Se limpian datos personales que pudiera haber copiado en los hechos.
"""
from __future__ import annotations

from app.llm.client import LLMClient
from app.observability.anonymize import scrub
from app.schemas.models import Extraction


async def run(llm: LLMClient, relato: str, answers: list[str] | None = None) -> Extraction:
    ext = await llm.extract(relato, answers or [])
    return ext.model_copy(update={
        "hechos": [scrub(h) for h in ext.hechos],
        "partes": [scrub(p) for p in ext.partes],
        "relacion": scrub(ext.relacion),
        "busqueda": scrub(ext.busqueda),
    })
