"""Mensajes de espera con audio ya generado (fase 3, punto 9).

Mientras la API busca (y sobre todo mientras Croma arma una respuesta nueva, 10 a 40 s), el asistente no se queda
callado: cuenta qué es la app, qué está revisando y que no es un abogado, una frase a la vez. Las frases son fijas,
así que su audio se genera una sola vez con la voz de la app (VoiceStudio, perfil co-neutro: no se cambia nada del
perfil, solo se pide el audio) y se sirve al instante desde GET /v1/voz/espera/{id}.

El audio se guarda en memoria y en disco (var/voz_espera/<llave>.<formato>); la llave incluye el texto, la voz y el
formato, así que si cambia la voz o la frase se vuelve a generar solo esa.
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from pathlib import Path

from app.config import REPO_ROOT, get_settings
from app.integrations import voicestudio
from app.schemas.ws import StatusMsg

log = logging.getLogger(__name__)
DIR = REPO_ROOT / "var" / "voz_espera"

# (id, etapa, texto). En tú y en afirmativo; la primera explica qué es la app e incluye el aviso.
FRASES: list[tuple[str, str, str]] = [
    ("e1", "recibido", "Hola. Soy un asistente que orienta: te digo a qué entidad ir, qué llevar y dónde queda. No soy un abogado."),
    ("e2", "buscando", "Estoy buscando tu caso en las rutas de justicia del Ministerio de Justicia."),
    ("e3", "consultando_fuentes", "Estoy revisando normas, sentencias y trámites en fuentes oficiales del Estado."),
    ("e4", "consultando_fuentes", "Todo lo que te muestre trae su fuente oficial, para que puedas confirmarlo."),
    ("e5", "procesando", "Al final vas a ver tu primera puerta, qué llevar y la sede más cercana."),
    ("e6", "procesando", "Sigo armando tu respuesta con lo que encontré. Ya casi."),
    ("e7", "consultando_fuentes", "Gracias por esperar. Estoy confirmando que cada dato venga de una fuente oficial."),
]
POR_ID = {i: (etapa, texto) for i, etapa, texto in FRASES}
_audio: dict[str, tuple[bytes, str]] = {}
_medidas: dict[str, int] = {}  # ms que tardó generar cada audio (para comparar con servirlo de la caché)


def _llave(texto: str) -> str:
    s = get_settings()
    return hashlib.sha256(f"{voicestudio.voz_para(None)}|{s.voz_formato}|{s.voz_semilla}|{texto}".encode()).hexdigest()[:20]


def _archivo(texto: str) -> Path:
    return DIR / f"{_llave(texto)}.{get_settings().voz_formato}"


def audio_url(frase_id: str) -> str | None:
    """La ruta del audio si ya está listo (o en disco); None si todavía no: el front lee el texto como siempre."""
    _, texto = POR_ID[frase_id]
    if frase_id in _audio or _archivo(texto).exists():
        return f"/v1/voz/espera/{frase_id}"
    return None


def mensaje(frase_id: str, paso: int | None = None, progreso: float | None = None) -> StatusMsg:
    etapa, texto = POR_ID[frase_id]
    return StatusMsg(stage=etapa, text=texto, audio_url=audio_url(frase_id), paso=paso, progreso=progreso)


def leer(frase_id: str) -> tuple[bytes, str] | None:
    """El audio de una frase, de memoria o de disco. None si no se ha generado."""
    if frase_id not in POR_ID:
        return None
    if hit := _audio.get(frase_id):
        return hit
    path = _archivo(POR_ID[frase_id][1])
    if path.exists():
        media = voicestudio.MEDIA[get_settings().voz_formato]
        _audio[frase_id] = (path.read_bytes(), media)
        return _audio[frase_id]
    return None


async def generar(frase_id: str) -> tuple[bytes, str] | None:
    """Genera (o lee) el audio de una frase. None si la voz no está disponible."""
    if hit := leer(frase_id):
        return hit
    texto = POR_ID[frase_id][1]
    t0 = time.perf_counter()
    try:
        audio, media = await voicestudio.sintetizar(texto)
    except voicestudio.VozNoDisponible as exc:
        log.info("Audio de espera %s sin generar: %s", frase_id, exc)
        return None
    _medidas[frase_id] = int((time.perf_counter() - t0) * 1000)
    _audio[frase_id] = (audio, media)
    try:
        DIR.mkdir(parents=True, exist_ok=True)
        _archivo(texto).write_bytes(audio)
    except OSError:
        pass
    return audio, media


async def precalentar() -> dict[str, bool]:
    """Genera en segundo plano los audios que falten (uno a la vez: la GPU del PC atiende un audio por vez)."""
    if not voicestudio.configurada():
        return {}
    out = {}
    for frase_id, _, _ in FRASES:
        out[frase_id] = await generar(frase_id) is not None
    return out


def precalentar_en_segundo_plano() -> asyncio.Task | None:
    if not voicestudio.configurada():
        return None
    return asyncio.create_task(precalentar())


def medidas() -> dict[str, int]:
    return dict(_medidas)
