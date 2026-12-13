"""Mensajes del protocolo WebSocket /v1/ws (contrato en contracts/openapi.json y docs/contrato-api.md).

Los eventos SSE de /v1/chat/stream usan exactamente los mismos mensajes servidor -> cliente.
Cambiar un campo obligatorio o quitar un mensaje sube la versión mayor de CONTRACT_VERSION;
agregar un mensaje o un campo opcional sube la menor (los clientes ignoran lo que no conocen).
"""
from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, TypeAdapter, model_validator

from app.schemas.models import Photo, RouteCard, TriageResult, Via
from app.utils.habla import Habla

CONTRACT_VERSION = "1.11.0"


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
TipoAccion = Literal["ir", "resaltar", "abrir_mapa", "llamar", "abrir_enlace", "mostrar_documento", "leer", "detener",
                     "rehacer_ruta", "nuevo_caso"]


class Accion(BaseModel):
    """Desde 1.11.0: algo que el asistente le pide al front hacer en la pantalla (opcional; el front puede ignorarlo).

    - `ir` (destino: `chat` | `situacion` | `puertas`): llevar a esa pantalla.
    - `resaltar` (destino: `puertas` | `sede` | `checklist` | `conciliacion` | `explicacion` | `lineas` | `fuentes` |
      `accion_propia`): bajar a esa parte y resaltarla.
    - `abrir_mapa` (datos: `lat`, `lon`, `nombre` si se conocen): abrir la sede en el mapa.
    - `llamar` (datos: `numero`, `tel_url`): ofrecer llamar (el front pide confirmación con un toque).
    - `abrir_enlace` (datos: `url`, `titulo`): abrir un enlace oficial (radicación, norma).
    - `mostrar_documento`: mostrar "Tu documento" (la foto leída).
    - `leer` (datos: `texto`): leer ese texto en voz alta.
    - `detener`: callar la voz y dejar de escuchar.
    - `rehacer_ruta`: pedir la ruta otra vez con la pregunta en `answers`.
    - `nuevo_caso`: contar otro problema (reenviar como relato nuevo).
    """
    tipo: TipoAccion
    destino: str | None = None
    datos: dict[str, str | float | int | bool | None] = Field(default_factory=dict)


class FuenteOficialMsg(BaseModel):
    titulo: str
    url: str
    tipo: str = Field(description="norma | sentencia | tramite | pagina")


class SessionMsg(BaseModel):
    """Primer mensaje del servidor. Guarde el token para retomar la sesión o borrarla."""
    type: Literal["session"] = "session"
    session_token: str
    version: str = Field(default=CONTRACT_VERSION, description="Versión del contrato de la API")


class StatusMsg(BaseModel):
    """Mensaje neutro mientras la persona espera. Un cliente que no lo conozca puede ignorarlo."""
    type: Literal["status"] = "status"
    stage: Literal["recibido", "leyendo_foto", "buscando", "consultando_fuentes", "redactando", "procesando"]
    text: str
    audio_url: str | None = Field(default=None, description=(
        "Desde 1.11.0: audio ya generado de `text` con la voz de la app (ruta relativa a la API, p. ej. "
        "/v1/voz/espera/e2). Suena al instante; si falta, el front lee `text` como siempre"))
    paso: int | None = Field(default=None, description="Desde 1.11.0: número de este mensaje de espera (1, 2, 3…)")
    progreso: float | None = Field(default=None, ge=0, le=1, description=(
        "Desde 1.11.0: avance aproximado del turno, de 0 a 1 (para una barra). No es una promesa de tiempo"))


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
    motivo: Literal["saludo", "vago", "vago_llm", "sin_sentido", "ajeno", "ajeno_llm", "mecanismo",
                    "amenaza_sin_contexto", "contraparte", "acuerdo"] | None = Field(default=None, description=(
        "Desde 1.10.0 (capa de primer nivel): por qué se pregunta. Sin ruta todavía: `saludo`, `vago`, `vago_llm`, "
        "`sin_sentido`, `ajeno` / `ajeno_llm` (otro tema), `mecanismo` (información sobre una tutela, un derecho de "
        "petición…: llega también un mensaje `info`), `amenaza_sin_contexto` (quién y por qué; trae `emergencia`). "
        "Sobre un relato (desde 1.11.0): `contraparte` (qué relación tiene esa persona) y `acuerdo` (qué tipo de acuerdo "
        "fue). null: pregunta de aclaración de siempre. Con `motivo`, el front NO antepone \"Una pregunta más:\". "
        "En todos los casos se responde igual: el mismo relato con `answers`"))
    emergencia: TriageResult | None = Field(default=None, description=(
        "Desde 1.11.0: líneas para mostrar ya mientras se pregunta (p. ej. una amenaza sin contexto)"))
    acciones: list[Accion] = Field(default_factory=list, description="Desde 1.11.0: acciones de pantalla sugeridas")


class InfoMsg(BaseModel):
    """Desde 1.11.0: información sin ruta (qué es una tutela, ayuda gratuita…), con fuentes oficiales.
    Llega antes de la `clarifying_question` con `motivo` del mismo turno, que repite `texto` para clientes que no
    conocen este mensaje. El front nuevo muestra `texto` con sus `fuentes` y no repite la pregunta."""
    type: Literal["info"] = "info"
    tema: str = Field(description="mecanismo:<clave>, saludo, ajeno…")
    texto: str
    aviso: str | None = Field(default=None, description="El aviso de que la app solo orienta (una vez por sesión)")
    fuentes: list[FuenteOficialMsg] = Field(default_factory=list)
    acciones: list[Accion] = Field(default_factory=list)


class FuentesMsg(BaseModel):
    """Desde 1.11.0: fuentes oficiales que encontró Croma DESPUÉS de enviar la tarjeta (la explicación llega en
    `token` mientras tanto). Se muestran como enlaces debajo de la explicación. Llega antes de `done`."""
    type: Literal["fuentes"] = "fuentes"
    fuentes: list[FuenteOficialMsg]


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
    acciones: list[Accion] = Field(default_factory=list, description=(
        "Desde 1.11.0: acciones de pantalla sugeridas con la ruta (p. ej. `llamar` con una emergencia)"))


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
          RouteCardMsg, InfoMsg, FuentesMsg, ErrorMsg, DoneMsg],
    Field(discriminator="type"),
]

LLM_FAILURE_MESSAGE = (
    "No pudimos procesar tu relato en este momento. "
    "Puedes usar el modo guiado: elige tu tema paso a paso y te mostramos a qué puerta tocar."
)
