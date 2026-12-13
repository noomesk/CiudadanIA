"""POST /v1/explicar · preguntas de seguimiento sobre la ruta que ya se entregó.

La persona puede seguir hablando en "Tu situación" y "Tus puertas" ("no entiendo qué es conciliar",
"¿qué llevo?", "explíquemelo otra vez"). Responde solo con los datos de la tarjeta que manda el front:
el modelo no busca ni decide puertas aquí, y cada frase pasa la misma verificación de normas y teléfonos
que la explicación del chat. Si la pregunta muestra peligro, responde con las líneas sin pasar por el modelo.
Ni la pregunta ni la respuesta se guardan.
"""
from __future__ import annotations

import re
from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from app.api.security import client_ip, sessions
from app.config import get_settings
from app.llm.client import LLMError, get_llm
from app.llm.schemas import Seccion
from app.pipeline import triage, verify_log
from app.schemas.models import RouteCard, TriageResult, Via
from app.utils.habla import Habla

router = APIRouter(prefix="/v1", tags=["explicar"])
MUCHAS = "Hiciste muchas preguntas seguidas. Espera un minuto e inténtalo de nuevo."
NO_PUDE = ("No pude responder en este momento. Puedes volver a preguntar, o pedir orientación gratis en un "
           "consultorio jurídico, la personería o la Defensoría del Pueblo.")
_FRASE = re.compile(r"(?<=[.!?])\s+")


class Turno(BaseModel):
    pregunta: str = Field(max_length=500)
    respuesta: str = Field(max_length=1500)


class ExplicarRequest(BaseModel):
    pregunta: str = Field(min_length=1, max_length=500, description="Lo que la persona pregunta ahora")
    card: RouteCard = Field(description="La tarjeta que se le está mostrando (la del último `route_card`)")
    historial: list[Turno] = Field(default_factory=list, max_length=6,
                                   description="Preguntas y respuestas anteriores de esta pantalla, las más recientes")
    via: Via = Field(default="texto", description="`voz_tiempo_real` o `nota_voz` si la respuesta se va a escuchar")
    habla: Habla | None = Field(default=None, description="La `habla` del último `route_card`")
    trato: Literal["usted", "tu", "sumerce"] = "usted"
    session_token: str | None = Field(default=None, max_length=200)

    @field_validator("pregunta")
    @classmethod
    def _sin_vacio(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Falta la pregunta")
        return v


class ExplicarResponse(BaseModel):
    respuesta: str = Field(description="Lista para mostrar o leer en voz alta")
    nuevo_caso: bool = Field(description="La pregunta cuenta otro problema: mándela como un relato nuevo al chat")
    emergencia: TriageResult | None = Field(default=None, description="Si la pregunta muestra peligro: las líneas")
    seccion: Seccion | None = Field(default=None, description=(
        "Dónde ve la persona ese dato en \"Tus puertas\": `puertas` (a qué entidad ir), `sede` (dirección, teléfono, horario), "
        "`checklist` (qué llevar, plazo, abogado), `conciliacion` (si hay que conciliar antes) o `explicacion` (qué es su caso)"))


def _verificada(texto: str, card: RouteCard) -> str:
    """Quita las frases que citan normas o teléfonos que no están en la tarjeta."""
    return " ".join(f for f in _FRASE.split(texto.strip()) if f and verify_log.verify_sentence(f, card))


@router.post("/explicar", response_model=ExplicarResponse,
             responses={429: {"description": "Demasiadas preguntas seguidas"},
                        503: {"description": "La IA no respondió; el front muestra `detail`"}})
async def explicar(req: ExplicarRequest, request: Request):
    s = get_settings()
    quien = f"explicar:{client_ip(request) or req.session_token or 'anon'}"
    if not await sessions.under(quien, s.explicar_por_minuto):
        return JSONResponse({"detail": MUCHAS}, status_code=429)

    tri = triage.run(req.pregunta)
    if tri.triggered:  # peligro: las líneas primero, sin esperar al modelo
        lineas = " o ".join(f"la línea {l.numero}" for l in tri.lineas)
        return ExplicarResponse(respuesta=f"Lo que me cuentas es importante. Si estás en peligro ahora, llama ya a {lineas}.",
                                nuevo_caso=True, emergencia=tri)

    habla = f"{req.habla or 'neutro'}; trato: {req.trato}"
    try:
        out = await get_llm().explain(req.card, req.pregunta, [t.model_dump() for t in req.historial[-6:]],
                                      voice=req.via != "texto", habla=habla)
    except LLMError:
        return JSONResponse({"detail": NO_PUDE}, status_code=503)
    respuesta = _verificada(out.respuesta, req.card)
    if req.via != "texto":  # para escuchar: como mucho 4 frases, aunque el modelo se alargue
        respuesta = " ".join(_FRASE.split(respuesta)[:4])
    if not respuesta:
        return JSONResponse({"detail": NO_PUDE}, status_code=503)
    return ExplicarResponse(respuesta=respuesta, nuevo_caso=out.nuevo_caso, seccion=None if out.nuevo_caso else out.seccion)
