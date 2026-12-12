"""Sesiones anónimas, límite de peticiones y validación de origen."""
from __future__ import annotations

import secrets
import time
from collections import deque

from app.config import get_settings


class SessionRegistry:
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


sessions = SessionRegistry()


def origin_allowed(origin: str | None) -> bool:
    origins = get_settings().origins
    return "*" in origins or (origin is not None and origin in origins)


RATE_LIMIT_MESSAGE = "Recibimos muchas consultas seguidas. Espera un minuto e inténtalo de nuevo."
