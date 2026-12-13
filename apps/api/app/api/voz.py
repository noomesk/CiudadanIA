"""POST /v1/voz · lee en voz alta el texto de una respuesta (VoiceStudio en el PC del equipo).

GET /v1/voz/estado dice si está disponible, para que el front muestre o no el botón "Escuchar".
La voz es opcional: si el PC está apagado, la app sigue igual (el front puede usar la voz del navegador).
"""
from __future__ import annotations

import time
from datetime import datetime, timezone

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, field_validator

from app.api.security import client_ip, sessions
from app.config import get_settings
from app.integrations import voicestudio
from app.observability import meter
from app.observability.anonymize import hash_session
from app.pipeline import verify_log
from app.utils.habla import Habla

router = APIRouter(prefix="/v1", tags=["voz"])
NO_DISPONIBLE = "La lectura en voz alta no está disponible en este momento."
MUCHAS = "Pediste muchos audios seguidos. Espera un minuto e inténtalo de nuevo."


class VozRequest(BaseModel):
    texto: str = Field(min_length=1, description="Texto de la respuesta que se va a leer (no el relato de la persona)")
    session_token: str | None = Field(default=None, max_length=200, description="El de la sesión del chat, si hay")
    habla: Habla | None = Field(default=None, description="La `habla` del último `route_card`: elige la voz colombiana "
                                "de esa región. Sin ella, o sin voz para esa región, se usa la neutra")

    @field_validator("texto")
    @classmethod
    def _largo(cls, v: str) -> str:
        v = v.strip()
        limite = get_settings().voz_max_caracteres
        if not v:
            raise ValueError("Falta el texto")
        if len(v) > limite:
            raise ValueError(f"El texto pasa de {limite} caracteres: pártalo en trozos")
        return v


class VozEstado(BaseModel):
    disponible: bool
    ms: int | None = None
    max_caracteres: int
    formato: str
    regiones: list[str] = Field(default_factory=list, description="Regiones (`habla`) con voz propia; las demás usan "
                                "la neutra")


@router.post(
    "/voz",
    response_class=Response,
    responses={200: {"content": {"audio/mpeg": {}}, "description": "Audio de la respuesta"},
               429: {"description": "Demasiados audios seguidos"},
               503: {"description": "La voz no está disponible (PC apagado o sin configurar)"}},
)
async def voz(req: VozRequest, request: Request) -> Response:
    s = get_settings()
    m, t0 = meter.start(), time.perf_counter()  # métricas de voz para /monitor (sin el texto)

    def registrar(resultado: str) -> None:
        verify_log.log_event({
            "ts": datetime.now(timezone.utc).isoformat(), "channel": "http", "mode": "voz", "resultado": resultado,
            "session_hash": hash_session(req.session_token) if req.session_token else "",
            "latency_ms": {"total": int((time.perf_counter() - t0) * 1000)}})

    quien = f"voz:{client_ip(request) or req.session_token or 'anon'}"  # por IP: cambiar de sesión no lo salta
    if not await sessions.under(quien, s.voz_por_minuto) or not await sessions.under("voz:global", s.voz_global_por_minuto):
        registrar("limite")
        return JSONResponse({"detail": MUCHAS}, status_code=429)
    try:
        audio, media = await voicestudio.sintetizar(req.texto, req.habla)
    except voicestudio.VozNoDisponible:
        registrar("no_configurada" if not voicestudio.configurada() else "no_disponible")
        return JSONResponse({"detail": NO_DISPONIBLE}, status_code=503)
    registrar("cache" if m.calls.get("voicestudio:cache") else "generado")
    return Response(content=audio, media_type=media, headers={"Cache-Control": "no-store"})


@router.get("/voz/estado", response_model=VozEstado)
async def voz_estado() -> VozEstado:
    """Si la lectura en voz alta está disponible ahora (consulta guardada 30 s). Nunca devuelve la URL."""
    ok, ms = await voicestudio.estado()
    s = get_settings()
    return VozEstado(disponible=ok, ms=ms, max_caracteres=s.voz_max_caracteres, formato=s.voz_formato,
                     regiones=voicestudio.regiones())


class FraseEspera(BaseModel):
    id: str
    etapa: str
    texto: str
    audio_url: str | None = Field(description="null mientras el audio no esté generado")


@router.get("/voz/espera", response_model=list[FraseEspera])
async def frases_espera() -> list[FraseEspera]:
    """Desde 1.11.0: los mensajes de espera y su audio ya generado (para precargarlos al abrir la app)."""
    from app.pipeline import espera
    return [FraseEspera(id=i, etapa=e, texto=t, audio_url=espera.audio_url(i)) for i, e, t in espera.FRASES]


@router.get("/voz/espera/{frase_id}", response_class=Response,
            responses={200: {"content": {"audio/mpeg": {}}, "description": "Audio ya generado del mensaje de espera"},
                       404: {"description": "Esa frase no existe o su audio aún no está listo"}})
async def audio_espera(frase_id: str) -> Response:
    """Desde 1.11.0: audio de un mensaje de espera (`status.audio_url`). Se sirve de la caché: suena al instante."""
    from app.pipeline import espera
    if not (hit := espera.leer(frase_id)):
        return JSONResponse({"detail": "Ese audio no está listo."}, status_code=404)
    audio, media = hit
    return Response(content=audio, media_type=media, headers={"Cache-Control": "public, max-age=86400"})
