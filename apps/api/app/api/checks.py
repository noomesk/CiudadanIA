"""Verificación real de cada servicio externo: una llamada mínima a cada uno, con su latencia.

`/health` solo dice qué está configurado; esto dice si de verdad responde.
Nunca devuelve llaves, URLs con credenciales ni el texto de los errores (podría traerlas).
"""
from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Literal

import httpx
from pydantic import BaseModel

from app.config import get_settings
from app.integrations import croma, jev
from app.integrations.redis_store import get_redis

Status = Literal["ok", "error", "off"]


class Check(BaseModel):
    status: Status
    ms: int | None = None
    detail: str = ""


class DeepHealth(BaseModel):
    status: Literal["ok", "degraded"]
    checks: dict[str, Check]


TIMEOUT_S = 10.0
CACHE_S = 60.0  # evita que alguien gaste las cuotas llamando seguido
_cache: tuple[float, DeepHealth] | None = None


async def _timed(fn: Callable[[], Awaitable[str]], timeout_s: float = TIMEOUT_S) -> Check:
    t = time.perf_counter()
    try:
        detail = await asyncio.wait_for(fn(), timeout_s)
        return Check(status="ok", ms=round((time.perf_counter() - t) * 1000), detail=detail)
    except Exception as exc:  # noqa: BLE001 - se informa el tipo, nunca el mensaje
        return Check(status="error", ms=round((time.perf_counter() - t) * 1000), detail=type(exc).__name__)


async def _redis() -> str:
    store = get_redis()
    pong = await store.client.ping()
    if not pong:
        raise ConnectionError("sin respuesta")
    return "ping"


async def _postgres() -> str:
    from app.db.postgres import get_pool

    def q() -> str:
        with get_pool().connection() as conn:
            docs = conn.execute("select count(*) as n from documentos").fetchone()["n"]
            cases = conn.execute("select count(*) as n from casos_verificados").fetchone()["n"]
        return f"{docs} documentos, {cases} casos verificados"
    return await asyncio.to_thread(q)


async def _voyage() -> str:
    from app.rag.embeddings import VoyageEmbeddings

    vec = await asyncio.to_thread(VoyageEmbeddings().embed, ["arriendo"], "query", TIMEOUT_S)
    return f"{len(vec[0])} dimensiones"


async def _anthropic() -> str:
    import anthropic

    s = get_settings()
    kwargs = {"api_key": s.anthropic_api_key} if s.anthropic_api_key else {}
    client = anthropic.AsyncAnthropic(timeout=TIMEOUT_S, max_retries=0, **kwargs)
    for model in (s.model_fast, s.model_smart):  # sin gastar tokens
        await client.models.retrieve(model)
    return f"{s.model_fast}, {s.model_smart}"


async def _jev() -> str:
    answers = await jev.ask({"hechos": ["prueba de conexión"]},
                            {"ping": jev.question("¿Es una prueba?", "Sí.", "No.")})
    if answers is None:
        raise ConnectionError("sin respuesta")
    return "responde"


async def _croma() -> str:
    found = await croma.search_procedures("registro sanitario alimentos", limit=1)
    if not found:
        raise ConnectionError("sin resultados")
    return "SUIT responde"


async def _clickhouse() -> str:
    s = get_settings()
    async with httpx.AsyncClient(timeout=40) as client:
        r = await client.post(s.clickhouse_url, params={"query": "SELECT count() FROM ciudadania_events"},
                              auth=(s.clickhouse_user, s.clickhouse_password))
        r.raise_for_status()
    return f"{r.text.strip()} eventos"


def _plan() -> dict[str, Callable[[], Awaitable[str]] | None]:
    s = get_settings()
    return {
        "redis": _redis if get_redis() else None,
        "postgres": _postgres if s.db_backend == "postgres" and s.database_url else None,
        "voyage": _voyage if s.embeddings_provider == "voyage" and s.voyage_api_key else None,
        "anthropic": _anthropic if s.effective_llm_provider == "anthropic" else None,
        "jev": _jev if s.typesafe_api_key else None,
        "croma": _croma if s.croma_api_key else None,
        "clickhouse": _clickhouse if s.observability_backend == "clickhouse" and s.clickhouse_url else None,
    }


async def run_all(use_cache: bool = True) -> DeepHealth:
    global _cache
    if use_cache and _cache and time.monotonic() - _cache[0] < CACHE_S:
        return _cache[1]
    plan = _plan()
    # ClickHouse Cloud se duerme sin uso y tarda en despertar
    results = await asyncio.gather(*(_timed(fn, 40 if name == "clickhouse" else TIMEOUT_S) if fn else _off()
                                     for name, fn in plan.items()))
    checks = dict(zip(plan, results))
    report = DeepHealth(status="ok" if all(c.status != "error" for c in checks.values()) else "degraded",
                        checks=checks)
    _cache = (time.monotonic(), report)
    return report


async def _off() -> Check:
    return Check(status="off", detail="sin configurar: se usa la alternativa local")
