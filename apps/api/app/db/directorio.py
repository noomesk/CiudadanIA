"""Directorio de entidades cruzado con la ruta: centros de conciliación y plataformas en línea.

Fuentes (data/entidades, aportadas por el equipo jurídico; no se modifican):
- centros_conciliacion_sicaac_datosgovco.json: 1.035 centros del directorio SICAAC (datos.gov.co).
  Se cruzan con nuestro directorio por municipio y departamento para tener el código DANE.
  Gratuitos: consultorios jurídicos y entidades públicas; los privados pueden cobrar según la cuantía
  (así lo dice el registro `conciliacion_extrajudicial`, campo `quienes_concilian`).
- directorio_plataformas_radicacion_ciudadania.json: 21 canales en línea por entidad.
  Su campo `usar_cuando` es borrador sin validación jurídica, así que NO decide la ruta: un canal solo se
  muestra en una puerta que las reglas ya eligieron, si su verificación es oficial, su riesgo no es alto y
  su enlace es https de gov.co.

Fuente de verdad en la base: tablas `centros_conciliacion` y `plataformas_radicacion` (migración 005),
cargadas con `scripts/cargar_entidades.py`. Si Postgres no responde, se usan los archivos.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Literal

import psycopg
from psycopg_pool import PoolTimeout
from pydantic import BaseModel, Field, ValidationError

from app.config import get_settings
from app.integrations.croma import is_official
from app.observability import usage
from app.pipeline import contacto

log = logging.getLogger(__name__)
CENTROS_FILE = "centros_conciliacion_sicaac_datosgovco.json"
PLATAFORMAS_FILE = "directorio_plataformas_radicacion_ciudadania.json"
SICAAC_URL = "https://www.sicaac.gov.co/Reportes/Directorios/Centros"
BOGOTA = "11001"

CLASES = {  # clase de SICAAC -> (clave, gratuito)
    "CONSULTORIOS JURIDICOS DE FACULTADES DE DERECHO": ("consultorio_juridico", True),
    "ENTIDADES PUBLICAS": ("entidad_publica", True),
    "PERSONA JURIDICA SIN ANIMO LUCRO": ("privado_sin_animo_lucro", False),
    "ENTIDADES DE NOTARIA": ("notaria", False),
}
CLASE_LEGIBLE = {"consultorio_juridico": "Consultorio jurídico (gratis)", "entidad_publica": "Entidad pública (gratis)",
                 "privado_sin_animo_lucro": "Centro privado (puede cobrar)", "notaria": "Notaría (puede cobrar)"}

# Plataforma -> puertas (códigos de la matriz) a las que sirve, y municipio si es local.
# Correspondencia por nombre de entidad; la prueba test_directorio verifica que cada código exista.
PUERTAS: dict[str, tuple[list[str], str | None]] = {
    "siugj_ventanilla_judicial_electronica": (["JLA"], None),
    "demanda_en_linea_bogota": (["JCM", "JFA"], BOGOTA),
    "radicacion_demandas_otras_ciudades": (["JCM", "JFA"], None),
    "supersalud_pqrd": (["SNS"], None),
    "supersalud_funcion_jurisdiccional": (["SNS"], None),
    "mintrabajo_pqrsd": (["ITR"], None),
    "mintrabajo_ventanilla_unica": (["ITR"], None),
    "mintrabajo_querella_y_conciliacion": (["ITR"], None),
    "fiscalia_recepcion_denuncias": (["FIS"], None),
    "sic_proteccion_consumidor": (["SIC"], None),
    "superfinanciera_demanda": (["SFC"], None),
    "superfinanciera_queja": (["SFC"], None),
    "superservicios_recurso_queja": (["SSP"], None),
    "procuraduria_pqrsdf": (["PRO"], None),
    "defensoria_del_pueblo": (["DEF"], None),
    "comisarias_familia_bogota": (["COM"], BOGOTA),
    "conciliacion_extrajudicial": (["CC"], None),
}


def plain(text: str | None) -> str:
    t = unicodedata.normalize("NFKD", (text or "").upper())
    t = "".join(c for c in t if not unicodedata.combining(c))
    for ch in ",.()-":
        t = t.replace(ch, " ")
    return " ".join(w for w in t.split() if w not in ("D", "C", "DC", "DISTRITO", "CAPITAL"))


class Centro(BaseModel):
    id: str = Field(pattern=r"^cc:[0-9a-f]{16}$")
    nombre: str = Field(min_length=3, max_length=300)
    clase: Literal["consultorio_juridico", "entidad_publica", "privado_sin_animo_lucro", "notaria"]
    gratuito: bool
    municipio: str
    departamento: str
    codigo_dane: str | None = Field(default=None, pattern=r"^[0-9]{5}$")
    direccion: str = ""
    telefono: str = ""
    correo: str = ""


class Plataforma(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9_]{3,60}$")
    nombre: str
    entidad: str
    puertas: list[str] = Field(default_factory=list)
    solo_dane: str | None = Field(default=None, pattern=r"^[0-9]{5}$")
    url_radicacion: str | None = Field(default=None, pattern=r"^https://")
    url_informativa: str | None = Field(default=None, pattern=r"^https://")
    costo: str = ""
    requiere_abogado: str = ""
    verificacion: Literal["oficial", "secundaria", "no_verificado"]
    riesgo_url: Literal["", "bajo", "medio", "alto"] = ""
    verificado_en: str = ""
    datos: dict

    @property
    def mostrable(self) -> bool:
        """Solo lo comprobado en la página oficial, sin riesgo alto y con enlace gov.co."""
        url = self.url_radicacion or self.url_informativa
        return self.verificacion == "oficial" and self.riesgo_url != "alto" and is_official(url)


class DaneIndex:
    """Municipio y departamento -> código DANE, con los nombres de nuestro directorio."""

    def __init__(self, directorio: dict[str, dict]) -> None:
        self.exact: dict[tuple[str, str], str] = {}
        self.by_dep: dict[str, list[tuple[str, str]]] = defaultdict(list)
        self.by_mun: dict[str, set[str]] = defaultdict(set)
        for code, row in directorio.items():
            mun, dep = plain(row.get("municipio")), plain(row.get("departamento"))
            self.exact[(mun, dep)] = code
            self.by_dep[dep].append((mun, code))
            self.by_mun[mun].add(code)

    def code(self, municipio: str, departamento: str = "") -> str | None:
        mun, dep = plain(municipio), plain(departamento)
        if code := self.exact.get((mun, dep)):
            return code
        if not dep and len(self.by_mun.get(mun, ())) == 1:
            return next(iter(self.by_mun[mun]))
        # "CALI" en "SANTIAGO DE CALI", "CARTAGENA" en "CARTAGENA DE INDIAS": mismo departamento y un único candidato
        found = [c for m, c in self.by_dep.get(dep, []) if f" {mun} " in f" {m} " or f" {m} " in f" {mun} "]
        return found[0] if len(found) == 1 else None


def _text(v: object) -> str:
    if isinstance(v, bool):
        return "sí" if v else "no"
    return "" if v is None else " ".join(str(v).split())


def _no_record(v: str) -> str:
    return "" if plain(v) in ("SIN REGISTRO", "NO REGISTRA", "N A") else v


def centros_from_json(path: Path, dane: DaneIndex) -> list[Centro]:
    out: dict[str, Centro] = {}  # el dataset repite filas idénticas (mismo centro y dirección): una por centro
    for r in json.loads(path.read_text(encoding="utf-8")):
        clase, gratis = CLASES[plain(r["clase_centro"])]
        key = "|".join(plain(r.get(k)) for k in ("nombre", "direcci_n_centro", "ciudad", "departamento"))
        cid = "cc:" + hashlib.sha256(key.encode()).hexdigest()[:16]
        out.setdefault(cid, Centro(
            id=cid, nombre=_text(r["nombre"]), clase=clase,
            gratuito=gratis, municipio=_text(r["ciudad"]), departamento=_text(r["departamento"]),
            codigo_dane=dane.code(r["ciudad"], r["departamento"]), direccion=_no_record(_text(r.get("direcci_n_centro"))),
            telefono=_no_record(_text(r.get("tel_fono_centro"))), correo=_no_record(_text(r.get("correo_centro")))))
    return list(out.values())


def plataformas_from_json(path: Path) -> list[Plataforma]:
    out = []
    for r in json.loads(path.read_text(encoding="utf-8"))["plataformas"]:
        puertas, solo = PUERTAS.get(r["id"], ([], None))
        out.append(Plataforma(
            id=r["id"], nombre=_text(r["nombre"]), entidad=_text(r["entidad"]), puertas=puertas, solo_dane=solo,
            url_radicacion=r.get("url_radicacion"), url_informativa=r.get("url_informativa"),
            costo=_text(r.get("costo")), requiere_abogado=_text(r.get("requiere_abogado")),
            verificacion=r.get("verificacion") or "no_verificado", riesgo_url=r.get("riesgo_url") or "",
            verificado_en=_text(r.get("verificado_en")), datos=r))
    return out


class Directorio:
    def __init__(self, centros: list[Centro], plataformas: list[Plataforma], origen: str) -> None:
        self.origen = origen
        self.centros = centros
        self.plataformas = plataformas
        self.by_dane: dict[str, list[Centro]] = defaultdict(list)
        for c in centros:
            if c.codigo_dane:
                self.by_dane[c.codigo_dane].append(c)
        self.by_door: dict[str, list[Plataforma]] = defaultdict(list)
        for p in plataformas:
            for code in p.puertas:
                self.by_door[code].append(p)

    def canales(self, door: str, codigo_dane: str | None) -> list[Plataforma]:
        """Canales en línea de una puerta, los de menor riesgo primero. Los locales, solo en su municipio."""
        rank = {"bajo": 0, "medio": 1, "": 2}
        found = [p for p in self.by_door.get(door, []) if p.mostrable and p.id != "conciliacion_extrajudicial"
                 and (p.solo_dane is None or p.solo_dane == codigo_dane)]
        unique: dict[str, Plataforma] = {}  # dos registros pueden llevar al mismo enlace (MinTrabajo): uno por enlace
        for p in sorted(found, key=lambda p: rank.get(p.riesgo_url, 3)):
            unique.setdefault(p.url_radicacion or p.url_informativa or p.id, p)
        return list(unique.values())[:2]

    def centros_en(self, codigo_dane: str | None) -> list[Centro]:
        """Centros del municipio, los gratuitos primero."""
        return sorted(self.by_dane.get(codigo_dane or "", []), key=lambda c: (not c.gratuito, c.clase, c.nombre))


_current: Directorio | None = None
_loaded_at = 0.0
REFRESH_S = 600


def _dir() -> Path:
    return get_settings().data_dir / "entidades"


def from_files() -> Directorio:
    from app.db.local_store import get_store

    dane = DaneIndex(get_store().directorio)
    return Directorio(centros_from_json(_dir() / CENTROS_FILE, dane), plataformas_from_json(_dir() / PLATAFORMAS_FILE), "json")


def _from_db() -> Directorio | None:
    from app.db.postgres import get_pool

    with get_pool().connection() as conn:
        centros = conn.execute(f"select {', '.join(Centro.model_fields)} from centros_conciliacion").fetchall()
        plats = conn.execute(f"select {', '.join(Plataforma.model_fields)} from plataformas_radicacion").fetchall()
    if not centros or not plats:
        return None
    return Directorio([Centro(**r) for r in centros], [Plataforma(**r) for r in plats], "postgres")


def _uses_db() -> bool:
    s = get_settings()
    return s.db_backend == "postgres" and bool(s.database_url)


def load() -> Directorio:
    global _current, _loaded_at
    if _uses_db():
        try:
            if found := _from_db():
                usage.ok("postgres")
                _current, _loaded_at = found, time.monotonic()
                return found
            log.warning("Directorio de entidades vacío en la base: se usan los archivos. Corra scripts/cargar_entidades.py")
        except (psycopg.Error, PoolTimeout, ValidationError) as exc:
            log.warning("Directorio de entidades no disponible en la base: %s", type(exc).__name__)
            usage.fallback("postgres")
    _current, _loaded_at = from_files(), time.monotonic()
    return _current


_refreshing: set = set()


def current() -> Directorio:
    """Lo cargado; la primera vez lo carga. Pasados 10 minutos refresca en segundo plano, sin frenar la respuesta."""
    global _loaded_at
    if _current is None:
        return load()
    if time.monotonic() - _loaded_at > REFRESH_S:
        _loaded_at = time.monotonic()
        try:
            task = asyncio.get_running_loop().create_task(asyncio.to_thread(load))
            _refreshing.add(task)
            task.add_done_callback(_refreshing.discard)
        except RuntimeError:
            pass
    return _current


def reset() -> None:
    global _current
    _current = None


NOTA_GRATIS = ("Los consultorios jurídicos de las universidades y las entidades públicas concilian gratis; "
               "los centros privados pueden cobrar según la cuantía.")
NOTA_CONSTANCIA = "Si no hay acuerdo o la otra parte no va, le dan una constancia con la que ya puede demandar."
CONCILIA = ("requisito", "opcional", "depende")


def dane_for(codigo_dane: str | None, municipio: str | None) -> str | None:
    """El municipio de la persona: el que envió el front o, con GPS, el de la sede más cercana."""
    if codigo_dane:
        return codigo_dane
    if municipio:
        from app.db.local_store import get_store

        return DaneIndex(get_store().directorio).code(municipio)
    return None


def annotate(card, codigo_dane: str | None):
    """Canales en línea en cada puerta y, si hay que conciliar o se puede, dónde hacerlo gratis cerca."""
    from app.schemas.models import Canal, CentroConciliacion, ConciliacionInfo, RouteCard

    assert isinstance(card, RouteCard)
    d = current()
    dane = dane_for(codigo_dane, card.sede.municipio if card.sede else None)

    def door(x):
        canales = [Canal(nombre=p.nombre, url=p.url_radicacion or p.url_informativa,
                         tipo="radicar" if p.url_radicacion else "informacion", costo=p.costo,
                         requiere_abogado=p.requiere_abogado, verificado_en=p.verificado_en)
                   for p in d.canales(x.codigo, dane)]
        return x.model_copy(update={"en_linea": canales}) if canales else x

    update = {"primera_puerta": [door(x) for x in card.primera_puerta], "otras_puertas": [door(x) for x in card.otras_puertas]}
    requisito = (card.conciliacion_previa or "").strip().lower()
    if requisito in CONCILIA:
        here = d.centros_en(dane)
        free = [c for c in here if c.gratuito]
        nota = " ".join(filter(None, [NOTA_GRATIS, NOTA_CONSTANCIA if requisito == "requisito" else "",
                                      "" if dane else "Comparta su municipio para ver los centros cercanos."]))
        update["conciliacion"] = ConciliacionInfo(
            requisito=requisito, municipio=here[0].municipio if here else "",
            gratuitos=[CentroConciliacion(nombre=c.nombre, tipo=CLASE_LEGIBLE[c.clase], gratuito=True,
                                          direccion=c.direccion, telefono=contacto.texto_vigente(c.telefono, dane), correo=c.correo,
                                          telefonos=contacto.telefonos(c.telefono, dane), correo_url=contacto.correo_url(c.correo))
                       for c in free[:3]],
            total_en_municipio=len(here), gratuitos_en_municipio=len(free), nota=nota, directorio_url=SICAAC_URL)
    return card.model_copy(update=update)
