"""Caso de la base (spec 00 R4): una entrada que crece cuando llega un problema que la taxonomía no cubre bien.

`CasoPropuesta` lo escribe el LLM rápido solo con la evidencia oficial que le damos. `Caso` es lo que queda
después de la verificación por código: cada autoridad con una página oficial que la nombra y cada norma
hallada en SIDN y no derogada. Nada de lo que contó la persona entra aquí.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

TIPOS_ENTIDAD = ("judicial", "administrativa", "policia", "conciliacion", "control", "salud", "otra")


class AutoridadPropuesta(BaseModel):
    nombre: str = Field(description="Nombre de la entidad, copiado tal cual de la evidencia")
    tipo_entidad: Literal["judicial", "administrativa", "policia", "conciliacion", "control", "salud", "otra"]
    para_que_sirve: str = Field(description="Una frase: qué hace esta entidad por la persona en este tema")
    norma_aplicable: str = Field(default="", description="Título exacto de una norma de <normas>, o vacío")
    requisito_clave: str = Field(default="", description="Qué debe tener o hacer antes, si la evidencia lo dice")
    evidencia_url: str = Field(description="URL exacta de <tramites> o <paginas> donde aparece la entidad")


class CasoPropuesta(BaseModel):
    tema: str = Field(description="Nombre corto del problema, en palabras de la gente")
    categoria: str = Field(description="Código de rama tomado de `ramas_validas` en <consulta>")
    palabras_clave: list[str] = Field(description="5 a 10 palabras con las que la gente cuenta este problema")
    casos_ejemplo: list[str] = Field(description="2 o 3 relatos cortos y genéricos, sin nombres ni datos")
    autoridades: list[AutoridadPropuesta] = Field(description="1 a 3, la primera puerta primero")
    criterio_remision: str = Field(default="", description="Condicional: 'si ya tiene…, puede ir a…; si no, primero…'")


class Autoridad(BaseModel):
    nombre: str
    tipo_entidad: str
    para_que_sirve: str
    norma_aplicable: str = ""
    norma_url: str = ""
    requisito_clave: str = ""
    evidencia_url: str


class Fuente(BaseModel):
    origen: Literal["legalapp", "croma"] = "croma"
    urls: list[str]
    consultado_en: str
    herramientas: list[str]


class Caso(BaseModel):
    id_caso: str
    tema: str
    categoria: str = Field(description="Código de rama de la taxonomía (lista cerrada)")
    rama: str
    submateria_cercana: str = Field(default="", description="Submateria de la taxonomía más parecida, si hay")
    palabras_clave: list[str]
    casos_ejemplo: list[str]
    autoridades: list[Autoridad]
    criterio_remision: str = ""
    jurisprudencia: list[str] = Field(default_factory=list, description="URLs oficiales de sentencias de respaldo")
    fuente: Fuente
    estado: Literal["oficial_legalapp", "verificado_auto", "retirado"] = "verificado_auto"
    version: int = 1
    actualizado_en: str
