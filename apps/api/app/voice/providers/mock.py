"""STT simulado para tests y demo sin claves.

Interpreta cada trozo como texto UTF-8 (así los tests pueden "hablar" mandando texto en base64).
Si un trozo no es texto válido, usa una frase de ejemplo.
"""
from __future__ import annotations

from collections.abc import AsyncIterator

from app.voice.stt_base import SttProvider, TranscriptEvent

DEFAULT_PHRASE = "mi vecino pone música a todo volumen todas las noches"


class MockStt(SttProvider):
    name = "mock"

    async def transcribe_stream(self, chunks: AsyncIterator[bytes]) -> AsyncIterator[TranscriptEvent]:
        words: list[str] = []
        async for chunk in chunks:
            try:
                piece = chunk.decode("utf-8").strip()
            except UnicodeDecodeError:
                piece = ""
            if piece:
                words.append(piece)
                yield TranscriptEvent(text=" ".join(words), is_final=False)
        yield TranscriptEvent(text=" ".join(words) or DEFAULT_PHRASE, is_final=True)
