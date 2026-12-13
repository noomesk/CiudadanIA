"""Lectura de los eventos para las métricas: JSONL local (var/*.jsonl) o ClickHouse.

Los dos devuelven filas con la misma forma (`normalizar`), así que la agregación y la supresión de celdas pequeñas
(app/observability/agregados.py y tablero.py) es una sola y se prueba sin ClickHouse.

- `turnos(desde, hasta)`: celdas de turnos de personas con su conteo `_n`. En ClickHouse se agrupan allá (GROUP BY),
  sin el hash de sesión: lo público nunca lo necesita.
- `interacciones(desde, hasta)`: celdas de los eventos del front (clics, llamadas).
- `filas(horas)`: filas completas para el tablero interno /monitor (con el hash de sesión, que no sale de ahí).
"""
from __future__ import annotations

import json
import logging
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx

from app.config import get_settings
from app.observability import campos

log = logging.getLogger(__name__)
BOGOTA = timezone(timedelta(hours=-5), "America/Bogota")  # sin horario de verano: no hace falta tzdata
MAX_FILAS = 200_000

_LISTAS = ("primary_doors", "other_doors", "rules_applied", "acciones", "triage_reasons")
_MAPAS = ("latency_ms", "tokens", "calls", "calls_ms", "calls_err", "llm_calls")


def hora_bogota(ts: Any) -> datetime | None:
    """ISO con zona (JSONL, UTC) o "AAAA-MM-DD hh:mm:ss.fff" de ClickHouse (hora de Bogotá)."""
    if isinstance(ts, datetime):
        dt = ts
    else:
        try:
            dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=BOGOTA)
    return dt.astimezone(BOGOTA)


def normalizar(row: dict[str, Any]) -> dict[str, Any]:
    """Completa una fila (vieja o nueva, local o de ClickHouse) con los campos de métricas y su día en Bogotá."""
    r = dict(row)
    for k in _LISTAS:
        r[k] = list(r.get(k) or [])
    for k in _MAPAS:
        r[k] = {str(a): (b or 0) for a, b in (r.get(k) or {}).items()}
    r["mode"] = r.get("mode") or ""
    r["submateria_id"] = r.get("submateria_id") or ""
    r["codigo_dane"] = r.get("codigo_dane") or ""
    r["etapa"] = r.get("etapa") or ""
    r["contraparte_rol"] = r.get("contraparte_rol") or ""
    r["clarify_count"] = int(r.get("clarify_count") or (1 if r.get("pregunta") else 0))
    r["error_code"] = r.get("error_code") or ""
    r["resultado"] = r.get("resultado") or ""
    r["tipo"] = r.get("tipo") or ""
    r["cost_usd"] = float(r.get("cost_usd") or 0)
    if r.pop("croma_llamada", False):
        r["croma"] = True
    r.update(campos.derivar(r))
    if "ts" in r:
        r["ts"] = hora_bogota(r["ts"])
    if not r.get("dia") and r.get("ts"):
        r["dia"] = r["ts"].date().isoformat()
    r["_n"] = int(r.get("_n") or 1)
    return r


def es_turno(r: dict[str, Any]) -> bool:
    return r.get("mode") not in campos.MODOS_NO_TURNO


# ---------------------------------------------------------------- local (JSONL)

_cache: dict[Path, tuple[tuple[int, int], list[dict[str, Any]]]] = {}
_lock = threading.Lock()


def _leer(path: Path) -> list[dict[str, Any]]:
    """Lee y normaliza el archivo; se vuelve a leer solo si cambió."""
    try:
        st = path.stat()
    except OSError:
        return []
    firma = (st.st_mtime_ns, st.st_size)
    with _lock:
        if (hit := _cache.get(path)) and hit[0] == firma:
            return hit[1]
    filas = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            try:
                filas.append(normalizar(json.loads(line)))
            except (ValueError, TypeError, AttributeError):
                continue
    with _lock:
        _cache[path] = (firma, filas)
    return filas


def _en_rango(filas: list[dict[str, Any]], desde: date, hasta: date) -> list[dict[str, Any]]:
    d0, d1 = desde.isoformat(), hasta.isoformat()
    return [r for r in filas if r.get("dia") and d0 <= r["dia"] <= d1]


class Local:
    nombre = "local"

    def __init__(self, eventos: Path, interacciones: Path) -> None:
        self.eventos, self.inter = eventos, interacciones

    def turnos(self, desde: date, hasta: date) -> list[dict[str, Any]]:
        return [r for r in _en_rango(_leer(self.eventos), desde, hasta) if es_turno(r)]

    def interacciones(self, desde: date, hasta: date) -> list[dict[str, Any]]:
        return _en_rango(_leer(self.inter), desde, hasta)

    def filas(self, horas: int) -> list[dict[str, Any]] | None:
        desde = datetime.now(BOGOTA) - timedelta(hours=horas)
        return [r for r in _leer(self.eventos) if r.get("ts") and r["ts"] >= desde]


class Vacio:
    """OBSERVABILITY_BACKEND=none: no se guarda nada, así que no hay nada que contar."""
    nombre = "ninguno"

    def turnos(self, desde: date, hasta: date) -> list[dict[str, Any]]:
        return []

    def interacciones(self, desde: date, hasta: date) -> list[dict[str, Any]]:
        return []

    def filas(self, horas: int) -> list[dict[str, Any]] | None:
        return []


# ---------------------------------------------------------------- ClickHouse

_NO_TURNO = ", ".join(f"'{m}'" for m in campos.MODOS_NO_TURNO)
SQL_TURNOS = f"""
SELECT toString(toDate(ts, 'America/Bogota')) AS dia, mode, via, submateria_id, materia, primary_doors, other_doors,
       codigo_dane, departamento, rules_applied, triage_triggered, primer_nivel, canal, croma, proteccion, etapa,
       contraparte_rol, acciones, tipo, clarify_count > 0 AS pregunta,
       arrayExists(k -> startsWith(k, 'croma:'), mapKeys(calls)) AS croma_llamada, count() AS _n
FROM ciudadania_events
WHERE toDate(ts, 'America/Bogota') BETWEEN {{desde:Date}} AND {{hasta:Date}} AND mode NOT IN ({_NO_TURNO})
GROUP BY dia, mode, via, submateria_id, materia, primary_doors, other_doors, codigo_dane, departamento, rules_applied,
         triage_triggered, primer_nivel, canal, croma, proteccion, etapa, contraparte_rol, acciones, tipo, pregunta,
         croma_llamada
LIMIT {MAX_FILAS}"""
SQL_INTERACCIONES = f"""
SELECT toString(toDate(ts, 'America/Bogota')) AS dia, tipo, entidad, sede_id, codigo_dane, departamento, linea,
       count() AS _n
FROM ciudadania_interacciones
WHERE toDate(ts, 'America/Bogota') BETWEEN {{desde:Date}} AND {{hasta:Date}}
GROUP BY dia, tipo, entidad, sede_id, codigo_dane, departamento, linea
LIMIT {MAX_FILAS}"""
# El alias "ts" (texto) taparía la columna: el filtro y el orden van sobre e.ts (DateTime).
SQL_FILAS = f"""
SELECT toString(e.ts) AS ts, session_hash, mode, via, channel, submateria_id, rama, materia, primary_doors, other_doors,
       codigo_dane, departamento, rules_applied, triage_triggered, primer_nivel, canal, croma, proteccion, etapa,
       contraparte_rol, acciones, clarify_count, error_code, latency_ms, tokens, calls, calls_ms, calls_err, llm_calls,
       cost_usd, resultado, tipo
FROM ciudadania_events AS e WHERE e.ts >= now() - INTERVAL {{h:UInt32}} HOUR
ORDER BY e.ts LIMIT {MAX_FILAS}"""


class ClickHouse:
    nombre = "clickhouse"

    def __init__(self, url: str, user: str, password: str) -> None:
        self.url, self.auth = url.rstrip("/"), (user, password)

    def _query(self, sql: str, **params: Any) -> list[dict[str, Any]] | None:
        try:
            r = httpx.post(self.url, auth=self.auth, timeout=30, params={
                "query": sql + " FORMAT JSON", "output_format_json_quote_64bit_integers": 0,
                **{f"param_{k}": v for k, v in params.items()}})
            r.raise_for_status()
            return r.json()["data"]
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            log.warning("Métricas: ClickHouse sin respuesta: %s", type(exc).__name__)
            return None

    def turnos(self, desde: date, hasta: date) -> list[dict[str, Any]] | None:
        rows = self._query(SQL_TURNOS, desde=desde.isoformat(), hasta=hasta.isoformat())
        return None if rows is None else [normalizar(r) for r in rows]

    def interacciones(self, desde: date, hasta: date) -> list[dict[str, Any]] | None:
        rows = self._query(SQL_INTERACCIONES, desde=desde.isoformat(), hasta=hasta.isoformat())
        return None if rows is None else [normalizar(r) for r in rows]

    def filas(self, horas: int) -> list[dict[str, Any]] | None:
        rows = self._query(SQL_FILAS, h=horas)
        return None if rows is None else [normalizar(r) for r in rows]


def get_almacen() -> Local | ClickHouse | Vacio:
    s = get_settings()
    if s.observability_backend == "clickhouse" and s.clickhouse_url:
        return ClickHouse(s.clickhouse_url, s.clickhouse_user, s.clickhouse_password)
    if s.observability_backend == "none":
        return Vacio()
    return Local(s.events_path, s.interacciones_path)
