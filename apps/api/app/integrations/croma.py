"""Croma: trámites oficiales del registro nacional SUIT, para temas que la taxonomía no cubre.

La búsqueda lleva 2 a 4 palabras genéricas, nunca el relato. Se guarda 24 h en Redis: cada llamada
gasta créditos y el endpoint tiene un límite diario. Solo se aceptan enlaces https de gov.co.
"""
from __future__ import annotations

import logging
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel

from app.config import get_settings
from app.observability import usage
from app.integrations.redis_store import digest, get_redis

log = logging.getLogger(__name__)
BASE = "https://api.croma.run"
TTL_S = 24 * 3600


class Procedure(BaseModel):
    id: str
    nombre: str
    entidad: str
    proposito: str = ""
    orden: str = ""
    estado: str = ""
    url: str


def is_official(url: str | None) -> bool:
    u = urlsplit(url or "")
    host = (u.hostname or "").lower()
    return u.scheme == "https" and (host == "gov.co" or host.endswith(".gov.co"))


async def search_procedures(query: str, limit: int = 6) -> list[Procedure]:
    s = get_settings()
    query = " ".join(query.split()[:6])
    if not s.croma_api_key or not query:
        return []
    cache, key = get_redis(), f"croma:suit2:{digest(query.lower(), limit)}"
    if cache and (hit := await cache.get_json(key)) is not None:
        return [Procedure(**p) for p in hit]
    try:
        async with httpx.AsyncClient(timeout=s.croma_timeout_s) as client:
            r = await client.post(f"{BASE}/co/suit/procedures-search/v1",
                                  json={"query": query, "order": "national", "per_page": limit},
                                  headers={"Authorization": f"Bearer {s.croma_api_key}"})
            r.raise_for_status()
            rows = r.json()["data"]["results"]
        found = [
            Procedure(id=str(x["id"]), nombre=x["name"].strip(), entidad=(x.get("entity_name") or "").strip(),
                      proposito=(x.get("purpose") or "").strip()[:500], url=x["official_url"],
                      orden=x.get("entity_order") or "", estado=x.get("state") or "")
            for x in rows if is_official(x.get("official_url")) and x.get("name")
        ]
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        log.warning("Croma no disponible: %s", type(exc).__name__)
        usage.fallback("croma")
        return []
    usage.ok("croma")
    if cache:
        await cache.set_json(key, [p.model_dump() for p in found], TTL_S)
    return found
