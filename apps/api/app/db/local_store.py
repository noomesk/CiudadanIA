"""Almacén local: carga los JSON de data/ en memoria una sola vez.

Es el backend por defecto (DB_BACKEND=local). No modifica nada en data/.
"""
from __future__ import annotations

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
    """Descarta coordenadas fuera de Colombia (hay errores en los datos de LegalApp)."""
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
    instituciones: list[dict[str, Any]] = field(default_factory=list)
    legalapp_rutas: list[dict[str, Any]] = field(default_factory=list)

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
        for part in sorted(j.glob("legalapp_instituciones_*.json")):
            d = _load(part)
            cols = d["columnas"]
            for row in d["filas"]:
                rec = dict(zip(cols, row))
                lat, lon = _float(rec.get("latitud")), _float(rec.get("longitud"))
                ok = _in_colombia(lat, lon)
                rec["lat"], rec["lon"] = (lat, lon) if ok else (None, None)
                s.instituciones.append(rec)
        return s

    def door_name(self, code: str) -> str:
        return self.entidades.get(code, {}).get("nombre", code)


@lru_cache
def get_store() -> LocalStore:
    return LocalStore.load(get_settings().data_dir)
