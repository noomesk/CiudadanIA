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
from app.llm import fuentes_mcp
from app.llm.client import LLMError, get_llm
from app.llm.fuentes_mcp import FuenteOficial
from app.llm.schemas import Seccion
from app.db.local_store import get_store
from app.integrations.redis_store import digest, get_redis
from app.utils.text import norm
from app.pipeline import accion_propia, acciones, contraparte, primer_nivel
from app.pipeline import etapa as avance
from app.pipeline import triage, verify_log
from app.schemas.ws import Accion
from app.schemas.models import RouteCard, TriageResult, Via
from app.utils.habla import Habla

router = APIRouter(prefix="/v1", tags=["explicar"])
MUCHAS = "Hiciste muchas preguntas seguidas. Espera un minuto e inténtalo de nuevo."
NO_PUDE = ("Esta vez la respuesta tardó más de la cuenta. Vuelve a preguntar en un momento; también te orientan gratis "
           "en un consultorio jurídico, la personería o la Defensoría del Pueblo.")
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
    trato: Literal["usted", "tu", "sumerce"] = "tu"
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
    fuentes: list[FuenteOficial] = Field(default_factory=list, description=(
        "Desde 1.9.0: normas y sentencias oficiales (enlaces gov.co) que cita la respuesta, cuando la pregunta es sobre "
        "leyes o jurisprudencia y se consultó Croma"))
    rehacer_ruta: bool = Field(default=False, description=(
        "Desde 1.9.0: la persona contó que ya pasó por la primera puerta (\"ya concilié y no cumplió\"). El front pide la ruta "
        "otra vez con la pregunta en `answers` (mismo relato) y muestra la nueva primera puerta"))
    acciones: list[Accion] = Field(default_factory=list, description=(
        "Desde 1.11.0: acciones de pantalla que pide la pregunta (\"muéstrame en el mapa\" -> abrir_mapa, \"¿qué "
        "documentos llevo?\" -> ir puertas + resaltar checklist, \"llama a la 155\" -> llamar…). El front las aplica "
        "y muestra `respuesta` donde esté la persona; si no las conoce, las ignora"))
    seccion: Seccion | None = Field(default=None, description=(
        "Dónde ve la persona ese dato en \"Tus puertas\": `puertas` (a qué entidad ir), `sede` (dirección, teléfono, horario), "
        "`checklist` (qué llevar, plazo, abogado), `conciliacion` (si hay que conciliar antes) o `explicacion` (qué es su caso)"))


RESPUESTAS_TTL_S = 30 * 24 * 3600
_VACIAS = {"que", "me", "mi", "el", "la", "los", "las", "de", "del", "en", "y", "a", "un", "una", "hay", "es", "lo", "se",
           "sobre", "para", "por", "con", "caso", "algo", "alguna", "algun", "tengo", "puedo", "dice", "esto", "eso"}


def _clave_fuentes(card: RouteCard, pregunta: str, voz: bool) -> str:
    """Misma pregunta sobre el mismo tema (sin tildes, signos, palabras vacías ni orden) -> la misma respuesta guardada."""
    palabras = sorted({w for w in re.findall(r"[a-z0-9]+", norm(pregunta)) if w not in _VACIAS})
    return f"explicar:fuentes:{digest(card.submateria_id, card.etapa or '', voz, ' '.join(palabras))}"


def _con_fuentes(card: RouteCard, fuentes: list[FuenteOficial]) -> RouteCard:
    """La tarjeta más las normas oficiales que se encontraron: así la verificación también las acepta."""
    # Las sentencias encontradas van a `notas` solo para que la verificación las acepte (la tarjeta no se devuelve).
    return card.model_copy(update={"normas": card.normas + [f.titulo for f in fuentes if f.tipo == "norma"],
                                   "notas": card.notas + [f.titulo for f in fuentes if f.tipo != "norma"]})


# "Ley 1122 de 2007 art. 41", "(Código General del Proceso), artículo 384": el artículo sobra después del nombre de la norma.
_ARTICULO = re.compile(r"(\d{4}|\))\s*,?\s*\b(?:art[ií]culos?|arts?\.)\s*\d+[\w\s,y-]*?(?=[,.;:)]|\s(?:de|del|que|y)\b|$)", re.IGNORECASE)


def _limpia(texto: str) -> str:
    """Texto corrido para el chat y la voz: sin markdown (negritas, viñetas, títulos) ni números de artículos."""
    lineas = []
    for linea in texto.splitlines():
        linea = re.sub(r"^\s*(?:[-*•]|\d+[.)]|#+)\s+", "", linea).replace("**", "").replace("__", "").strip()
        if linea:
            lineas.append(linea if re.search(r"[.!?:]$", linea) else f"{linea}.")
    return _ARTICULO.sub(r"\1", " ".join(lineas)).replace(" ,", ",").strip()


def _verificada(texto: str, card: RouteCard) -> str:
    """Quita las frases que citan normas o teléfonos que no están en la tarjeta."""
    return " ".join(f for f in _FRASE.split(_limpia(texto)) if f and verify_log.verify_sentence(f, card))


_CALIFICAR = re.compile(
    r"\b(es|seria|sera|fue|esta|eso es|esto es|no es)\s+(algo\s+)?(un\s+|una\s+)?"
    r"(legal|ilegal|delito|crimen|estafa|permitido|prohibido|justo|injusto|correcto|normal)\b"
    r"|\b(es|son|seria) (legal|ilegal)(es)?\b|\b(comet\w*|cometi\w*)\s+(un\s+)?delito\b"
    r"|\b(voy|vamos|va|van) a (ganar|perder)\b|\b(tengo|tiene|tenemos|quien tiene) (la )?razon\b"
    r"|\b(es|soy) culpable\b|\bde quien es la culpa\b|\bpuede(n)? (meterlo|meterla|meterme) (preso|a la carcel)\b"
    r"|\b(lo|la|me) pueden (demandar|denunciar) y ganar\b|\bque probabilidad\b|\bcuanto me van a dar\b")


# "delito" suelto no: "¿qué dice la ley sobre el delito de inasistencia alimentaria?" pide fuentes, no un juicio.


def pide_calificar(pregunta: str) -> bool:
    return bool(_CALIFICAR.search(norm(pregunta)))


def respuesta_sin_calificar(card: RouteCard) -> str:
    """R5: en afirmativo. Quién decide y con qué criterio, una sola vez, y enseguida la acción siguiente."""
    puerta = " o ".join(p.nombre for p in card.primera_puerta[:2])
    donde = f" Tu siguiente paso es ir a {puerta}: allí revisan tu caso." if puerta else ""
    return ("Si algo está permitido y cómo termina lo decide la autoridad que revisa tu caso, con base en la ley y en "
            f"las pruebas que lleves.{donde} Un consultorio jurídico o la Defensoría del Pueblo te orientan gratis si "
            "quieres que una persona lo mire contigo.")


@router.post("/explicar", response_model=ExplicarResponse,
             responses={429: {"description": "Demasiadas preguntas seguidas"},
                        503: {"description": "La IA no respondió; el front muestra `detail`"}})
async def explicar(req: ExplicarRequest, request: Request):
    s = get_settings()
    quien = f"explicar:{client_ip(request) or req.session_token or 'anon'}"
    if not await sessions.under(quien, s.explicar_por_minuto):
        return JSONResponse({"detail": MUCHAS}, status_code=429)

    # Nombres propios: no se guardan ni se mandan a ningún modelo (fase 3, punto 1).
    req.pregunta = contraparte.quitar_nombres(req.pregunta, req.card.contraparte_rol)
    accs = acciones.de_pregunta(req.pregunta, req.card)

    tri = triage.run(req.pregunta)
    if tri.triggered:  # peligro: las líneas primero, sin esperar al modelo
        lineas = " o ".join(f"la línea {l.numero}" for l in tri.lineas)
        return ExplicarResponse(respuesta=f"Lo que me cuentas es importante. Si estás en peligro ahora, llama ya a {lineas}.",
                                nuevo_caso=True, emergencia=tri,
                                acciones=acciones.llamar(tri) + [Accion(tipo="nuevo_caso")])

    # Calificar o predecir ("¿eso es legal?", "¿es delito?", "¿voy a ganar?"): respuesta fija, sin IA.
    if pide_calificar(req.pregunta):
        return ExplicarResponse(respuesta=respuesta_sin_calificar(req.card), nuevo_caso=False, seccion="puertas",
                                acciones=[Accion(tipo="ir", destino="puertas"), Accion(tipo="resaltar", destino="puertas")])

    # R4: un acto de la persona (impugnar la tutela): término verificado y enlace de radicación, sin IA.
    if propia := accion_propia.detectar(req.pregunta):
        extra = [Accion(tipo="abrir_enlace", datos={"url": propia.radicacion.url, "titulo": propia.radicacion.nombre})] \
            if propia.radicacion else []
        fuentes = [FuenteOficial(titulo=propia.norma, url=propia.norma_url, tipo="norma")] if propia.norma_url else []
        return ExplicarResponse(respuesta=accion_propia.texto(propia), nuevo_caso=False, seccion="puertas",
                                fuentes=fuentes, acciones=extra)

    # Mecanismos ("¿qué es una tutela?"): información de la base, con sus fuentes oficiales, sin IA.
    if mec := primer_nivel.mecanismo_de(req.pregunta):
        datos = primer_nivel.mecanismos()["mecanismos"][mec]
        return ExplicarResponse(respuesta=f"{datos['texto'].strip()} {primer_nivel.AVISO}", nuevo_caso=False,
                                seccion="explicacion", fuentes=[FuenteOficial(**f) for f in primer_nivel.fuentes_de(datos["normas"])])

    # Avance del caso: la ruta cambia de puerta; no es una pregunta para el modelo.
    # Con un acuerdo sin tipo ("quedamos en…"), primero se pregunta qué tipo de acuerdo fue (fase 3, punto 8); la
    # respuesta llega en la pregunta siguiente y se lee junto con la anterior.
    previa = req.historial[-1].pregunta if req.historial and req.historial[-1].respuesta == avance.PREGUNTA_ACUERDO else ""
    texto_avance = f"{previa}. {req.pregunta}" if previa else req.pregunta
    if avance.pregunta_tipo_acuerdo(texto_avance):
        return ExplicarResponse(respuesta=avance.PREGUNTA_ACUERDO, nuevo_caso=False, seccion="puertas")
    paso = avance.detectar(texto_avance)
    if paso and paso != req.card.etapa and (siguientes := avance.puertas_siguientes(get_store(), req.card.si_no_hay_acuerdo)):
        puertas = " o ".join(p.nombre.split(" (")[0].lower() for p in siguientes)
        return ExplicarResponse(respuesta=f"Entiendo: {avance.DICHO[paso]}. Entonces tu siguiente puerta es {puertas}. Te actualizo la ruta.",
                                nuevo_caso=False, rehacer_ruta=True, seccion="puertas",
                                acciones=[Accion(tipo="rehacer_ruta"), Accion(tipo="ir", destino="puertas")])

    habla = f"{req.habla or 'neutro'}; trato: {req.trato}"
    llm = get_llm()
    if fuentes_mcp.pide_fuentes(req.pregunta) and fuentes_mcp.disponible() and hasattr(llm, "client"):
        # Lo que ya se respondió con Croma para este tema se responde de la base, sin volver a buscar.
        cache, clave = get_redis(), _clave_fuentes(req.card, req.pregunta, req.via != "texto")
        if cache and (hit := await cache.get_json(clave)):
            return ExplicarResponse(respuesta=hit["respuesta"], nuevo_caso=False, seccion="explicacion",
                                    fuentes=[FuenteOficial(**f) for f in hit["fuentes"]])
        try:
            texto, encontradas = await fuentes_mcp.explicar(llm, req.card, req.pregunta,
                                                           [t.model_dump() for t in req.historial[-6:]],
                                                           voice=req.via != "texto", habla=habla)
            respuesta = verify_log.afirmativo(_verificada(texto, _con_fuentes(req.card, encontradas)))
            if req.via != "texto":
                respuesta = " ".join(_FRASE.split(respuesta)[:4])
            if respuesta:
                citadas = fuentes_mcp.citadas(respuesta, encontradas)
                if cache:
                    await cache.set_json(clave, {"respuesta": respuesta, "fuentes": [f.model_dump() for f in citadas]}, RESPUESTAS_TTL_S)
                return ExplicarResponse(respuesta=respuesta, nuevo_caso=False, seccion="explicacion", fuentes=citadas,
                                        acciones=accs)
        except LLMError:
            pass  # sin Croma o sin respuesta: se responde con la tarjeta, como cualquier pregunta
    try:
        out = await llm.explain(req.card, req.pregunta, [t.model_dump() for t in req.historial[-6:]],
                                      voice=req.via != "texto", habla=habla)
    except LLMError:
        return JSONResponse({"detail": NO_PUDE}, status_code=503)
    respuesta = verify_log.afirmativo(_verificada(out.respuesta, req.card))
    if req.via != "texto":  # para escuchar: como mucho 4 frases, aunque el modelo se alargue
        respuesta = " ".join(_FRASE.split(respuesta)[:4])
    if not respuesta:
        return JSONResponse({"detail": NO_PUDE}, status_code=503)
    seccion = None if out.nuevo_caso else out.seccion
    if out.nuevo_caso:
        accs = [Accion(tipo="nuevo_caso")]
    elif not accs and seccion and seccion != "explicacion":  # la respuesta tiene un lugar en "Tus puertas": llevar ahí
        accs = [Accion(tipo="ir", destino="puertas"), Accion(tipo="resaltar", destino=seccion)]
    return ExplicarResponse(respuesta=respuesta, nuevo_caso=out.nuevo_caso, seccion=seccion, acciones=accs)
