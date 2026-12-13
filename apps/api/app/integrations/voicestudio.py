"""VoiceStudio (OmniVoice) en el PC del equipo: texto -> audio con su API compatible con OpenAI.

El PC publica VoiceStudio por un túnel (scripts/voz_pc). La API nunca manda audio de la persona: solo el texto de
la respuesta que se va a leer. Los errores se informan por tipo, nunca con la URL ni la llave.
"""
from __future__ import annotations

import asyncio
import base64
import re
import time

import httpx

from app.config import get_settings
from app.integrations.redis_store import digest, get_redis
from app.observability import meter

MEDIA = {"mp3": "audio/mpeg", "opus": "audio/ogg", "aac": "audio/aac", "wav": "audio/wav"}
ESTADO_CACHE_S = 30.0
AUDIO_TTL_S = 3600   # frases que se repiten ("Aquí sigo con tu caso", la intro de una ruta): sin volver a la GPU
AUDIO_MAX_BYTES = 600_000
REINTENTOS_S = (1.0, 2.0, 3.0, None)  # esperas entre intentos cuando la GPU está ocupada (429)
_estado: tuple[float, bool, int | None] | None = None


class VozNoDisponible(Exception):
    """El PC está apagado, el túnel caído o VoiceStudio respondió con error."""


def configurada() -> bool:
    s = get_settings()
    return bool(s.voz_url and s.voz_api_key)


def _headers() -> dict[str, str]:
    # ngrok gratuito muestra una página de aviso a los navegadores; este encabezado la salta.
    return {"Authorization": f"Bearer {get_settings().voz_api_key}", "ngrok-skip-browser-warning": "1"}


def voz_para(habla: str | None) -> str:
    """Perfil de VoiceStudio para la región (VOZ_VOCES); si no hay, la voz "neutro" y luego VOZ_VOZ."""
    s = get_settings()
    return s.voz_voces.get(habla or "neutro") or s.voz_voces.get("neutro") or s.voz_voz


def regiones() -> list[str]:
    """Regiones con voz propia configurada (solo los nombres de `habla`, nunca los perfiles)."""
    return sorted(h for h, perfil in get_settings().voz_voces.items() if perfil)


def para_voz(texto: str) -> str:
    """En voz se dice "opciones" en lugar de "puertas" (mismo género: "la opción"); en pantalla no cambia."""
    def igual(m: re.Match, nueva: str) -> str:
        return nueva.capitalize() if m.group(0)[0].isupper() else nueva
    texto = re.sub(r"\bpuertas\b", lambda m: igual(m, "opciones"), texto, flags=re.IGNORECASE)
    return re.sub(r"\bpuerta\b", lambda m: igual(m, "opción"), texto, flags=re.IGNORECASE)


def cuerpo(texto: str, habla: str | None = None) -> dict:
    s = get_settings()
    body = {"model": s.voz_modelo, "input": para_voz(texto), "voice": voz_para(habla), "response_format": s.voz_formato,
            "speed": s.voz_velocidad, "language": s.voz_idioma}
    if s.voz_semilla is not None:
        body["seed"] = s.voz_semilla
    if s.voz_instrucciones:
        body["instructions"] = s.voz_instrucciones
    return body


async def sintetizar(texto: str, habla: str | None = None) -> tuple[bytes, str]:
    """(audio, tipo MIME). Lanza VozNoDisponible si no se pudo."""
    s = get_settings()
    if not configurada():
        raise VozNoDisponible("sin configurar")
    body = cuerpo(texto, habla)
    cache, key = get_redis(), f"voz:{digest(body)}"
    if cache and (hit := await cache.get_json(key)):
        meter.call("voicestudio:cache")  # sin volver a la GPU (tablero /monitor)
        return base64.b64decode(hit), MEDIA[s.voz_formato]
    try:
        async with httpx.AsyncClient(timeout=s.voz_timeout_s) as client:
            # La GPU del PC genera un audio a la vez y deja uno en espera; con más, VoiceStudio responde 429
            # ("no se empezó nada, reintente en ~5 s"). Se reintenta en vez de fallar.
            for espera in REINTENTOS_S:
                r = await client.post(f"{s.voz_url.rstrip('/')}/v1/audio/speech", json=body, headers=_headers())
                if r.status_code != 429 or espera is None:
                    break
                await asyncio.sleep(espera)
    except httpx.HTTPError as exc:
        raise VozNoDisponible(type(exc).__name__) from None
    if r.status_code != 200 or not r.content:
        raise VozNoDisponible(f"HTTP {r.status_code}")
    meter.call("voicestudio")
    if cache and len(r.content) <= AUDIO_MAX_BYTES:
        await cache.set_json(key, base64.b64encode(r.content).decode(), AUDIO_TTL_S)
    return r.content, MEDIA[s.voz_formato]


async def estado() -> tuple[bool, int | None]:
    """(disponible, ms). Consulta liviana (/system/info, sin generar audio), guardada 30 s."""
    global _estado
    if not configurada():
        return False, None
    if _estado and time.monotonic() - _estado[0] < ESTADO_CACHE_S:
        return _estado[1], _estado[2]
    t = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r = await client.get(f"{get_settings().voz_url.rstrip('/')}/system/info", headers=_headers())
        ok = r.status_code == 200
    except httpx.HTTPError:
        ok = False
    ms = round((time.perf_counter() - t) * 1000)
    _estado = (time.monotonic(), ok, ms)
    return ok, ms
