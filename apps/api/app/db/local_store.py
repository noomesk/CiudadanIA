"""Almacén local: carga los JSON de data/ en memoria una sola vez.

Es el backend por defecto (DB_BACKEND=local). No modifica nada en data/.
"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import get_settings


def _load(path: Path) -> Any:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def _float(v: str | None) -> float | None:
    try:
        return float(v) if v not in (None, "") else None
    except ValueError:
        return None


def _in_colombia(lat: float | None, lon: float | None) -> bool:
    """Descarta coordenadas fuera de Colombia."""
    return lat is not None and lon is not None and -5 <= lat <= 14 and -82 <= lon <= -66


@dataclass
class LocalStore:
    data_dir: Path
    taxonomy: dict[str, Any] = field(default_factory=dict)
    submaterias: dict[str, dict[str, Any]] = field(default_factory=dict)
    ramas: dict[str, dict[str, Any]] = field(default_factory=dict)
    entidades: dict[str, dict[str, Any]] = field(default_factory=dict)
    directorio: dict[str, dict[str, Any]] = field(default_factory=dict)
    sedes_localidad: list[dict[str, Any]] = field(default_factory=list)
    sedes: dict[str, list[dict[str, Any]]] = field(default_factory=dict)  # código de puerta -> sedes
    legalapp_rutas: list[dict[str, Any]] = field(default_factory=list)
    anclas: dict[str, list[dict[str, str]]] = field(default_factory=dict)  # submateria -> sentencias ancla

    @classmethod
    def load(cls, data_dir: Path) -> "LocalStore":
        j = data_dir / "json"
        s = cls(data_dir=data_dir)
        s.taxonomy = _load(j / "taxonomia.json")
        s.submaterias = {x["id_submateria"]: x for x in s.taxonomy["submaterias"]}
        s.ramas = {x["id_rama"]: x for x in s.taxonomy["ramas"]}
        s.entidades = s.taxonomy["entidades"]
        s.directorio = {x["codigo_dane"]: x for x in _load(j / "directorio_puertas.json")}
        s.sedes_localidad = _load(j / "sedes_por_localidad.json")
        s.legalapp_rutas = _load(j / "legalapp_rutas.json")
        # Sentencias ancla de la Corte Constitucional por submateria (revisadas a mano; data/croma/tutelas_resumen.md).
        anclas = data_dir / "croma" / "tutelas_anclas.csv"
        if anclas.exists():
            with anclas.open(encoding="utf-8-sig", newline="") as fh:
                for rec in csv.DictReader(fh):
                    s.anclas.setdefault(rec["id_submateria"], []).append(rec)
        # Matriz de sedes georreferenciadas (data/geo/README.md): ya trae el código de la taxonomía.
        for part in sorted((data_dir / "geo" / "salida").glob("matriz_puntos_*.csv")):
            with part.open(encoding="utf-8-sig", newline="") as fh:
                for rec in csv.DictReader(fh):
                    lat, lon = _float(rec["lat"]), _float(rec["lon"])
                    rec["lat"], rec["lon"] = (lat, lon) if _in_colombia(lat, lon) else (None, None)
                    s.sedes.setdefault(rec["codigo_entidad"], []).append(rec)
        if not s.sedes:
            raise FileNotFoundError(f"Sin matriz de sedes en {data_dir / 'geo' / 'salida'}")
        return s

    def door_name(self, code: str) -> str:
        return self.entidades.get(code, {}).get("nombre", code)


@lru_cache
def get_store() -> LocalStore:
    return LocalStore.load(get_settings().data_dir)
