"""Cuenta, desde que arrancó la API, cuántas veces cada servicio respondió y cuántas se usó el respaldo local.

Solo números y horas: nada de consultas, relatos, URLs ni errores.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass

SERVICES = ("postgres", "voyage", "redis", "anthropic", "jev", "croma", "clickhouse")


@dataclass
class _Count:
    ok: int = 0
    respaldo: int = 0
    ultimo_respaldo: float | None = None  # time.time()


_lock = threading.Lock()
_counts: dict[str, _Count] = {name: _Count() for name in SERVICES}


def ok(service: str) -> None:
    with _lock:
        _counts[service].ok += 1


def fallback(service: str) -> None:
    """El servicio no respondió y se usó la alternativa local (o se siguió sin él)."""
    with _lock:
        c = _counts[service]
        c.respaldo += 1
        c.ultimo_respaldo = time.time()
    from app.observability import meter

    meter.error(service)  # también en el evento del turno (tablero /monitor)


def snapshot() -> dict[str, _Count]:
    with _lock:
        return {k: _Count(v.ok, v.respaldo, v.ultimo_respaldo) for k, v in _counts.items()}


def reset() -> None:
    with _lock:
        for k in _counts:
            _counts[k] = _Count()
