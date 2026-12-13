"""Qué atiende cada entidad en cada materia (matriz de materias del DANE por entidades).

Fuente de verdad en la base: tabla `matriz_materias_entidades` (migración 004), cargada con
`scripts/cargar_entidades.py`. La API la lee al arrancar y cada 10 minutos, con una consulta
parametrizada; si Postgres no responde, usa `data/json/matriz_materias_entidades.json`.
Cada fila pasa por `MatrizFila` antes de usarse, venga de donde venga.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from pathlib import Path
from typing import Literal

import psycopg
from psycopg_pool import PoolTimeout
from pydantic import BaseModel, Field, ValidationError, field_validator

from app.config import get_settings
from app.observability import usage

log = logging.getLogger(__name__)
CODE = re.compile(r"^[A-Z]{2,5}$")
REFRESH_S = 600
Rol = Literal["Primera puerta", "Aplica", "Solo orienta", "No aplica"]
COLUMNS = ("materia_id", "materia", "entidad_id", "entidad", "rol", "condicion", "base_normativa", "rutas",
           "columna_directorio")


class MatrizFila(BaseModel):
    materia_id: str = Field(pattern=CODE.pattern)
    materia: str = Field(min_length=3, max_length=80)
    entidad_id: str = Field(pattern=CODE.pattern)
    entidad: str = Field(min_length=3, max_length=120)
    rol: Rol
    condicion: str = Field(default="", max_length=300)
    base_normativa: str = Field(default="", max_length=300)
    rutas: list[str] = Field(default_factory=list)
    columna_directorio: str = ""

    @field_validator("rutas", mode="before")
    @classmethod
    def _routes(cls, v: object) -> list[str]:
        items = v.split() if isinstance(v, str) else list(v or [])
        return [r for r in items if re.fullmatch(r"R\d{2}", r)]

    @field_validator("condicion", "base_normativa", "materia", "entidad", mode="before")
    @classmethod
    def _clean(cls, v: object) -> str:
        return " ".join(str(v or "").split())


def from_json(path: Path) -> list[MatrizFila]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [MatrizFila(**{**r, "rutas": r.get("rutas_nuestras", "")}) for r in raw]


class Matriz:
    """Índices en memoria sobre las filas validadas."""

    def __init__(self, rows: list[MatrizFila], origen: str) -> None:
        self.origen = origen
        self.rows = rows
        self.by_key = {(r.materia_id, r.entidad_id): r for r in rows}
        self.by_route: dict[str, set[str]] = {}
        self.by_name: dict[str, str] = {}
        for r in rows:
            self.by_name[r.materia.lower()] = r.materia_id
            for ruta in r.rutas:
                self.by_route.setdefault(ruta, set()).add(r.materia_id)

    def materias(self, ruta: str, dane_categoria: str) -> list[str]:
        """Materias de una submateria: por su ruta (preciso) o por la categoría DANE de la rama."""
        if found := self.by_route.get(ruta):
            return sorted(found)
        names = [n.strip().lower() for n in dane_categoria.split(";")]
        return [self.by_name[n] for n in names if n in self.by_name]

    def role(self, materias: list[str], entidad_id: str) -> MatrizFila | None:
        """El rol más fuerte de la entidad en esas materias; nada si en todas 'No aplica'."""
        order = {"Primera puerta": 0, "Aplica": 1, "Solo orienta": 2}
        found = [r for m in materias if (r := self.by_key.get((m, entidad_id))) and r.rol in order]
        return min(found, key=lambda r: order[r.rol]) if found else None

    def contradicts(self, materias: list[str], entidad_id: str) -> bool:
        """La matriz dice 'No aplica' en todas las materias de la submateria: dato para curaduría."""
        rows = [self.by_key.get((m, entidad_id)) for m in materias]
        return bool(rows) and all(r is not None and r.rol == "No aplica" for r in rows)


_current: Matriz | None = None
_loaded_at = 0.0


def _json_path() -> Path:
    return get_settings().data_dir / "json" / "matriz_materias_entidades.json"


def _from_db() -> list[MatrizFila]:
    from app.db.postgres import get_pool

    with get_pool().connection() as conn:
        rows = conn.execute(f"select {', '.join(COLUMNS)} from matriz_materias_entidades "
                            "order by materia_id, entidad_id").fetchall()
    return [MatrizFila(**r) for r in rows]


def _uses_db() -> bool:
    s = get_settings()
    return s.db_backend == "postgres" and bool(s.database_url)


def load() -> Matriz:
    """Lee la base (o el JSON). Filas inválidas se descartan una por una y se avisa."""
    global _current, _loaded_at
    if _uses_db():
        try:
            rows = _from_db()
            if rows:
                usage.ok("postgres")
                _current, _loaded_at = Matriz(rows, "postgres"), time.monotonic()
                return _current
            log.warning("matriz_materias_entidades vacía: se usa el JSON. Corra scripts/cargar_entidades.py")
        except (psycopg.Error, PoolTimeout, ValidationError) as exc:
            log.warning("Matriz de entidades no disponible en la base: %s", type(exc).__name__)
            usage.fallback("postgres")
    _current, _loaded_at = Matriz(from_json(_json_path()), "json"), time.monotonic()
    return _current


def current() -> Matriz:
    """Lo cargado; la primera vez lo carga. Si pasaron 10 minutos, refresca en segundo plano."""
    if _current is None:
        return load()
    if time.monotonic() - _loaded_at > REFRESH_S:
        _schedule_refresh()
    return _current


_refreshing: set[asyncio.Task] = set()


def _schedule_refresh() -> None:
    global _loaded_at
    _loaded_at = time.monotonic()  # una sola recarga a la vez
    try:
        task = asyncio.get_running_loop().create_task(asyncio.to_thread(load))
    except RuntimeError:
        return
    _refreshing.add(task)
    task.add_done_callback(_refreshing.discard)


def reset() -> None:
    global _current, _loaded_at
    _current, _loaded_at = None, 0.0


def annotate(decision, store):
    """Pone en cada puerta lo que la matriz dice que atiende en la materia de esta submateria.
    Solo para submaterias de la taxonomía; las puertas de casos y trámites ya traen su fuente."""
    from app.schemas.models import RouteDecision  # evita import circular

    assert isinstance(decision, RouteDecision)
    sub = store.submaterias.get(decision.submateria_id)
    if not sub:
        return decision
    m = current()
    materias = m.materias(sub.get("ruta", ""), (store.ramas.get(sub.get("id_rama", "")) or {}).get("dane_categoria", ""))

    def door(d):
        if not CODE.match(d.codigo):
            return d
        if row := m.role(materias, d.codigo):
            return d.model_copy(update={"rol": row.rol, "que_atiende": row.condicion, "norma": row.base_normativa})
        if m.contradicts(materias, d.codigo):
            log.info("matriz: %s figura como 'No aplica' en %s para %s", d.codigo, materias, decision.submateria_id)
        return d

    return decision.model_copy(update={"primera_puerta": [door(d) for d in decision.primera_puerta],
                                       "otras_puertas": [door(d) for d in decision.otras_puertas]})
