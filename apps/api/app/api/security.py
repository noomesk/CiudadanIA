"""Sesiones anónimas, límite de peticiones y validación de origen.

Con REDIS_URL viven en Redis (varias réplicas, sobreviven a un reinicio). Si Redis falla, se sigue en memoria.
"""
from __future__ import annotations

import secrets
import time
from collections import deque

from app.config import get_settings
from app.integrations.redis_store import digest, get_redis

SESSION_TTL_S = 2 * 3600


class MemorySessions:
    """Tokens de sesión anónimos en memoria (no ligados a ninguna identidad)."""

    def __init__(self, max_sessions: int = 10_000) -> None:
        self._hits: dict[str, deque[float]] = {}
        self.max_sessions = max_sessions

    def new(self) -> str:
        if len(self._hits) >= self.max_sessions:  # evita crecer sin límite
            self._hits.pop(next(iter(self._hits)))
        token = secrets.token_urlsafe(24)
        self._hits[token] = deque()
        return token

    def ensure(self, token: str | None) -> str:
        return token if token and token in self._hits else self.new()

    def allow(self, token: str, limit_per_min: int | None = None) -> bool:
        limit = limit_per_min or get_settings().rate_limit_per_min
        now = time.monotonic()
        q = self._hits.setdefault(token, deque())
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True


class Sessions:
    """Redis primero; memoria como respaldo. En Redis solo hay hashes del token."""

    def __init__(self) -> None:
        self.memory = MemorySessions()

    async def ensure(self, token: str | None) -> str:
        if store := get_redis():
            if token and await store.call(lambda r: r.expire(f"ses:{digest(token)}", SESSION_TTL_S)):
                return token
            fresh = secrets.token_urlsafe(24)
            if await store.call(lambda r: r.set(f"ses:{digest(fresh)}", 1, ex=SESSION_TTL_S)):
                return fresh
        return self.memory.ensure(token)

    async def allow(self, token: str) -> bool:
        if store := get_redis():
            key = f"rl:{digest(token)}:{int(time.time() // 60)}"

            async def count(r):
                async with r.pipeline(transaction=True) as p:
                    return (await p.incr(key).expire(key, 90).execute())[0]

            if (hits := await store.call(count)) is not None:
                return hits <= get_settings().rate_limit_per_min
        return self.memory.allow(token)


sessions = Sessions()


def origin_allowed(origin: str | None) -> bool:
    origins = get_settings().origins
    return "*" in origins or (origin is not None and origin in origins)


RATE_LIMIT_MESSAGE = "Recibimos muchas consultas seguidas. Espera un minuto e inténtalo de nuevo."
