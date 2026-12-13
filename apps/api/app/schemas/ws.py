"""Mensajes del protocolo WebSocket /v1/ws (ver docs/ws-protocol.md).

Los eventos SSE de /v1/chat/stream usan exactamente los mismos mensajes servidor -> cliente.
"""
from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, TypeAdapter, model_validator

from app.schemas.models import Photo, RouteCard, Via


# ---------------------------------------------------------------- Cliente -> servidor
class StartSession(BaseModel):
    type: Literal["start_session"]
    session_token: str | None = None
    mode: Literal["text", "voice"] = "text"


class TextMsg(BaseModel):
    type: Literal["text"]
    text: str = Field(default="", max_length=4000)
    foto: Photo | None = None
    answers: list[str] = Field(default_factory=list, max_length=3)
    via: Via = "texto"

    @model_validator(mode="after")
    def _text_or_photo(self) -> "TextMsg":
        if not self.text.strip() and self.foto is None:
            raise ValueError("Falta el relato o la foto")
        return self


class DeleteSession(BaseModel):
    type: Literal["delete_session"]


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
    Union[StartSession, TextMsg, AudioChunk, AudioEnd, LocationMsg, DeleteSession], Field(discriminator="type")
]
client_message_adapter: TypeAdapter[ClientMessage] = TypeAdapter(ClientMessage)


# ---------------------------------------------------------------- Servidor -> cliente
class SessionMsg(BaseModel):
    type: Literal["session"] = "session"
    session_token: str


class StatusMsg(BaseModel):
    """Mensaje neutro mientras la persona espera. Un cliente que no lo conozca puede ignorarlo."""
    type: Literal["status"] = "status"
    stage: Literal["recibido", "leyendo_foto", "buscando", "consultando_fuentes", "redactando"]
    text: str


class SessionDeleted(BaseModel):
    type: Literal["session_deleted"] = "session_deleted"


class TranscriptPartial(BaseModel):
    type: Literal["transcript_partial"] = "transcript_partial"
    text: str


class TranscriptFinal(BaseModel):
    type: Literal["transcript_final"] = "transcript_final"
    text: str


class ClarifyingQuestion(BaseModel):
    """Falta un dato que puede cambiar la puerta. El turno termina aquí (sigue `done`, sin tarjeta).
    Con la respuesta, envíe otra vez el mismo relato con `answers`: ese turno ya no pregunta."""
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
    Union[SessionMsg, StatusMsg, SessionDeleted, TranscriptPartial, TranscriptFinal, ClarifyingQuestion, TokenMsg,
          RouteCardMsg, ErrorMsg, DoneMsg],
    Field(discriminator="type"),
]

LLM_FAILURE_MESSAGE = (
    "No pudimos procesar tu relato en este momento. "
    "Puedes usar el modo guiado: elige tu tema paso a paso y te mostramos a qué puerta tocar."
)
