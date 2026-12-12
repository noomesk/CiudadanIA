"""Interfaz de transcripción de voz en streaming (STT_PROVIDER).

El audio nunca se guarda: se procesa en memoria y se descarta.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass


@dataclass
class TranscriptEvent:
    text: str
    is_final: bool


class SttProvider(ABC):
    """Recibe trozos de audio (bytes) y emite transcripciones parciales y una final."""

    name: str = "base"

    @abstractmethod
    def transcribe_stream(self, chunks: AsyncIterator[bytes]) -> AsyncIterator[TranscriptEvent]:
        ...


def get_stt() -> SttProvider:
    from app.config import get_settings

    provider = get_settings().stt_provider
    if provider == "example_real":
        from app.voice.providers.example_real import ExampleRealStt

        return ExampleRealStt()
    from app.voice.providers.mock import MockStt

    return MockStt()
