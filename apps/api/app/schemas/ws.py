"""Mensajes del protocolo WebSocket /v1/ws (ver docs/ws-protocol.md).

Los eventos SSE de /v1/chat/stream usan exactamente los mismos mensajes servidor -> cliente.
"""
from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, TypeAdapter

from app.schemas.models import RouteCard


# ---------------------------------------------------------------- Cliente -> servidor
class StartSession(BaseModel):
    type: Literal["start_session"]
    session_token: str | None = None
    mode: Literal["text", "voice"] = "text"


class TextMsg(BaseModel):
    type: Literal["text"]
    text: str = Field(min_length=1, max_length=4000)


class AudioChunk(BaseModel):
    type: Literal["audio_chunk"]
    data: str = Field(description="Audio en base64", max_length=512_000)
    seq: int = Field(ge=0)


class AudioEnd(BaseModel):
    type: Literal["audio_end"]


class LocationMsg(BaseModel):
    type: Literal["location"]
    lat: float | None = Field(default=None, ge=-5, le=14)
    lon: float | None = Field(default=None, ge=-82, le=-66)
    codigo_dane: str | None = Field(default=None, pattern=r"^\d{5}$")


ClientMessage = Annotated[
    Union[StartSession, TextMsg, AudioChunk, AudioEnd, LocationMsg], Field(discriminator="type")
]
client_message_adapter: TypeAdapter[ClientMessage] = TypeAdapter(ClientMessage)


# ---------------------------------------------------------------- Servidor -> cliente
class SessionMsg(BaseModel):
    type: Literal["session"] = "session"
    session_token: str


class TranscriptPartial(BaseModel):
    type: Literal["transcript_partial"] = "transcript_partial"
    text: str


class TranscriptFinal(BaseModel):
    type: Literal["transcript_final"] = "transcript_final"
    text: str


class ClarifyingQuestion(BaseModel):
    type: Literal["clarifying_question"] = "clarifying_question"
    questions: list[str] = Field(max_length=3)


class TokenMsg(BaseModel):
    type: Literal["token"] = "token"
    text: str


class RouteCardMsg(BaseModel):
    type: Literal["route_card"] = "route_card"
    card: RouteCard


class ErrorMsg(BaseModel):
    type: Literal["error"] = "error"
    code: str
    message: str
    fallback: Literal["guided_mode"] | None = None


class DoneMsg(BaseModel):
    type: Literal["done"] = "done"


ServerMessage = Annotated[
    Union[SessionMsg, TranscriptPartial, TranscriptFinal, ClarifyingQuestion, TokenMsg, RouteCardMsg, ErrorMsg, DoneMsg],
    Field(discriminator="type"),
]

LLM_FAILURE_MESSAGE = (
    "No pudimos procesar tu relato en este momento. "
    "Puedes usar el modo guiado: elige tu tema paso a paso y te mostramos a qué puerta tocar."
)
