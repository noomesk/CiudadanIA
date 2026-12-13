"""Middlewares de métricas (ASGI puro, sin tocar los endpoints).

- CorsPublico: CORS abierto (`*`) solo para GET /v1/publico/*. El resto de la API sigue con ALLOWED_ORIGINS.
- RegistroExplicar: registra un evento por cada POST /v1/explicar (resultado, tiempo, tokens y Croma), sin la pregunta
  ni la respuesta. Así el tablero cuenta `rehacer_ruta` sin cambiar app/api/explicar.py.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.observability import meter

PUBLICO = "/v1/publico/"
CORS_HEADERS = [(b"access-control-allow-origin", b"*"), (b"access-control-allow-methods", b"GET, OPTIONS"),
                (b"access-control-allow-headers", b"Content-Type"), (b"access-control-max-age", b"86400")]


class CorsPublico:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith(PUBLICO):
            await self.app(scope, receive, send)
            return
        if scope["method"] == "OPTIONS":
            await send({"type": "http.response.start", "status": 204, "headers": CORS_HEADERS})
            await send({"type": "http.response.body", "body": b""})
            return

        async def send_cors(msg: Message) -> None:
            if msg["type"] == "http.response.start":
                headers = [(k, v) for k, v in msg.get("headers", []) if not k.lower().startswith(b"access-control-")
                           and k.lower() != b"vary"]
                msg = {**msg, "headers": headers + CORS_HEADERS[:1]}
            await send(msg)

        await self.app(scope, receive, send_cors)


def _resultado(status: int, body: bytes) -> str:
    if status == 429:
        return "limite"
    if status >= 400:
        return f"error_{status}"
    try:
        data = json.loads(body)
    except ValueError:
        return "respuesta"
    if data.get("rehacer_ruta"):
        return "rehacer_ruta"
    if data.get("nuevo_caso"):
        return "nuevo_caso"
    if data.get("fuentes"):
        return "fuentes"
    return "respuesta"


class RegistroExplicar:
    RUTA = "/v1/explicar"
    MAX_BODY = 200_000

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] != self.RUTA or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return
        m, t0 = meter.start(), time.perf_counter()
        status, body = 500, bytearray()

        async def capture(msg: Message) -> None:
            nonlocal status
            if msg["type"] == "http.response.start":
                status = msg["status"]
            elif msg["type"] == "http.response.body" and len(body) < self.MAX_BODY:
                body.extend(msg.get("body", b""))
            await send(msg)

        try:
            await self.app(scope, receive, capture)
        finally:
            from app.pipeline import verify_log

            verify_log.log_event({
                "ts": datetime.now(timezone.utc).isoformat(), "channel": "http", "mode": "explicar",
                "resultado": _resultado(status, bytes(body)),
                "latency_ms": {"total": int((time.perf_counter() - t0) * 1000)}, **m.fields()})
