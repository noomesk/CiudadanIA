"""Sumideros de eventos anonimizados: JSONL local (por defecto), ClickHouse o ninguno."""
from __future__ import annotations

import json
import logging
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
    def __init__(self, url: str, user: str, password: str) -> None:
        self.url, self.auth = url.rstrip("/"), (user, password)
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="clickhouse")  # no bloquea la respuesta

    def start(self) -> None:
        """Crea la tabla sin frenar el arranque: ClickHouse Cloud puede tardar en despertar."""
        self._pool.submit(self._safe, lambda: httpx.post(
            self.url, params={"query": EVENTS_DDL}, auth=self.auth, timeout=60).raise_for_status())

    def emit(self, event: dict[str, Any]) -> None:
        self._pool.submit(self._safe, lambda: self._insert(event))

    def _insert(self, event: dict[str, Any]) -> None:
        # async_insert: ClickHouse agrupa las filas en lotes
        httpx.post(self.url, params={"query": "INSERT INTO ciudadania_events FORMAT JSONEachRow", "async_insert": 1,
                                     "wait_for_async_insert": 1, "date_time_input_format": "best_effort"},
                   content=json.dumps(event, default=str), auth=self.auth, timeout=30).raise_for_status()

    @staticmethod
    def _safe(fn) -> None:
        from app.observability import usage

        try:
            fn()
        except httpx.HTTPError as exc:  # la observabilidad nunca tumba la respuesta
            log.warning("ClickHouse no disponible: %s", type(exc).__name__)
            usage.fallback("clickhouse")
            return
        usage.ok("clickhouse")


@lru_cache
def get_sink() -> EventSink:
    s = get_settings()
    if s.observability_backend == "clickhouse" and s.clickhouse_url:
        return ClickHouseSink(s.clickhouse_url, s.clickhouse_user, s.clickhouse_password)
    if s.observability_backend == "none":
        return NullSink()
    return JsonlSink(s.events_path)
