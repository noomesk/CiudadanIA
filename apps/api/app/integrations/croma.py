"""Croma: trámites oficiales del registro nacional SUIT, para temas que la taxonomía no cubre.

La búsqueda lleva 2 a 4 palabras genéricas, nunca el relato. Se guarda 24 h en Redis: cada llamada
gasta créditos y el endpoint tiene un límite diario. Solo se aceptan enlaces https de gov.co.
"""
from __future__ import annotations

import logging
import time
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel

from app.schemas.caso import Caso

from app.config import get_settings
from app.observability import meter, usage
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
    caso: Caso | None = None  # si viene de un caso enriquecido de la base (`caso:`)
    similitud: float | None = None  # si viene de la base: qué tan parecido es al problema (coseno, 0 a 1)


def is_official(url: str | None) -> bool:
    u = urlsplit(url or "")
    host = (u.hostname or "").lower()
    return u.scheme == "https" and (host == "gov.co" or host.endswith(".gov.co"))


async def _post(path: str, body: dict, key: str, timeout_s: float | None = None) -> list[dict] | None:
    """Llama un endpoint de búsqueda de Croma con caché de 24 h. None si Croma no responde."""
    s = get_settings()
    if not s.croma_api_key:
        return None
    cache = get_redis()
    if cache and (hit := await cache.get_json(key)) is not None:
        return hit
    t0 = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=timeout_s or s.croma_timeout_s) as client:
            r = await client.post(f"{BASE}{path}", json=body, headers={"Authorization": f"Bearer {s.croma_api_key}"})
            r.raise_for_status()
            rows = r.json()["data"]["results"]
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        log.warning("Croma no disponible (%s): %s", path, type(exc).__name__)
        usage.fallback("croma")
        meter.call(f"croma:{path}")  # la llamada fallida también gasta cupo
        meter.latency("croma", round((time.perf_counter() - t0) * 1000))
        return None
    usage.ok("croma")
    meter.call(f"croma:{path}")
    meter.latency("croma", round((time.perf_counter() - t0) * 1000))
    if cache:
        await cache.set_json(key, rows, TTL_S)
    return rows


def _short(query: str) -> str:
    return " ".join(query.split()[:6])


async def search_procedures(query: str, limit: int = 6, timeout_s: float | None = None) -> list[Procedure]:
    """Trámites del registro nacional (SUIT)."""
    query = _short(query)
    if not query:
        return []
    rows = await _post("/co/suit/procedures-search/v1", {"query": query, "order": "national", "per_page": limit},
                       f"croma:suit3:{digest(query.lower(), limit)}", timeout_s) or []
    return [
        Procedure(id=str(x["id"]), nombre=x["name"].strip(), entidad=(x.get("entity_name") or "").strip(),
                  proposito=(x.get("purpose") or "").strip()[:500], url=x["official_url"],
                  orden=x.get("entity_order") or "", estado=x.get("state") or "")
        for x in rows if is_official(x.get("official_url")) and x.get("name")
    ]


class Norm(BaseModel):
    id: str
    titulo: str
    entidad: str = ""
    asunto: str = ""
    url: str
    derogada: bool = False


class Page(BaseModel):
    id: str
    titulo: str
    entidad: str
    url: str


class Ruling(BaseModel):
    id: str
    corte: str
    url: str
    fecha: str = ""


def _repealed(x: dict) -> bool:
    """SIDN anota en «Derogatorias» la norma que la deroga ("Lo deroga")."""
    return any(r.get("section") == "Derogatorias" and "lo deroga" in (r.get("label") or "").lower()
               for r in x.get("related") or [])


async def search_norms(query: str, limit: int = 5, timeout_s: float | None = None) -> list[Norm]:
    """Normas de la biblioteca de la Rama Judicial (SIDN), con su estado de derogatoria."""
    query = _short(query)
    rows = await _post("/co/sidn/norms-search/v1", {"query": query, "per_page": limit},
                       f"croma:sidn:{digest(query.lower(), limit)}", timeout_s) if query else None
    out = []
    for x in rows or []:
        url = x.get("source_document_url") if is_official(x.get("source_document_url")) else x.get("official_url")
        if x.get("title") and is_official(url):
            out.append(Norm(id=str(x["id"]), titulo=x["title"].strip(), entidad=(x.get("entity") or "").strip(),
                            asunto=(x.get("subject") or "").strip()[:400], url=url, derogada=_repealed(x)))
    return out


async def search_pages(query: str, limit: int = 5, timeout_s: float | None = None) -> list[Page]:
    """Páginas de trámites y servicios en los sitios oficiales de las entidades."""
    query = _short(query)
    rows = await _post("/co/gov-pages/search/v1", {"query": query, "per_page": limit},
                       f"croma:pages:{digest(query.lower(), limit)}", timeout_s) if query else None
    return [Page(id=str(x["id"]), titulo=(x.get("title") or "").strip(), entidad=(x.get("entity") or "").strip(),
                 url=x["url"]) for x in rows or [] if is_official(x.get("url")) and x.get("entity")]


async def search_rulings(query: str, limit: int = 3, timeout_s: float | None = None) -> list[Ruling]:
    """Sentencias de la Corte Constitucional: respaldo de la ruta, nunca la puerta."""
    query = _short(query)
    rows = await _post("/co/corte-constitucional/rulings-search/v1", {"query": query, "per_page": limit},
                       f"croma:cc:{digest(query.lower(), limit)}", timeout_s) if query else None
    return [Ruling(id=str(x.get("number") or x["id"]), corte="Corte Constitucional", url=x["official_url"],
                   fecha=x.get("ruling_date") or "") for x in rows or [] if is_official(x.get("official_url"))]
