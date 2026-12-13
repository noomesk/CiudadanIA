"""Medidor por turno: tokens por modelo, costo estimado y llamadas a servicios con cupo.

Cada turno (y cada enriquecimiento en segundo plano) abre su propio medidor con `start()`. Los clientes
anotan lo que gastan con `tokens()` y `call()`, y verify_log lo agrega al evento de ClickHouse.
Las tareas que se crean dentro del turno heredan el medidor (contextvars).

Precios en USD por millón de tokens (lista de Anthropic, 2026-11). Son una estimación para el tablero,
no la factura: la factura real está en la consola de Anthropic.
- La lectura de caché de Haiku 5.5 no está confirmada: se cobra como entrada normal (cota superior).
- Voyage, Jev y Croma se cuentan en llamadas y tokens, sin precio: no hay tarifa confirmada por llamada.
"""
from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any

PRICES: dict[str, dict[str, float]] = {
    "claude-haiku-5-5": {"in": 0.10, "out": 0.50, "cache_read": 0.10, "cache_write": 0.125},
    "claude-sonnet-5-5": {"in": 2.00, "out": 10.00, "cache_read": 0.10, "cache_write": 2.50},
}


@dataclass
class Meter:
    tokens: dict[str, int] = field(default_factory=dict)   # "modelo|in", "modelo|out", "modelo|cache_read"…
    calls: dict[str, int] = field(default_factory=dict)    # "croma:/co/sidn/norms-search/v1", "jev", "voyage"
    cost_usd: float = 0.0
    llm_calls: dict[str, int] = field(default_factory=dict)  # respuestas de Claude por modelo
    calls_ms: dict[str, int] = field(default_factory=dict)   # milisegundos sumados por servicio ("croma")
    calls_err: dict[str, int] = field(default_factory=dict)  # servicios que no respondieron (usage.fallback)

    def fields(self) -> dict[str, Any]:
        return {"tokens": dict(self.tokens), "calls": dict(self.calls), "cost_usd": round(self.cost_usd, 6),
                "llm_calls": dict(self.llm_calls), "calls_ms": dict(self.calls_ms), "calls_err": dict(self.calls_err)}


_current: ContextVar[Meter | None] = ContextVar("meter", default=None)


def start() -> Meter:
    m = Meter()
    _current.set(m)
    return m


def current() -> Meter | None:
    return _current.get()


def tokens(model: str, usage: Any) -> None:
    """Anota el `usage` de una respuesta de Anthropic."""
    m = _current.get()
    if m is None or usage is None:
        return
    price = PRICES.get(model, {})
    m.llm_calls[model] = m.llm_calls.get(model, 0) + 1
    for kind, attr in (("in", "input_tokens"), ("out", "output_tokens"),
                       ("cache_read", "cache_read_input_tokens"), ("cache_write", "cache_creation_input_tokens")):
        n = int(getattr(usage, attr, 0) or 0)
        if n:
            m.tokens[f"{model}|{kind}"] = m.tokens.get(f"{model}|{kind}", 0) + n
            m.cost_usd += n * price.get(kind, 0.0) / 1_000_000


def call(service: str, n: int = 1, tokens_used: int = 0) -> None:
    """Una llamada de red real (no cuenta lo que salió de la caché de Redis)."""
    m = _current.get()
    if m is None:
        return
    m.calls[service] = m.calls.get(service, 0) + n
    if tokens_used:
        m.tokens[f"{service}|in"] = m.tokens.get(f"{service}|in", 0) + tokens_used


def latency(service: str, ms: int) -> None:
    """Tiempo de una llamada de red (se suma por turno; el tablero lo divide por las llamadas)."""
    m = _current.get()
    if m is not None:
        m.calls_ms[service] = m.calls_ms.get(service, 0) + max(0, int(ms))


def error(service: str) -> None:
    """El servicio no respondió en este turno (lo anota usage.fallback)."""
    m = _current.get()
    if m is not None:
        m.calls_err[service] = m.calls_err.get(service, 0) + 1
