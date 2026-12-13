"""Modelos Pydantic compartidos (entrada, salida y estado del pipeline)."""
from __future__ import annotations

from typing import Any, Literal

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
    hechos: list[str] = Field(default_factory=list, max_length=12, description=(
        "Datos del caso que ya conoce el front, como \"clave=valor\" (p. ej. estado_vinculo=casados, hijos_menores=si). "
        "Las claves son las de data/entiapp/reglas.json; sin ellos las reglas de familia del motor no se disparan"))
    via: Via = Field(default="texto", description="En voz, la respuesta empieza con una frase inmediata y sigue corta, para escucharse")

    @model_validator(mode="after")
    def _text_or_photo(self) -> "ChatRequest":
        if not self.text.strip() and self.foto is None:
            raise ValueError("Falta el relato o la foto")
        return self


# ---------------------------------------------------------------- Pasos intermedios
class Telefono(BaseModel):
    """Un teléfono listo para marcar (normalizado del texto de la fuente con el plan de marcación de la CRC)."""
    texto: str = Field(description="Para mostrar: '(601) 594 1000 ext. 67520', '300 123 4567', '01 8000 912 345'")
    marcar: str = Field(description="Número para marcar: +57 y 10 dígitos (fijo 60X o celular 3XX), 018000… o línea corta (123)")
    ext: str = Field(default="", description="Extensión, solo dígitos; vacía si no hay")
    tipo: Literal["fijo", "celular", "linea_gratuita", "corto"]
    tel_url: str = Field(description="Enlace para el botón Llamar: 'tel:+576015941000' o 'tel:+576015941000,67520' (la coma marca la extensión)")
    whatsapp_url: str | None = Field(default=None, description="https://wa.me/57… solo si es celular; null en fijos")


class ComoLlegar(BaseModel):
    """Enlaces de ruta (Google Maps y Waze). No llevan el origen: la app de mapas usa la ubicación del teléfono."""
    precision: Literal["exacta", "cuadra", "aproximada", "direccion"] = Field(
        description="exacta: punto oficial de la sede; cuadra: cuadra o punto cercano; aproximada: solo el municipio "
                    "(la ruta usa la dirección escrita); direccion: sin coordenadas, la ruta usa la dirección escrita")
    nota: str = Field(default="", description="Advertencia para mostrar junto a los botones; vacía si la ubicación es exacta")
    ver_mapa: str = Field(description="Ver el lugar en Google Maps")
    carro: str = Field(description="Ruta en carro (Google Maps)")
    transporte_publico: str = Field(description="Ruta en transporte público (Google Maps; en Bogotá incluye TransMilenio y SITP)")
    a_pie: str = Field(description="Ruta caminando (Google Maps)")
    bicicleta: str = Field(description="Ruta en bicicleta (Google Maps)")
    waze: str = Field(description="Navegar con Waze")


class EmergencyLine(BaseModel):
    numero: str
    descripcion: str
    tel_url: str = Field(default="", description="Enlace para llamar: 'tel:155'")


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
    contraparte_rol: str = Field(default="", description="Rol de la otra persona frente a quien consulta (sin nombres): "
                                 "expareja, empleador, arrendador, vecino, banco, cobrador, grupo_armado… o desconocido")
    tipo_mensaje: str = Field(default="", description="problema, saludo, ajeno, mecanismo, abogado_gratis o sin_problema")
    problema_claro: bool | None = Field(default=None, description="La IA ve un problema concreto (capa de primer nivel, "
                                                                  "regla 1). None: no lo dijo (mock o versión anterior)")
    habla: str = Field(default="neutro", description="Región aproximada por la forma de hablar (no se guarda)")
    trato: Literal["usted", "tu", "sumerce"] = Field(default="tu", description="Cómo se dirige la persona (no se guarda)")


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
    telefono: str = Field(default="", description="Teléfonos en el formato vigente (fijos 60X + 7 dígitos, celulares 3XX, 01 8000), separados por coma; lo que no se pudo convertir con seguridad queda como viene en la fuente")
    correo: str = ""
    telefonos: list[Telefono] = Field(default_factory=list, description="Teléfonos listos para marcar (máximo 3)")
    correo_url: str = Field(default="", description="mailto: del primer correo válido; vacío si no hay")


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
    detalle: "PuertaDetalle | None" = Field(default=None, description=(
        "Desde 1.11.0 (competencia paralela): qué puede y qué no puede resolver esta entidad, qué pide y cómo se activa"))


class PuertaDetalle(BaseModel):
    """Desde 1.11.0: una puerta desarrollada, no solo nombrada (equipo de Derecho, R2). Solo con datos de la base."""
    puede: str = Field(default="", description="Qué puede resolver en esta materia")
    no_puede: str = Field(default="", description="Qué no puede resolver (o si solo orienta)")
    requisitos: str = Field(default="", description="Qué pide antes o al llegar")
    como_activar: str = Field(default="", description="Cómo se activa: en línea (con el canal) o en persona")


class AccionPropia(BaseModel):
    """Desde 1.11.0: lo primero no es ir a una entidad sino un acto que la persona hace por sí misma (R4)."""
    accion: str = Field(description="Qué hacer, p. ej. \"Impugnar el fallo de tutela\"")
    ante_quien: str = Field(description="Ante quién se presenta")
    termino: str = Field(default="", description="El término, verificado (vacío si no se pudo verificar)")
    desde_cuando: str = Field(default="", description="Desde cuándo corre el término")
    norma: str = Field(default="", description="Norma verificada que fija el término")
    norma_url: str | None = Field(default=None, description="Enlace oficial de la norma")
    verificado: bool = Field(default=False, description="false: el término no se pudo verificar; la persona debe confirmarlo")
    radicacion: Canal | None = Field(default=None, description="Enlace oficial de radicación en línea de la jurisdicción")
    acompanamiento: list[str] = Field(default_factory=list, description="Quién acompaña gratis: Personería, Defensoría…")


class NaturalezaLaboral(BaseModel):
    """Desde 1.11.0: si el asunto laboral se puede conciliar (art. 53 de la Constitución, arts. 13 a 15 del CST)."""
    conciliable: Literal["no", "si", "depende"]
    motivo: str = Field(description="Por qué, en una frase sobre la norma (no sobre la app)")
    alternativa: str = Field(default="", description="Qué sí puede hacer")
    normas: list[str] = Field(default_factory=list)
    fuentes: list[Source] = Field(default_factory=list)


class Source(BaseModel):
    titulo: str
    ref: str = Field(description="Archivo y llave de donde sale el dato")
    url: str | None = None


class Sentencia(BaseModel):
    """Sentencia ancla de la Corte Constitucional para el tema (data/croma/tutelas_anclas.csv, revisada por el equipo)."""
    numero: str
    fecha: str = ""
    resumen: str = Field(default="", description="Qué dice que sirve para la persona, en palabras sencillas")
    url: str


class Office(BaseModel):
    nombre: str
    tipo: str
    direccion: str = ""
    telefono: str = Field(default="", description="Teléfonos en el formato vigente (fijos 60X + 7 dígitos, celulares 3XX, 01 8000), separados por coma; lo que no se pudo convertir con seguridad queda como viene en la fuente")
    horario: str = ""
    municipio: str = ""
    distancia_km: float | None = None
    fuente: str
    nota: str = ""
    correo: str = ""
    lat: float | None = None
    lon: float | None = None
    mapa_url: str = Field(default="", description="Ver el lugar en Google Maps (igual a como_llegar.ver_mapa)")
    telefonos: list[Telefono] = Field(default_factory=list, description="Teléfonos listos para marcar (máximo 3); vacía si el texto no trae un número válido")
    correo_url: str = Field(default="", description="mailto: del primer correo válido; vacío si no hay")
    como_llegar: ComoLlegar | None = Field(default=None, description="Rutas en carro, transporte público, a pie, bicicleta y Waze; null si no hay ni coordenadas ni dirección")
    vcard: str = Field(default="", description="Tarjeta de contacto vCard 3.0 para 'Agregar a contactos' (descargar como .vcf)")
    id: str = Field(default="", description="Desde 1.12.0: id de la sede en la matriz de sedes (p. ej. LA4680); vacío si "
                    "viene del directorio municipal. El front lo manda en POST /v1/metricas/eventos al tocar la sede")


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
    etapa: Literal["acuerdo_incumplido", "sin_acuerdo"] | None = Field(
        default=None, description="La persona ya pasó por la primera puerta: la ruta es la del paso siguiente")
    requisito_previo: str = Field(default="", description="Qué hacer antes, con sus excepciones (taxonomía, req_*)")
    plazo: str = ""
    abogado: str = ""


class Explicacion(BaseModel):
    """Explicación de la situación escrita por el equipo de Derecho (data/entiapp/situaciones.json). Nunca la redacta la IA."""
    titulo: str
    texto: str
    lo_que_puedes_solicitar: str = ""
    norma: str = Field(default="", description="Solo si la norma está verificada; si no, vacía")


class TramiteInfo(BaseModel):
    """Trámite oficial para lo que no tiene conflicto (data/entiapp/alcance.json)."""
    entidad: str = Field(description="Código de la entidad, p. ej. SIC o DNDA")
    nombre: str = Field(description="Nombre de la entidad")
    tramite: str
    url: str
    norma: str = Field(default="", description="Norma que le da la función a la entidad; vacía si no está verificada")
    norma_fuente: str = ""


class AlcanceInfo(BaseModel):
    """Regla de alcance: ENTIAPP orienta cuando hay un conflicto o un derecho en juego."""
    en_alcance: bool = False
    motivo: str = Field(description="tramite_sin_conflicto")
    mensaje: str = Field(description="Texto para la persona: por qué no hay ruta de puertas")
    regla: str = ""
    tramite: TramiteInfo | None = None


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
    etapa: Literal["acuerdo_incumplido", "sin_acuerdo"] | None = Field(default=None, description=(
        "Desde 1.9.0: la persona contó que ya pasó por la primera puerta (\"ya concilié y no cumplió\", \"no hubo acuerdo\"). "
        "`primera_puerta` es entonces la del paso siguiente (la de `si_no_hay_acuerdo`) y la anterior pasa a `otras_puertas`"))
    jurisprudencia: list[Sentencia] = Field(
        default_factory=list, description="Desde 1.9.0: sentencias ancla de la Corte Constitucional para el tema, con enlace oficial")
    sede: Office | None = None
    remitir_a_persona: Referral | None = None
    estado_validacion: str = ""
    conciliacion: ConciliacionInfo | None = Field(default=None, description="Dónde conciliar gratis en su municipio")
    explicacion: Explicacion | None = Field(default=None, description=(
        "Qué es la situación, en palabras sencillas (equipo de Derecho, data/entiapp). Solo cuando el motor confirma "
        "la misma situación que eligió la API"))
    alcance: AlcanceInfo | None = Field(default=None, description=(
        "Solo cuando el relato es un trámite sin conflicto (submateria_id FUERA_DE_ALCANCE): no hay ruta de puertas, "
        "se muestra el mensaje y el enlace oficial del trámite"))
    ruta_entiapp: dict[str, Any] | None = Field(default=None, description=(
        "Ruta del motor de ENTIAPP (data/entiapp/motor_entiapp.py) para esta situación, con los datos del caso "
        "(`hechos_usados`): explicación, tipo de ruta, pasos con por qué, para qué y norma verificada, conciliación, "
        "remisión, checklist y reglas aplicadas. Esquema en data/entiapp/esquemas. null si el motor no conoce la situación"))
    contraparte_rol: str | None = Field(default=None, description=(
        "Desde 1.11.0: rol de la otra persona frente a quien consulta (expareja, empleador, arrendador, vecino, banco, "
        "cobrador, grupo_armado, entidad_publica…). Nunca un nombre propio"))
    naturaleza_laboral: NaturalezaLaboral | None = Field(default=None, description=(
        "Desde 1.11.0, solo en temas laborales: si lo que se reclama se puede conciliar. Con `conciliable: \"no\"` "
        "(derechos ciertos e indiscutibles) no se ofrece conciliar"))
    accion_propia: AccionPropia | None = Field(default=None, description=(
        "Desde 1.11.0: cuando lo primero es un acto de la persona (impugnar una tutela, un recurso): va antes de las puertas"))
    aviso: str = DISCLAIMER


Door.model_rebuild()
