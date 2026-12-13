"""Mensajes del protocolo WebSocket /v1/ws (contrato en contracts/openapi.json y docs/contrato-api.md).

Los eventos SSE de /v1/chat/stream usan exactamente los mismos mensajes servidor -> cliente.
Cambiar un campo obligatorio o quitar un mensaje sube la versión mayor de CONTRACT_VERSION;
agregar un mensaje o un campo opcional sube la menor (los clientes ignoran lo que no conocen).
"""
from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, TypeAdapter, model_validator

from app.schemas.models import Photo, RouteCard, Via
from app.utils.habla import Habla

CONTRACT_VERSION = "1.12.0"


# ---------------------------------------------------------------- Cliente -> servidor
class StartSession(BaseModel):
    """Primer mensaje por WebSocket. Con `session_token` retoma una sesión que no haya vencido (2 h)."""
    type: Literal["start_session"]
    session_token: str | None = None
    mode: Literal["text", "voice"] = "text"


class TextMsg(BaseModel):
    """Relato, foto de un documento o ambos. `answers` lleva las respuestas a `clarifying_question`."""
    type: Literal["text"]
    text: str = Field(default="", max_length=4000)
    foto: Photo | None = None
    answers: list[str] = Field(default_factory=list, max_length=3)
    hechos: list[str] = Field(default_factory=list, max_length=12, description=(
        "Datos del caso que ya conoce el front, como \"clave=valor\" (p. ej. estado_vinculo=casados, hijos_menores=si). "
        "Las claves son las de data/entiapp/reglas.json; sin ellos las reglas de familia del motor no se disparan"))
    via: Via = "texto"

    @model_validator(mode="after")
    def _text_or_photo(self) -> "TextMsg":
        if not self.text.strip() and self.foto is None:
            raise ValueError("Falta el relato o la foto")
        return self


class DeleteSession(BaseModel):
    """Borra la sesión. Después hay que enviar `start_session` de nuevo."""
    type: Literal["delete_session"]


class AudioChunk(BaseModel):
    """Trozo de audio para dictado en el servidor. El audio nunca se guarda."""
    type: Literal["audio_chunk"]
    data: str = Field(description="Audio en base64", max_length=512_000)
    seq: int = Field(ge=0)


class AudioEnd(BaseModel):
    """Fin del audio: el servidor transcribe y sigue como si fuera texto."""
    type: Literal["audio_end"]


class LocationMsg(BaseModel):
    """Ubicación para la sede más cercana: coordenadas o código DANE del municipio. Vale para la sesión."""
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
    """Primer mensaje del servidor. Guarde el token para retomar la sesión o borrarla."""
    type: Literal["session"] = "session"
    session_token: str
    version: str = Field(default=CONTRACT_VERSION, description="Versión del contrato de la API")


class StatusMsg(BaseModel):
    """Mensaje neutro mientras la persona espera. Un cliente que no lo conozca puede ignorarlo."""
    type: Literal["status"] = "status"
    stage: Literal["recibido", "leyendo_foto", "buscando", "consultando_fuentes", "redactando"]
    text: str


class SessionDeleted(BaseModel):
    """Confirmación de `delete_session`."""
    type: Literal["session_deleted"] = "session_deleted"


class TranscriptPartial(BaseModel):
    """Texto provisional del dictado."""
    type: Literal["transcript_partial"] = "transcript_partial"
    text: str


class TranscriptFinal(BaseModel):
    """Texto final del dictado; con él empieza la orientación."""
    type: Literal["transcript_final"] = "transcript_final"
    text: str


class ClarifyingQuestion(BaseModel):
    """Falta un dato que puede cambiar la puerta. El turno termina aquí (sigue `done`, sin tarjeta).
    Con la respuesta, envíe otra vez el mismo relato con `answers`: ese turno ya no pregunta."""
    type: Literal["clarifying_question"] = "clarifying_question"
    questions: list[str] = Field(max_length=3)
    motivo: Literal["saludo", "vago", "vago_llm", "sin_sentido"] | None = Field(default=None, description=(
        "Desde 1.10.0 (capa de primer nivel): la persona todavía no contó un problema y por eso no hay ruta. `saludo`: "
        "solo saludó; `vago`: pidió ayuda o un abogado sin decir para qué; `vago_llm`: la IA no vio un problema concreto; "
        "`sin_sentido`: texto que no se entiende o una prueba. Sin `motivo` (null) es una pregunta de aclaración normal "
        "sobre un relato. En ambos casos se responde igual: el mismo relato con `answers`"))


class TokenMsg(BaseModel):
    """Trozo de la explicación en lenguaje sencillo. Siempre llega después de `route_card`."""
    type: Literal["token"] = "token"
    text: str


class RouteCardMsg(BaseModel):
    """La tarjeta con la puerta, los requisitos y la sede. Como mucho una por turno."""
    type: Literal["route_card"] = "route_card"
    card: RouteCard
    habla: Habla = Field(default="neutro", description="Región aproximada por la forma de hablar. Mándela en "
                         "POST /v1/voz para leer con una voz de esa región. No se guarda")


ErrorCode = Literal[
    "rate_limited",      # demasiadas consultas: espere un minuto
    "bad_message",       # el mensaje no cumple el contrato (solo WS; la conexión sigue abierta)
    "no_session",        # falta start_session (solo WS)
    "bad_audio",         # audio no válido
    "llm_unavailable",   # la IA no responde: ofrezca el modo guiado
    "internal",          # error inesperado: ofrezca el modo guiado
    "bad_photo",         # la foto no se pudo abrir
    "photo_too_big",     # la foto pesa más de 1,5 MB
    "photo_unreadable",  # no se entiende el documento
]


class ErrorMsg(BaseModel):
    """Algo falló. El turno igual termina con `done`. `message` se puede mostrar tal cual."""
    type: Literal["error"] = "error"
    code: ErrorCode
    message: str
    fallback: Literal["guided_mode"] | None = None


class DoneMsg(BaseModel):
    """Fin del turno. Siempre llega, exactamente una vez, y es el último mensaje del turno."""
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
