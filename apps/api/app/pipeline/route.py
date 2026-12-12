"""Paso 5 · Ruta: llama al motor de reglas determinista (el LLM no decide la puerta)."""
from __future__ import annotations

from app.db.local_store import LocalStore
from app.rules.engine import RuleSet, decide
from app.schemas.models import Extraction, RouteDecision


def run(store: LocalStore, ext: Extraction, relato: str, rules: RuleSet | None = None) -> RouteDecision:
    return decide(store, ext, relato, rules)
