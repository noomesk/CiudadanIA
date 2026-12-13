"""Jev (TypeSafe AI): responde preguntas de sí o no con una probabilidad.

Aporta juicios, no decisiones: la puerta la sigue eligiendo el motor de reglas.
Si falla devuelve None; un fallo nunca se toma como un "no".
Solo recibe hechos sin datos personales (paso de extracción), nunca el relato.
"""
from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config import get_settings
from app.integrations.redis_store import digest, get_redis
from app.observability import meter, usage

log = logging.getLogger(__name__)
TTL_S = 3600
MODEL = "jev-latest"


def question(ask: str, yes: str, no: str) -> dict[str, Any]:
    return {"type": "noul", "instructions": ask, "criteria": {"true": yes, "false": no}}


async def ask(state: dict[str, Any], questions: dict[str, dict[str, Any]]) -> dict[str, float] | None:
    s = get_settings()
    if not s.typesafe_api_key or not questions:
        return None
    body = {"model": MODEL, "state": state, "questions": questions}
    cache, key = get_redis(), f"jev:{digest(body)}"
    if cache and (hit := await cache.get_json(key)):
        return hit
    try:
        async with httpx.AsyncClient(timeout=s.jev_timeout_s) as client:
            r = await client.post(f"{s.typesafe_url.rstrip('/')}/v1/systemone", json=body,
                                  headers={"Authorization": f"Bearer {s.typesafe_api_key}"})
            r.raise_for_status()
            answers = {k: float(v["noul"]) for k, v in r.json()["answers"].items()}
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        log.warning("Jev no disponible: %s", type(exc).__name__)
        usage.fallback("jev")
        return None
    usage.ok("jev")
    meter.call("jev")
    if cache:
        await cache.set_json(key, answers, TTL_S)
    return answers
