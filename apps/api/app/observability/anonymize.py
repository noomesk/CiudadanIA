"""Anonimización (Ley 1581 de 2012: sin datos personales reales).

- scrub: reemplaza correos, teléfonos, cédulas y nombres presentados ("me llamo ...") en texto libre.
- safe_event: lista blanca de campos permitidos en observabilidad. El relato, el audio y
  cualquier texto libre NUNCA pasan.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<!\d)(?:\+?57\s?)?(?:3\d{2}|60\d)[\s-]?\d{3}[\s-]?\d{4}(?!\d)")
ID = re.compile(r"(?<!\d)\d{1,3}(?:[.\s]?\d{3}){2,3}(?!\d)")
NAME = re.compile(r"\b((?i:me llamo|mi nombre es|soy))\s+([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+(?:\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+){0,3})")


def scrub(text: str) -> str:
    text = EMAIL.sub("[correo]", text or "")
    text = PHONE.sub("[teléfono]", text)
    text = ID.sub("[número]", text)
    return NAME.sub(lambda m: f"{m.group(1)} [nombre]", text)


def scrub_keeping(text: str, official: str) -> str:
    """Como scrub, pero deja los correos y números que vienen de `official` (la tarjeta: sedes, centros de
    conciliación y líneas oficiales son datos públicos, no de la persona)."""
    digits = re.sub(r"\D", "", official)
    low = official.lower()

    def keep_or(label: str, is_official):
        return lambda m: m.group(0) if is_official(m.group(0)) else label

    text = EMAIL.sub(keep_or("[correo]", lambda v: v.rstrip(".,;:").lower() in low), text or "")
    text = PHONE.sub(keep_or("[teléfono]", lambda v: re.sub(r"\D", "", v) in digits), text)
    text = ID.sub(keep_or("[número]", lambda v: re.sub(r"\D", "", v) in digits), text)
    return NAME.sub(lambda m: f"{m.group(1)} [nombre]", text)


def hash_session(token: str | None) -> str:
    return hashlib.sha256((token or "anon").encode()).hexdigest()[:16]


ALLOWED_FIELDS = {
    "ts", "session_hash", "channel", "mode", "llm_provider", "triage_triggered", "triage_reasons",
    "submateria_id", "rama", "certeza", "primary_doors", "referred", "clarify_count", "has_location",
    "codigo_dane", "has_office", "rules_applied", "verify_dropped", "error_code", "latency_ms",
    "rules_version", "jev_fit", "procedures_count", "tipo", "foto",
    "via", "tokens", "calls", "cost_usd", "conciliacion", "canales", "resultado",
    # métricas ciudadanas (app/observability/campos.py): solo códigos y banderas, nunca texto de la persona
    "other_doors", "materia", "departamento", "ubicacion", "canal", "primer_nivel", "croma", "proteccion", "etapa",
    "contraparte_rol", "acciones", "llm_calls", "calls_ms", "calls_err",
}


def safe_event(event: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in event.items() if k in ALLOWED_FIELDS}
