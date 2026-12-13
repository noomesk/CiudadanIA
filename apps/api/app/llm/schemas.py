"""Esquema que se pide al LLM (salida estructurada).

Se mantiene simple (sin restricciones numéricas) para que sea compatible con el modo
de salida estructurada; la validación fuerte ocurre al convertir a `Extraction`.
"""
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.models import Extraction

# Partes de "Tus puertas" a las que el front puede llevar a la persona (POST /v1/explicar).
Seccion = Literal["puertas", "sede", "checklist", "conciliacion", "explicacion"]


class ExtractionLLM(BaseModel):
    submateria_id: str = Field(description="Código de submateria (p. ej. FAM01), ASESORIA o FUERA_DE_ALCANCE")
    rama_id: str = Field(description="Código de rama (p. ej. FAM)")
    hechos: list[str] = Field(description="Máximo 4 hechos cortos, sin nombres ni datos personales")
    partes: list[str] = Field(description="Roles de las partes, sin nombres")
    relacion: str = Field(description="Relación entre las partes")
    cuantia_aprox: str = Field(description="Monto aproximado o cadena vacía")
    urgencia: Literal["alta", "media", "baja"]
    municipio: str = Field(description="Municipio si lo menciona, o cadena vacía")
    confianza: float = Field(description="Entre 0 y 1")
    pregunta_si_dudas: str = Field(description="Una pregunta corta si duda, o cadena vacía")

    contraparte_rol: Literal["expareja", "pareja", "madre", "padre", "hijo", "familiar", "vecino", "empleador",
                             "trabajador", "arrendador", "arrendatario", "socio", "banco", "cobrador", "empresa", "eps",
                             "entidad_publica", "grupo_armado", "comprador_vendedor", "conocido", "desconocido_calle",
                             "otro", "desconocido", "ninguno"] = Field(
        description="Rol de la otra persona frente a quien consulta. 'desconocido' si alguien le hace algo pero el relato "
                    "no dice quién es (p. ej. solo un nombre propio); 'ninguno' si no hay otra persona o entidad")
    tipo_mensaje: Literal["problema", "saludo", "ajeno", "mecanismo", "abogado_gratis", "sin_problema"] = Field(
        description="problema: cuenta un caso; saludo; ajeno: otro tema (clima, chistes, preguntas generales); mecanismo: "
                    "pregunta qué es una tutela, un derecho de petición, etc.; abogado_gratis: solo pide asesoría jurídica "
                    "gratuita; sin_problema: pide ayuda sin decir para qué")
    problema_claro: bool = Field(description="true si la persona cuenta un problema concreto que quiere resolver (qué "
                                             "pasó, con quién o qué necesita de su caso); false si solo saluda, pide ayuda o "
                                             "un abogado sin decir para qué, hace una prueba o pregunta algo general")
    busqueda: str = Field(description="2 a 4 palabras para buscar el trámite oficial, sin datos personales")
    habla: Literal["neutro", "rolo", "cundiboyacense", "paisa", "costeno", "santandereano", "valluno", "pastuso",
                   "llanero"] = Field(description="Región que sugiere su forma de hablar (palabras como sumercé, parce, "
                                                  "ajá, mirá ve, home). neutro si no hay señales claras")
    trato: Literal["usted", "tu", "sumerce"] = Field(description="Cómo trata la persona: sumerce si dice sumercé, "
                                                                 "tu si tutea, si no usted")

    def to_extraction(self) -> Extraction:
        data = self.model_dump()
        data["confianza"] = max(0.0, min(1.0, data["confianza"]))
        data["hechos"] = data["hechos"][:4]
        data["submateria_id"] = data["submateria_id"].strip().upper()
        data["rama_id"] = data["rama_id"].strip().upper()
        return Extraction(**data)


class ExplicacionLLM(BaseModel):
    """Respuesta a una pregunta de seguimiento sobre la ruta ya entregada (POST /v1/explicar)."""
    respuesta: str = Field(description="La respuesta para la persona, solo con datos de la tarjeta")
    nuevo_caso: bool = Field(description="true si la pregunta cuenta un problema distinto al de la tarjeta")
    seccion: Seccion | None = Field(default=None, description="La parte de la pantalla donde la persona ve ese dato")
