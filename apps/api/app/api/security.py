"""Sesiones anónimas, límite de peticiones y validación de origen.

Con REDIS_URL viven en Redis (varias réplicas, sobreviven a un reinicio). Si Redis falla, se sigue en memoria.
"""
from __future__ import annotations

import secrets
import time
from collections import deque

from starlette.requests import HTTPConnection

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

    def forget(self, token: str) -> None:
        self._hits.pop(token, None)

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

    async def delete(self, token: str) -> None:
        if store := get_redis():
            await store.call(lambda r: r.delete(f"ses:{digest(token)}"))
        self.memory.forget(token)

    async def allow(self, token: str, ip: str | None = None) -> bool:
        s = get_settings()
        if ip and not await self._under(f"ip:{ip}", s.rate_limit_ip_per_min):
            return False
        return await self._under(token, s.rate_limit_per_min)

    async def under(self, who: str, limit: int) -> bool:
        """Cuenta una petición de `who` y dice si sigue bajo `limit` por minuto (para límites aparte, p. ej. la voz)."""
        return await self._under(who, limit)

    async def _under(self, who: str, limit: int) -> bool:
        if store := get_redis():
            key = f"rl:{digest(who)}:{int(time.time() // 60)}"

            async def count(r):
                async with r.pipeline(transaction=True) as p:
                    return (await p.incr(key).expire(key, 90).execute())[0]

            if (hits := await store.call(count)) is not None:
                return hits <= limit
        return self.memory.allow(who, limit)


sessions = Sessions()


def client_ip(conn: HTTPConnection) -> str | None:
    """La IP solo se usa con hash, para el límite de peticiones."""
    if get_settings().trust_proxy and (fwd := conn.headers.get("x-forwarded-for")):
        return fwd.split(",")[0].strip()
    return conn.client.host if conn.client else None


def origin_allowed(origin: str | None) -> bool:
    origins = get_settings().origins
    return "*" in origins or (origin is not None and origin in origins)


RATE_LIMIT_MESSAGE = "Recibimos muchas consultas seguidas. Espera un minuto e inténtalo de nuevo."
