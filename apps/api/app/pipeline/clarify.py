"""Paso 3 · Preguntas de aclaración (máximo 3, cortas).

Solo si la confianza es baja. Orden: preguntas del motor (desempate de la taxonomía y reglas),
la pregunta del LLM y, si falta, el municipio (data/guia_respuesta.md: máximo 2 preguntas + municipio).
"""
from __future__ import annotations

from app.schemas.models import Extraction, RouteDecision

MUNICIPIO_Q = "¿En qué municipio vives?"  # data/guia_respuesta.md ("Preguntas que puede hacer")


def run(ext: Extraction, decision: RouteDecision, threshold: float, has_location: bool, max_q: int = 3) -> list[str]:
    if ext.confianza >= threshold and decision.certeza != "baja":
        return []
    # Las preguntas del motor (datos del equipo de Derecho) van primero; la del LLM solo si no hay.
    questions = [q.strip() for q in decision.preguntas if q.strip()][:2]
    if not questions and ext.pregunta_si_dudas.strip():
        questions.append(ext.pregunta_si_dudas.strip())
    if not has_location and not ext.municipio:
        questions.append(MUNICIPIO_Q)
    return questions[:max_q]
