"""Modelos Pydantic compartidos (entrada, salida y estado del pipeline)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

Certainty = Literal["alta", "media", "baja"]

DISCLAIMER = (
    "Esta herramienta orienta: no es asesoría legal ni reemplaza a un abogado. "
    "Los datos de contacto pueden cambiar: confírmalos antes de ir."
)  # Fuente: data/guia_respuesta.md (aviso fijo)


# ---------------------------------------------------------------- Entrada
class Photo(BaseModel):
    mime: Literal["image/jpeg", "image/png", "image/webp"]
    base64: str = Field(max_length=8_000_000, repr=False)  # el límite real (1,5 MB) lo revisa app/pipeline/photo.py


class PhotoReading(BaseModel):
    """Lo que se entiende de la foto de un documento, sin datos personales."""
    tipo_documento: str = ""
    entidad_emisora: str = ""
    asunto_general: str = ""
    menciona_plazo: bool = False


Via = Literal["texto", "nota_voz", "voz_tiempo_real"]  # spec 00 R1.6: cómo llegó el mensaje


class ChatRequest(BaseModel):
    text: str = Field(default="", max_length=4000)
    foto: Photo | None = None
    codigo_dane: str | None = Field(default=None, pattern=r"^\d{5}$")
    lat: float | None = Field(default=None, ge=-5, le=14)
    lon: float | None = Field(default=None, ge=-82, le=-66)
    session_token: str | None = None
    answers: list[str] = Field(default_factory=list, max_length=3)
    via: Via = Field(default="texto", description="En voz, la respuesta empieza con una frase inmediata y sigue corta, para escucharse")

    @model_validator(mode="after")
    def _text_or_photo(self) -> "ChatRequest":
        if not self.text.strip() and self.foto is None:
            raise ValueError("Falta el relato o la foto")
        return self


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
    habla: str = Field(default="neutro", description="Región aproximada por la forma de hablar (no se guarda)")
    trato: Literal["usted", "tu", "sumerce"] = Field(default="usted", description="Cómo se dirige la persona (no se guarda)")


class Canal(BaseModel):
    """Plataforma oficial en línea de una puerta (data/entidades, solo verificación oficial)."""
    nombre: str
    url: str
    tipo: Literal["radicar", "informacion"] = Field(description="radicar: se puede radicar ahí; informacion: solo orienta")
    costo: str = ""
    requiere_abogado: str = ""
    verificado_en: str = ""


class CentroConciliacion(BaseModel):
    nombre: str
    tipo: str = Field(description="Consultorio jurídico (gratis), Entidad pública (gratis), Centro privado (puede cobrar)…")
    gratuito: bool
    direccion: str = ""
    telefono: str = ""
    correo: str = ""


class ConciliacionInfo(BaseModel):
    """Dónde conciliar en el municipio de la persona (directorio SICAAC)."""
    requisito: str = Field(description="El valor de conciliacion_previa: requisito, opcional o depende")
    municipio: str = ""
    gratuitos: list[CentroConciliacion] = Field(default_factory=list, description="Hasta 3, gratuitos primero")
    total_en_municipio: int = 0
    gratuitos_en_municipio: int = 0
    nota: str = ""
    directorio_url: str


class Door(BaseModel):
    codigo: str
    nombre: str
    rol: str = Field(default="", description="Rol en esta materia según la matriz: Primera puerta, Aplica o Solo orienta")
    que_atiende: str = Field(default="", description="Qué atiende en esta materia (matriz de materias por entidades)")
    norma: str = Field(default="", description="Norma que le da esa función (matriz)")
    en_linea: list[Canal] = Field(default_factory=list, description="Canales oficiales en línea de esta entidad")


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
    tipo: Literal["coincidencia", "nueva_verificada", "mas_cercano"] = Field(
        default="coincidencia", description="De la base, recién hallada en fuentes oficiales, o lo más parecido")
    documento: PhotoReading | None = None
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
    conciliacion: ConciliacionInfo | None = Field(default=None, description="Dónde conciliar gratis en su municipio")
    aviso: str = DISCLAIMER
