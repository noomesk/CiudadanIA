"""Esqueleto para un proveedor STT real en streaming (p. ej. un servicio con WebSocket).

Para implementarlo:
1. Abrir la conexión con el proveedor usando STT_API_KEY (idioma es-CO).
2. Reenviar cada trozo de `chunks` tal como llega (sin escribir a disco).
3. Traducir los mensajes del proveedor a TranscriptEvent(text, is_final).
4. Cerrar la conexión al terminar `chunks`.
"""
from __future__ import annotations

from collections.abc import AsyncIterator

from app.config import get_settings
from app.voice.stt_base import SttProvider, TranscriptEvent


class ExampleRealStt(SttProvider):
    name = "example_real"

    def __init__(self) -> None:
        self.api_key = get_settings().stt_api_key
        if not self.api_key:
            raise RuntimeError("Falta STT_API_KEY para el proveedor real")

    async def transcribe_stream(self, chunks: AsyncIterator[bytes]) -> AsyncIterator[TranscriptEvent]:
        raise NotImplementedError("Proveedor STT real pendiente: usar STT_PROVIDER=mock o Web Speech en el front")
        yield  # pragma: no cover  (convierte la función en generador)
