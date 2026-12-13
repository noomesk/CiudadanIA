"""Redis (Upstash): sesiones, límite de peticiones y caché de respuestas externas.

Si Redis falla, cada llamada devuelve None y quien llama sigue con su respaldo en memoria.
Tras un fallo no se reintenta durante 30 s, para no sumar esperas a cada consulta.
Nunca se guarda el relato: las llaves llevan hash y los valores son datos públicos o contadores.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from collections.abc import Awaitable, Callable
from functools import lru_cache
from typing import Any

import redis.asyncio as aioredis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from redis.exceptions import RedisError

from app.config import get_settings
from app.observability import usage

log = logging.getLogger(__name__)
PAUSE_S = 30


def digest(*parts: Any) -> str:
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:32]


class RedisStore:
    def __init__(self, client: aioredis.Redis) -> None:
        self.client = client
        self._down_until = 0.0

    async def call(self, fn: Callable[[aioredis.Redis], Awaitable[Any]]) -> Any:
        """Ejecuta `fn(cliente)`. Devuelve None si Redis no responde."""
        if time.monotonic() < self._down_until:
            usage.fallback("redis")
            return None
        try:
            result = await fn(self.client)
        except (RedisError, OSError, TimeoutError) as exc:
            self._down_until = time.monotonic() + PAUSE_S
            log.warning("Redis no disponible, se usa memoria: %s", type(exc).__name__)
            usage.fallback("redis")
            return None
        usage.ok("redis")
        return result

    async def get_json(self, key: str) -> Any:
        raw = await self.call(lambda r: r.get(key))
        return json.loads(raw) if raw else None

    async def set_json(self, key: str, value: Any, ttl_s: int) -> None:
        await self.call(lambda r: r.set(key, json.dumps(value, ensure_ascii=False), ex=ttl_s))


@lru_cache
def get_redis() -> RedisStore | None:
    url = get_settings().redis_url
    if not url:
        return None
    return RedisStore(aioredis.from_url(url, decode_responses=True, socket_timeout=2, socket_connect_timeout=3,
                                        health_check_interval=30, retry=Retry(NoBackoff(), 1)))
