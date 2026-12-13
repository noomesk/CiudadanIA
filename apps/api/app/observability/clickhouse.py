"""Sumideros de eventos anonimizados: JSONL local (por defecto), ClickHouse o ninguno.

Dos tablas: `ciudadania_events` (un evento por turno, más curaduría, enriquecimiento, voz y explicar) y
`ciudadania_interacciones` (lo que reporta el front: clics en el mapa, en una sede, "Tus puertas", llamadas).
En local van a var/events.jsonl y var/interacciones.jsonl."""
from __future__ import annotations

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

import httpx

from app.config import get_settings

log = logging.getLogger(__name__)

EVENTS_DDL = """
CREATE TABLE IF NOT EXISTS ciudadania_events (
    ts               DateTime64(3, 'America/Bogota'),
    session_hash     String,
    channel          LowCardinality(String),
    mode             LowCardinality(String),
    llm_provider     LowCardinality(String),
    triage_triggered Bool,
    triage_reasons   Array(String),
    submateria_id    LowCardinality(String),
    rama             LowCardinality(String),
    certeza          LowCardinality(String),
    primary_doors    Array(String),
    referred         Bool,
    clarify_count    UInt8,
    has_location     Bool,
    codigo_dane      LowCardinality(String),
    has_office       Bool,
    rules_applied    Array(String),
    rules_version    String,
    verify_dropped   UInt16,
    jev_fit          Nullable(Float32),
    procedures_count UInt8,
    tipo             LowCardinality(String),
    foto             Bool,
    error_code       LowCardinality(String),
    latency_ms       Map(String, UInt32)
) ENGINE = MergeTree ORDER BY (ts, submateria_id)
"""

# Columnas agregadas después (métricas): la tabla en la nube ya existe, así que se agregan si faltan.
EVENTS_COLUMNS = [
    "via LowCardinality(String) DEFAULT ''",
    "tokens Map(String, UInt32)",           # "modelo|in", "modelo|out", "modelo|cache_read", "voyage|in"
    "calls Map(String, UInt16)",            # llamadas de red reales: "croma:/co/...", "jev", "voyage"
    "cost_usd Float64 DEFAULT 0",           # estimado con los precios de app/observability/meter.py
    "conciliacion Bool DEFAULT false",      # la tarjeta mostró dónde conciliar gratis
    "canales UInt8 DEFAULT 0",              # canales en línea en la primera puerta
    "resultado LowCardinality(String) DEFAULT ''",  # enriquecimiento: caso_nuevo, version_nueva, sin_fuente_oficial…
    # Métricas ciudadanas (contrato 1.12.0, app/observability/campos.py)
    "other_doors Array(String)",                    # puertas siguientes de la ruta
    "materia LowCardinality(String) DEFAULT ''",     # rama de la taxonomía (FAM, LAB, PEN…)
    "departamento LowCardinality(String) DEFAULT ''",  # 2 dígitos del código DANE
    "ubicacion LowCardinality(String) DEFAULT ''",   # dane | coordenadas (municipio más cercano) | ''
    "canal LowCardinality(String) DEFAULT ''",       # texto | voz
    "primer_nivel LowCardinality(String) DEFAULT ''",  # regla de primer nivel
    "croma Bool DEFAULT false",
    "proteccion Bool DEFAULT false",
    "etapa LowCardinality(String) DEFAULT ''",
    "contraparte_rol LowCardinality(String) DEFAULT ''",
    "acciones Array(String)",
    "llm_calls Map(String, UInt16)",                # respuestas de Claude por modelo
    "calls_ms Map(String, UInt32)",                 # ms sumados por servicio
    "calls_err Map(String, UInt16)",                # servicios que no respondieron
]

INTERACCIONES_DDL = """
CREATE TABLE IF NOT EXISTS ciudadania_interacciones (
    ts           DateTime64(3, 'America/Bogota'),
    tipo         LowCardinality(String),
    entidad      LowCardinality(String),
    sede_id      String,
    codigo_dane  LowCardinality(String),
    departamento LowCardinality(String),
    linea        LowCardinality(String),
    session_hash String
) ENGINE = MergeTree ORDER BY (ts, tipo)
"""


class EventSink(Protocol):
    def emit(self, event: dict[str, Any]) -> None: ...


class NullSink:
    def emit(self, event: dict[str, Any]) -> None:
        return None


class JsonlSink:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def emit(self, event: dict[str, Any]) -> None:
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")


class ClickHouseSink:
    # ClickHouse Cloud se duerme sin uso: la primera petición tras despertar puede fallar. Se reintenta con estas
    # esperas (segundos) antes de contarlo como respaldo; si no, /v1/servicios queda "degradado" tras cada arranque.
    ESPERAS_DDL: tuple[float, ...] = (2.0, 5.0, 15.0)
    ESPERAS_INSERT: tuple[float, ...] = (1.0, 3.0)

    def __init__(self, url: str, user: str, password: str, table: str = "ciudadania_events",
                 ddl: str = EVENTS_DDL, columns: list[str] | None = None) -> None:
        self.url, self.auth = url.rstrip("/"), (user, password)
        self.table, self.ddl = table, ddl
        self.columns = EVENTS_COLUMNS if columns is None else columns
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="clickhouse")  # no bloquea la respuesta

    def start(self) -> None:
        """Crea la tabla sin frenar el arranque: ClickHouse Cloud puede tardar en despertar."""
        def ddl() -> None:
            for q in [self.ddl, *(f"ALTER TABLE {self.table} ADD COLUMN IF NOT EXISTS {c}" for c in self.columns)]:
                httpx.post(self.url, params={"query": q}, auth=self.auth, timeout=60).raise_for_status()

        self._pool.submit(self._safe, ddl, self.ESPERAS_DDL)

    def emit(self, event: dict[str, Any]) -> None:
        self._pool.submit(self._safe, lambda: self._insert(event), self.ESPERAS_INSERT)

    def _insert(self, event: dict[str, Any]) -> None:
        # async_insert: ClickHouse agrupa las filas en lotes
        # input_format_skip_unknown_fields: si la columna nueva aún no existe, la fila entra igual sin ese campo
        httpx.post(self.url, params={"query": f"INSERT INTO {self.table} FORMAT JSONEachRow", "async_insert": 1,
                                     "wait_for_async_insert": 1, "date_time_input_format": "best_effort",
                                     "input_format_skip_unknown_fields": 1},
                   content=json.dumps(event, default=str), auth=self.auth, timeout=30).raise_for_status()

    @staticmethod
    def _safe(fn, esperas: tuple[float, ...] = ()) -> None:
        from app.observability import usage

        for intento in range(len(esperas) + 1):
            try:
                fn()
            except httpx.HTTPError as exc:  # la observabilidad nunca tumba la respuesta
                if intento < len(esperas):
                    time.sleep(esperas[intento])  # corre en el hilo de ClickHouse, no en el de la respuesta
                    continue
                log.warning("ClickHouse no disponible: %s", type(exc).__name__)
                usage.fallback("clickhouse")
                return
            usage.ok("clickhouse")
            return


@lru_cache
def get_sink() -> EventSink:
    s = get_settings()
    if s.observability_backend == "clickhouse" and s.clickhouse_url:
        return ClickHouseSink(s.clickhouse_url, s.clickhouse_user, s.clickhouse_password)
    if s.observability_backend == "none":
        return NullSink()
    return JsonlSink(s.events_path)


@lru_cache
def get_interaction_sink() -> EventSink:
    """Donde van los eventos de interacción del front (POST /v1/metricas/eventos)."""
    s = get_settings()
    if s.observability_backend == "clickhouse" and s.clickhouse_url:
        return ClickHouseSink(s.clickhouse_url, s.clickhouse_user, s.clickhouse_password,
                              table="ciudadania_interacciones", ddl=INTERACCIONES_DDL, columns=[])
    if s.observability_backend == "none":
        return NullSink()
    return JsonlSink(s.interacciones_path)
