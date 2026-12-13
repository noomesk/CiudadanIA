"""Anonimización (Ley 1581 de 2012: sin datos personales reales).

- scrub: reemplaza correos, teléfonos, cédulas y nombres presentados ("me llamo ...") en texto libre.
- safe_event: lista blanca de campos permitidos en observabilidad. El relato, el audio y
  cualquier texto libre NUNCA pasan.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"(?<!\d)(?:\+?57\s?)?(?:3\d{2}|60\d)[\s-]?\d{3}[\s-]?\d{4}(?!\d)")
_ID = re.compile(r"(?<!\d)\d{1,3}(?:[.\s]?\d{3}){2,3}(?!\d)")
_NAME = re.compile(r"\b((?i:me llamo|mi nombre es|soy))\s+([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+(?:\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+){0,3})")


def scrub(text: str) -> str:
    text = _EMAIL.sub("[correo]", text or "")
    text = _PHONE.sub("[teléfono]", text)
    text = _ID.sub("[número]", text)
    return _NAME.sub(lambda m: f"{m.group(1)} [nombre]", text)


def hash_session(token: str | None) -> str:
    return hashlib.sha256((token or "anon").encode()).hexdigest()[:16]


ALLOWED_FIELDS = {
    "ts", "session_hash", "channel", "mode", "llm_provider", "triage_triggered", "triage_reasons",
    "submateria_id", "rama", "certeza", "primary_doors", "referred", "clarify_count", "has_location",
    "codigo_dane", "has_office", "rules_applied", "verify_dropped", "error_code", "latency_ms",
    "rules_version", "jev_fit", "procedures_count", "tipo", "foto",
    "via", "tokens", "calls", "cost_usd", "conciliacion", "canales", "resultado",
}


def safe_event(event: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in event.items() if k in ALLOWED_FIELDS}
