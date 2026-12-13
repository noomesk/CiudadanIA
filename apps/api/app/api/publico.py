"""Métricas ciudadanas: datos abiertos y agregados para las entidades y el Ministerio de Justicia (contrato 1.12.0).

- GET /v1/publico/metricas/{resumen,series,entidades,materias,municipios,mapa}: sin clave, CORS abierto, caché corta
  y límite por IP. Solo agregados con supresión de celdas pequeñas (app/observability/agregados.py).
- POST /v1/metricas/eventos: el front reporta clics en el mapa o en una sede, "Tus puertas" y llamadas.
Guía: docs/metricas-ciudadanas.md (para entidades) y docs/guia-front-metricas.md (para el front).
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.api.security import client_ip, origin_allowed, sessions
from app.config import get_settings
from app.observability import agregados
from app.observability.agregados import TIPOS_INTERACCION, Filtros
from app.observability.almacen import BOGOTA, get_almacen
from app.observability.anonymize import hash_session
from app.observability.campos import REGLAS
from app.observability.clickhouse import get_interaction_sink

router = APIRouter(prefix="/v1/publico/metricas", tags=["métricas públicas"])
eventos_router = APIRouter(prefix="/v1/metricas", tags=["métricas públicas"])

MAX_DIAS = 366
MUCHAS = "Muchas consultas seguidas desde la misma red. Espera un minuto."
SIN_DATOS = "Las métricas no están disponibles en este momento. Inténtalo en unos minutos."
NOTA = ("Datos agregados y anónimos. Ningún conteo menor que k_minimo se publica: sale como \"<k\" o junto en "
        "\"otros\". Una consulta es un turno de conversación; una persona puede hacer varias. Ver "
        "docs/metricas-ciudadanas.md.")
_cache: dict[tuple, tuple[float, Any]] = {}

Conteo = Annotated[int | str, Field(description='Entero, o "<5" (en general "<k") si es menor que k: suprimido')]


# ---------------------------------------------------------------- modelos (OpenAPI)

class Meta(BaseModel):
    desde: date
    hasta: date
    filtros: dict[str, Any] = Field(description="Filtros aplicados (los que se mandaron)")
    k_minimo: int = Field(description="Ningún conteo menor se publica (5; 10 si se piden solo casos de protección: proteccion=true, regla=proteccion*, EMERGENCIA)")
    generado: datetime
    fuente: str = Field(description="local o clickhouse")
    nota: str = NOTA


class Fila(BaseModel):
    """Una fila de una lista. `otros: true` es la fila que junta las celdas pequeñas."""
    model_config = ConfigDict(extra="allow")
    otros: bool = False


class ResumenDatos(BaseModel):
    consultas: Conteo
    con_ruta: Conteo = Field(description="Turnos que terminaron con una ruta de entidades")
    con_pregunta_de_aclaracion: Conteo
    proteccion_o_emergencia: Conteo = Field(description="Sin detalle del motivo. k = 10")
    con_croma: Conteo = Field(description="Turnos que consultaron fuentes oficiales con Croma")
    con_municipio: Conteo
    por_canal: list[Fila] = Field(description="[{canal: texto|voz, consultas}]")
    por_regla_primer_nivel: list[Fila] = Field(description="[{regla, consultas}]: saludo, vago, proteccion, relato…")
    por_etapa: list[Fila] = Field(description="[{etapa: ninguna|acuerdo_incumplido|sin_acuerdo, consultas}]")


class Resumen(BaseModel):
    meta: Meta
    datos: ResumenDatos


class SerieDatos(BaseModel):
    periodo: Literal["dia", "semana", "mes"] = Field(description="Con un filtro de protección, nunca por día")
    puntos: list[Fila] = Field(description="[{inicio: AAAA-MM-DD, consultas}]; la semana empieza el lunes")


class Serie(BaseModel):
    meta: Meta
    datos: SerieDatos


class EntidadesDatos(BaseModel):
    primera: list[Fila] = Field(description="[{entidad, nombre, consultas}]: entidad en la primera puerta de la ruta")
    siguientes: list[Fila] = Field(description="[{entidad, nombre, consultas}]: entidad entre las puertas siguientes")
    pasos: list[Fila] = Field(description="[{de, de_nombre, a, a_nombre, consultas}]: primera puerta → siguiente")


class Entidades(BaseModel):
    meta: Meta
    datos: EntidadesDatos


class MateriasDatos(BaseModel):
    materias: list[Fila] = Field(description="[{materia, nombre, consultas}]: rama del derecho (FAM, LAB, PEN…)")
    submaterias: list[Fila] = Field(description="[{submateria, nombre, materia, consultas}]: código de la taxonomía")


class Materias(BaseModel):
    meta: Meta
    datos: MateriasDatos


class MunicipiosDatos(BaseModel):
    nivel: Literal["municipio", "departamento"]
    lugares: list[Fila] = Field(description="[{codigo_dane, municipio, departamento, consultas}] o "
                                            "[{departamento_codigo, departamento, consultas}]")
    sin_ubicacion: Conteo


class Municipios(BaseModel):
    meta: Meta
    datos: MunicipiosDatos


class MapaDatos(BaseModel):
    interacciones: Conteo
    por_tipo: list[Fila]
    por_entidad: list[Fila]
    por_sede: list[Fila] = Field(description="[{sede_id, nombre, entidad, entidad_nombre, codigo_dane, municipio, "
                                             "departamento, lat, lon, interacciones}]: coordenadas de la sede (pública)")
    por_municipio: list[Fila]
    lineas: list[Fila] = Field(description="[{linea, llamadas}]: líneas de atención (155, 123, 141…)")
    por_periodo: list[Fila]


class Mapa(BaseModel):
    meta: Meta
    datos: MapaDatos


# ---------------------------------------------------------------- dependencias

async def limite_ip(request: Request) -> None:
    s = get_settings()
    if not s.metricas_publicas:
        raise HTTPException(404)
    if not await sessions.under(f"metricas:{client_ip(request) or 'anon'}", s.metricas_por_minuto):
        raise HTTPException(429, MUCHAS)


def filtros(
    desde: Annotated[date | None, Query(description="AAAA-MM-DD (hora de Colombia). Por defecto, hace 29 días")] = None,
    hasta: Annotated[date | None, Query(description="AAAA-MM-DD, incluido. Por defecto, hoy")] = None,
    municipio: Annotated[str | None, Query(pattern=r"^\d{5}$", description="Código DANE del municipio")] = None,
    departamento: Annotated[str | None, Query(pattern=r"^\d{2}$", description="Código DANE del departamento")] = None,
    materia: Annotated[str | None, Query(pattern=r"^[A-Z_]{2,20}$", description="Rama: FAM, LAB, PEN, CIV…")] = None,
    submateria: Annotated[str | None, Query(pattern=r"^[A-Z0-9_]{2,20}$", description="Código: FAM01, LAB02…")] = None,
    entidad: Annotated[str | None, Query(pattern=r"^[A-Z][A-Z0-9_]{0,11}$", description="Código: COM, FIS, PER…")] = None,
    canal: Annotated[Literal["texto", "voz"] | None, Query()] = None,
    regla: Annotated[Literal[REGLAS] | None, Query(description="Regla de primer nivel")] = None,  # type: ignore[valid-type]
    proteccion: Annotated[bool | None, Query(description="Solo protección o emergencia (k = 10)")] = None,
    croma: Annotated[bool | None, Query(description="Consultó fuentes oficiales con Croma")] = None,
    etapa: Annotated[Literal["ninguna", "acuerdo_incumplido", "sin_acuerdo"] | None, Query()] = None,
) -> Filtros:
    hoy = datetime.now(BOGOTA).date()
    hasta = min(hasta or hoy, hoy)
    desde = desde or hasta - timedelta(days=29)
    if desde > hasta:
        raise HTTPException(422, "desde debe ser anterior o igual a hasta")
    if (hasta - desde).days >= MAX_DIAS:
        raise HTTPException(422, f"El rango máximo es de {MAX_DIAS} días")
    return Filtros(desde=desde, hasta=hasta, municipio=municipio, departamento=departamento, materia=materia,
                   submateria=submateria, entidad=entidad, canal=canal, regla=regla, proteccion=proteccion,
                   croma=croma, etapa=etapa)


def _k(f: Filtros) -> tuple[int, int]:
    s = get_settings()
    k = max(5, s.metricas_k_min)
    kp = max(k, s.metricas_k_proteccion)
    return (kp if f.sensible else k), kp


async def _responder(clave: tuple, f: Filtros, calcular, interacciones: bool = False) -> JSONResponse:
    s = get_settings()
    now = time.monotonic()
    if (hit := _cache.get(clave)) and now - hit[0] < s.metricas_cache_s:
        body = hit[1]
    else:
        almacen = get_almacen()
        leer = almacen.interacciones if interacciones else almacen.turnos
        rows = await asyncio.to_thread(leer, f.desde, f.hasta)
        if rows is None:
            return JSONResponse({"detail": SIN_DATOS}, status_code=503, headers={"Cache-Control": "no-store"})
        k, kp = _k(f)
        datos = await asyncio.to_thread(calcular, agregados.filtrar(rows, f), k, kp)
        meta = Meta(desde=f.desde, hasta=f.hasta, filtros=f.aplicados(), k_minimo=k,
                    generado=datetime.now(timezone.utc).replace(microsecond=0), fuente=almacen.nombre)
        body = {"meta": meta.model_dump(mode="json"), "datos": datos}
        if len(_cache) > 500:
            _cache.clear()
        _cache[clave] = (now, body)
    return JSONResponse(body, headers={"Cache-Control": f"public, max-age={s.metricas_cache_s}"})


Dep = Annotated[Filtros, Depends(filtros)]
RESPUESTAS = {429: {"description": "Límite por IP"}, 503: {"description": "Almacén de eventos sin respuesta"}}


# ---------------------------------------------------------------- endpoints GET

@router.get("/resumen", response_model=Resumen, dependencies=[Depends(limite_ip)], responses=RESPUESTAS)
async def resumen(f: Dep):
    """Totales del periodo: consultas, rutas dadas, preguntas de aclaración, protección, Croma, canal, regla de
    primer nivel y etapa del caso."""
    return await _responder(("resumen", f), f, lambda rows, k, kp: agregados.resumen(rows, k, kp))


@router.get("/series", response_model=Serie, dependencies=[Depends(limite_ip)], responses=RESPUESTAS)
async def series(f: Dep, periodo: Annotated[Literal["dia", "semana", "mes"], Query()] = "dia"):
    """Consultas por día, semana (desde el lunes) o mes. Con un filtro de protección, como mínimo por semana."""
    if f.sensible and periodo == "dia":
        periodo = "semana"
    return await _responder(("series", f, periodo), f, lambda rows, k, kp: {
        "periodo": periodo, "puntos": agregados.series(rows, f, periodo, k)})


@router.get("/entidades", response_model=Entidades, dependencies=[Depends(limite_ip)], responses=RESPUESTAS)
async def entidades(f: Dep):
    """A dónde se remite a la persona: entidades en la primera puerta, en las siguientes y los pasos entre ellas."""
    return await _responder(("entidades", f), f, lambda rows, k, kp: agregados.entidades(rows, k))


@router.get("/materias", response_model=Materias, dependencies=[Depends(limite_ip)], responses=RESPUESTAS)
async def materias(f: Dep):
    """Rama del derecho (familia, laboral, penal…) y submateria de la taxonomía."""
    return await _responder(("materias", f), f, lambda rows, k, kp: agregados.materias(rows, k, kp))


@router.get("/municipios", response_model=Municipios, dependencies=[Depends(limite_ip)], responses=RESPUESTAS)
async def municipios(f: Dep, nivel: Annotated[Literal["municipio", "departamento"], Query()] = "municipio"):
    """Consultas por municipio o por departamento (código DANE). Nunca más fino que el municipio."""
    return await _responder(("municipios", f, nivel), f, lambda rows, k, kp: agregados.municipios(rows, k, nivel))


@router.get("/mapa", response_model=Mapa, dependencies=[Depends(limite_ip)], responses=RESPUESTAS)
async def mapa(
    desde: Annotated[date | None, Query()] = None, hasta: Annotated[date | None, Query()] = None,
    municipio: Annotated[str | None, Query(pattern=r"^\d{5}$")] = None,
    departamento: Annotated[str | None, Query(pattern=r"^\d{2}$")] = None,
    entidad: Annotated[str | None, Query(pattern=r"^[A-Z][A-Z0-9_]{0,11}$")] = None,
    tipo: Annotated[Literal[TIPOS_INTERACCION] | None, Query()] = None,  # type: ignore[valid-type]
):
    """Lo que la persona toca en la app: clics en el mapa o en una sede, "Tus puertas" y llamadas a una línea.
    La sede trae su ubicación pública (municipio, departamento y coordenadas de la sede)."""
    base = filtros(desde=desde, hasta=hasta, municipio=municipio, departamento=departamento, entidad=entidad)
    f = replace(base, tipo=tipo)
    return await _responder(("mapa", f), f, lambda rows, k, kp: agregados.mapa(rows, f, k), interacciones=True)


# ---------------------------------------------------------------- POST de eventos del front

class EventoInteraccion(BaseModel):
    """Lo mínimo de una interacción. Nada de texto libre, coordenadas de la persona ni el token de sesión."""
    model_config = ConfigDict(extra="forbid")

    tipo: Literal[TIPOS_INTERACCION] = Field(description=(  # type: ignore[valid-type]
        "clic_mapa: abrió el mapa; clic_sede: tocó una sede; como_llegar: pidió la ruta a la sede; abrir_puertas: abrió "
        "\"Tus puertas\"; llamar_linea: tocó una línea (155, 123…); llamar_sede: tocó el teléfono de una sede"))
    entidad: str | None = Field(default=None, pattern=r"^[A-Z][A-Z0-9_]{0,11}$", description="Código de la puerta (COM, FIS…)")
    sede_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,24}$",
                                description="`Office.id` de la tarjeta (desde 1.12.0); si viene, la entidad y el "
                                            "municipio salen de la sede")
    codigo_dane: str | None = Field(default=None, pattern=r"^\d{5}$",
                                    description="Municipio (código DANE) de la sede o el elegido por la persona")
    linea: str | None = Field(default=None, pattern=r"^\d{3}$", description="Línea corta para llamar_linea")
    sesion: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{16,128}$",
                               description="Id anónimo de la visita (p. ej. crypto.randomUUID() en sessionStorage). "
                                           "NO el session_token. Se guarda con hash y nunca se publica")

    @model_validator(mode="after")
    def _coherente(self) -> "EventoInteraccion":
        if self.sede_id:
            hit = agregados.sede(self.sede_id)
            if not hit:
                raise ValueError("sede_id desconocida")
            code, rec = hit
            if self.entidad and self.entidad != code:
                raise ValueError("la sede no es de esa entidad")
            self.entidad = code
            if rec.get("codigo_dane"):  # el municipio de la sede (público) manda sobre el que mande el front
                self.codigo_dane = rec["codigo_dane"].zfill(5)
        if self.entidad and not agregados.entidad_existe(self.entidad):
            raise ValueError("entidad desconocida")
        if self.codigo_dane and not agregados.municipio_existe(self.codigo_dane):
            raise ValueError("codigo_dane desconocido")
        if self.tipo == "llamar_linea" and not self.linea:
            raise ValueError("llamar_linea necesita linea")
        if self.tipo != "llamar_linea" and self.linea:
            raise ValueError("linea solo va con llamar_linea")
        if self.tipo in ("clic_sede", "como_llegar", "llamar_sede") and not (self.sede_id or self.entidad):
            raise ValueError(f"{self.tipo} necesita sede_id o entidad")
        return self


class EventoRegistrado(BaseModel):
    registrado: bool = True


async def limite_eventos(request: Request) -> None:
    s = get_settings()
    if not s.metricas_publicas:
        raise HTTPException(404)
    origin = request.headers.get("origin")
    if origin is not None and not origin_allowed(origin):
        raise HTTPException(403, "Origen no permitido")
    if not await sessions.under(f"metricas-ev:{client_ip(request) or 'anon'}", s.metricas_eventos_por_minuto):
        raise HTTPException(429, MUCHAS)


@eventos_router.post("/eventos", status_code=202, response_model=EventoRegistrado,
                     dependencies=[Depends(limite_eventos)],
                     responses={403: {"description": "Origen no permitido"}, 429: {"description": "Límite por IP"}})
async def registrar_evento(ev: EventoInteraccion) -> EventoRegistrado:
    """Registra una interacción del front para las métricas públicas (ver docs/guia-front-metricas.md)."""
    get_interaction_sink().emit({
        "ts": datetime.now(timezone.utc).isoformat(), "tipo": ev.tipo, "entidad": ev.entidad or "",
        "sede_id": ev.sede_id or "", "codigo_dane": ev.codigo_dane or "",
        "departamento": (ev.codigo_dane or "")[:2], "linea": ev.linea or "",
        "session_hash": hash_session(f"front:{ev.sesion}") if ev.sesion else "",
    })
    return EventoRegistrado()


def limpiar_cache() -> None:
    _cache.clear()
