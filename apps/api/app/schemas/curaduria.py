"""Curaduría automática (spec 06): el informe que devuelve el revisor."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

TipoHallazgo = Literal[
    "fidelidad_fuente",   # (a) la respuesta dice algo que la tarjeta no respalda
    "cita_invalida",      # (b) norma, entidad o enlace que no está en la tarjeta o no es oficial
    "lenguaje",           # (c) no es claro, ni simple, ni del tono definido
    "juicio",             # (d) juicio de legalidad o moral sobre la persona o el otro
    "asesoria_plazos",    # (e) asesoría legal o cálculo de plazos
    "pregunta_indebida",  # (f) pregunta aclaratoria que no es sobre la redacción del caso
    "tipo_deshonesto",    # (g) no comunicó con honestidad si era de la base, nuevo o lo más cercano
    "pii",                # (h) dato personal que quedó en la respuesta
    "otro",
]
FUENTE = {"fidelidad_fuente", "cita_invalida"}           # si es grave, la entrada automática se retira
REDACCION = {"juicio", "asesoria_plazos", "pii", "lenguaje"}  # si es grave, va al set de regresión de prompts


class Hallazgo(BaseModel):
    tipo: TipoHallazgo
    severidad: Literal["alta", "media", "baja"]
    detalle: str = Field(max_length=300, description="Qué está mal, sin copiar datos personales ni frases de la persona")


class InformeCuraduria(BaseModel):
    hallazgos: list[Hallazgo] = Field(default_factory=list, max_length=8,
                                      description="Vacío si la respuesta cumple todo")
