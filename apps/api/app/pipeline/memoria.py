"""Lo poco que el asistente recuerda de una sesión: si ya saludó y si ya dijo el aviso de que no es un abogado.

Solo banderas (nada del relato), con la llave anónima de la sesión (hash) y la misma vida de la sesión (2 h).
Con Redis se comparte entre instancias; sin Redis, en memoria del proceso.
"""
from __future__ import annotations

import time

from app.integrations.redis_store import get_redis
from app.observability.anonymize import hash_session

TTL_S = 2 * 3600
_ANON = hash_session(None)  # sin sesión no hay memoria: cada turno es el primero
_MEM: dict[str, tuple[float, dict]] = {}


def _llave(sesion: str) -> str:
    return f"memoria:{sesion}"


async def leer(sesion: str | None) -> dict:
    if not sesion or sesion == _ANON:
        return {}
    if (r := get_redis()) and (hit := await r.get_json(_llave(sesion))) is not None:
        return hit
    vence, datos = _MEM.get(sesion, (0.0, {}))
    return dict(datos) if vence > time.monotonic() else {}


async def marcar(sesion: str | None, **banderas: bool) -> None:
    if not sesion or sesion == _ANON:
        return
    datos = {**await leer(sesion), **banderas}
    if r := get_redis():
        await r.set_json(_llave(sesion), datos, TTL_S)
    if len(_MEM) > 20_000:
        _MEM.clear()
    _MEM[sesion] = (time.monotonic() + TTL_S, datos)
