"""Modelos Pydantic compartidos (entrada, salida y estado del pipeline)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Certainty = Literal["alta", "media", "baja"]

DISCLAIMER = (
    "Esta herramienta orienta: no es asesoría legal ni reemplaza a un abogado. "
    "Los datos de contacto pueden cambiar: confírmalos antes de ir."
)  # Fuente: data/guia_respuesta.md (aviso fijo)


# ---------------------------------------------------------------- Entrada
class ChatRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    codigo_dane: str | None = Field(default=None, pattern=r"^\d{5}$")
    lat: float | None = Field(default=None, ge=-5, le=14)
    lon: float | None = Field(default=None, ge=-82, le=-66)
    session_token: str | None = None
    answers: list[str] = Field(default_factory=list, max_length=3)


# ---------------------------------------------------------------- Pasos intermedios
class EmergencyLine(BaseModel):
    numero: str
    descripcion: str


class TriageResult(BaseModel):
    triggered: bool
    reasons: list[str] = Field(default_factory=list)
    lineas: list[EmergencyLine] = Field(default_factory=list)
    enfoques: list[str] = Field(default_factory=list)
    source: str = "data/guia_respuesta.md"


class Extraction(BaseModel):
    """Lo que el LLM extrae del relato. Sin nombres, cédulas ni direcciones."""
    submateria_id: str = Field(description="Código de la taxonomía, p. ej. FAM01, o ASESORIA / FUERA_DE_ALCANCE")
    rama_id: str = Field(description="Código de rama, p. ej. FAM")
    hechos: list[str] = Field(default_factory=list, description="Hechos clave en frases cortas, sin datos personales")
    partes: list[str] = Field(default_factory=list, description="Roles: arrendador, hijo, EPS, vecino...")
    relacion: str = Field(default="", description="Relación entre las partes")
    cuantia_aprox: str = Field(default="", description="Monto aproximado si lo menciona")
    urgencia: Literal["alta", "media", "baja"] = "media"
    municipio: str = Field(default="", description="Municipio si lo menciona")
    confianza: float = Field(ge=0, le=1, description="0 a 1: qué tan seguro está de la submateria")
    pregunta_si_dudas: str = Field(default="", description="Una pregunta corta si duda entre dos submaterias")
    busqueda: str = Field(default="", description="2 a 4 palabras del trámite, sin datos personales")


class Door(BaseModel):
    codigo: str
    nombre: str


class Source(BaseModel):
    titulo: str
    ref: str = Field(description="Archivo y llave de donde sale el dato")
    url: str | None = None


class Office(BaseModel):
    nombre: str
    tipo: str
    direccion: str = ""
    telefono: str = ""
    horario: str = ""
    municipio: str = ""
    distancia_km: float | None = None
    fuente: str
    nota: str = ""
    correo: str = ""
    lat: float | None = None
    lon: float | None = None
    mapa_url: str = ""


class Referral(BaseModel):
    motivo: str
    a_quien: str


class RouteDecision(BaseModel):
    """Salida del motor de reglas determinista."""
    submateria_id: str
    submateria: str
    rama: str
    certeza: Certainty
    paso_previo: str | None
    conciliacion_previa: str
    primera_puerta: list[Door]
    otras_puertas: list[Door]
    si_no_hay_acuerdo: str | None
    normas: list[str]
    notas: list[str] = Field(default_factory=list)
    remitir_a_persona: Referral | None = None
    estado_validacion: str
    reglas_aplicadas: list[str] = Field(default_factory=list)
    preguntas: list[str] = Field(default_factory=list)
    que_llevar: list[str] = Field(default_factory=list, description="Si una regla lo fija, reemplaza el de la submateria")
    tramite: Source | None = Field(default=None, description="Si una regla lo fija, reemplaza el trámite SUIT de la submateria")
    requisito_previo: str = Field(default="", description="Qué hacer antes, con sus excepciones (taxonomía, req_*)")
    plazo: str = ""
    abogado: str = ""


class RouteCard(BaseModel):
    """Tarjeta final que ve la persona."""
    submateria_id: str
    submateria: str
    rama: str
    certeza: Certainty
    emergencia: TriageResult | None = None
    paso_previo: str | None = None
    conciliacion_previa: str = ""
    primera_puerta: list[Door] = Field(default_factory=list)
    otras_puertas: list[Door] = Field(default_factory=list)
    si_no_hay_acuerdo: str | None = None
    que_llevar: list[str] = Field(default_factory=list, max_length=4)
    requisito_previo: str = Field(default="", description="Qué hacer antes, con sus excepciones (taxonomía, req_*)")
    plazo: str = ""
    abogado: str = ""
    normas: list[str] = Field(default_factory=list)
    notas: list[str] = Field(default_factory=list)
    preguntas: list[str] = Field(default_factory=list, max_length=3)
    fuentes: list[Source] = Field(default_factory=list)
    sede: Office | None = None
    remitir_a_persona: Referral | None = None
    estado_validacion: str = ""
    aviso: str = DISCLAIMER
