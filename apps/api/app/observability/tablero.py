"""Tablero interno de /monitor: uso y proceso, calculado en Python sobre las filas de eventos.

Funciona igual con el JSONL local y con ClickHouse (app/observability/almacen.py). Solo devuelve conteos, tiempos y
costos: el hash de sesión sirve para contar casos y nunca sale de aquí.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Any

from app.observability.almacen import BOGOTA, es_turno

ACTIVA_MIN = 30


def pct(values: list[float], q: float) -> int | None:
    """Percentil por rango más cercano (p50, p95)."""
    if not values:
        return None
    v = sorted(values)
    return int(round(v[max(0, math.ceil(q * len(v)) - 1)]))


def _top(c: Counter, clave: str, n: int = 20) -> list[dict[str, Any]]:
    return [{clave: k, "n": v} for k, v in c.most_common(n)]


def calcular(filas: list[dict[str, Any]], ahora: datetime | None = None) -> dict[str, Any]:
    ahora = ahora or datetime.now(BOGOTA)
    turnos = [r for r in filas if es_turno(r)]
    por_modo: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in filas:
        por_modo[r["mode"]].append(r)

    # Uso
    primer_turno: dict[str, datetime] = {}
    for r in turnos:
        h, ts = r.get("session_hash") or "", r.get("ts")
        if h and ts and (h not in primer_turno or ts < primer_turno[h]):
            primer_turno[h] = ts
    nuevos = Counter(ts.date().isoformat() for ts in primer_turno.values())
    por_dia = Counter(r["ts"].date().isoformat() for r in turnos if r.get("ts"))
    activas = {r.get("session_hash") for r in turnos
               if r.get("ts") and r.get("session_hash") and r["ts"] >= ahora - timedelta(minutes=ACTIVA_MIN)}

    # Proceso
    latencias: dict[str, list[int]] = defaultdict(list)
    for r in turnos:
        for paso, ms in r["latency_ms"].items():
            latencias[paso].append(ms)
    regla3 = Counter(x.split(":", 1)[1] for r in turnos for x in r["rules_applied"] if x.startswith("primer_nivel:croma"))

    # Servicios
    croma_llamadas: Counter = Counter()
    croma_ms: list[float] = []
    croma_err = 0
    tokens: Counter = Counter()
    llm: Counter = Counter()
    claude_err = 0
    costo = 0.0
    for r in filas:
        rest = 0
        for k, n in r["calls"].items():
            if k.startswith("croma:"):
                croma_llamadas[k.removeprefix("croma:")] += n
                rest += n if not k.startswith("croma:mcp:") else 0
        if rest and r["calls_ms"].get("croma"):
            croma_ms.append(r["calls_ms"]["croma"] / rest)
        croma_err += r["calls_err"].get("croma", 0)
        claude_err += r["calls_err"].get("anthropic", 0)
        for k, n in r["tokens"].items():
            tokens[k] += n
        for k, n in r["llm_calls"].items():
            llm[k] += n
        costo += r["cost_usd"]

    voz = por_modo.get("voz", [])
    voz_ms = [r["latency_ms"].get("total", 0) for r in voz if r["resultado"] in ("generado", "cache")]
    explicar = Counter(r["resultado"] or "respuesta" for r in por_modo.get("explicar", []))
    errores = Counter(r["error_code"] for r in turnos if r["error_code"])

    return {
        "uso": {
            "turnos": len(turnos),
            "casos": len(primer_turno),
            "sesiones_activas": len(activas),
            "sesiones_activas_minutos": ACTIVA_MIN,
            "casos_nuevos_por_dia": [{"dia": d, "n": nuevos[d]} for d in sorted(nuevos)],
            "turnos_por_dia": [{"dia": d, "n": por_dia[d]} for d in sorted(por_dia)],
            "por_canal": _top(Counter(r["canal"] for r in turnos), "canal"),
            "errores": _top(errores, "error_code"),
            "turnos_con_error": sum(errores.values()),
        },
        "proceso": {
            "primer_nivel": _top(Counter(r["primer_nivel"] or "sin_dato" for r in turnos), "regla"),
            "preguntas_de_aclaracion": sum(1 for r in turnos if r["clarify_count"] > 0),
            "rutas_dadas": sum(1 for r in turnos if r["primary_doors"] and not r["clarify_count"]),
            "proteccion_o_emergencia": sum(1 for r in turnos if r["proteccion"]),
            "fuera_de_alcance": sum(1 for r in turnos if r["submateria_id"] == "FUERA_DE_ALCANCE"),
            "rutas_con_etapa": _top(Counter(r["etapa"] for r in turnos if r["etapa"]), "etapa"),
            "rehacer_ruta": explicar.get("rehacer_ruta", 0),
            "explicar": _top(explicar, "resultado"),
            "croma_regla_3": _top(regla3, "resultado"),
            "materias": _top(Counter(r["materia"] or "sin_ruta" for r in turnos), "materia", 15),
            "primera_entidad": _top(Counter(d for r in turnos for d in set(r["primary_doors"])), "entidad", 15),
            "contraparte_rol": _top(Counter(r["contraparte_rol"] for r in turnos if r["contraparte_rol"]), "rol"),
            "acciones": _top(Counter(a for r in turnos for a in r["acciones"]), "accion"),
        },
        "latencias": sorted(({"paso": p, "n": len(v), "p50_ms": pct(v, .5), "p95_ms": pct(v, .95)}
                             for p, v in latencias.items()), key=lambda x: -(x["p50_ms"] or 0)),
        "croma": {
            "llamadas": sum(croma_llamadas.values()),
            "turnos_con_croma": sum(1 for r in turnos if r["croma"]),
            "errores": croma_err,
            "latencia_p50_ms": pct(croma_ms, .5), "latencia_p95_ms": pct(croma_ms, .95),
            "por_endpoint": _top(croma_llamadas, "endpoint"),
        },
        "claude": {
            "llamadas": _top(llm, "modelo"),
            "tokens": [{"modelo": k.split("|")[0], "clase": k.split("|")[1] if "|" in k else "", "total": v}
                       for k, v in sorted(tokens.items())],
            "errores": claude_err,
            "costo_usd": round(costo, 4),
        },
        "voz": {
            "audios": len(voz),
            "cache": sum(1 for r in voz if r["resultado"] == "cache"),
            "generados": sum(1 for r in voz if r["resultado"] == "generado"),
            "errores": sum(1 for r in voz if r["resultado"] not in ("generado", "cache")),
            "por_resultado": _top(Counter(r["resultado"] for r in voz), "resultado"),
            "p50_ms": pct(voz_ms, .5), "p95_ms": pct(voz_ms, .95),
            "turnos_por_voz": sum(1 for r in turnos if r["canal"] == "voz"),
        },
        "curaduria": _top(Counter(r["resultado"] or "sin_hallazgo" for r in por_modo.get("curaduria", [])), "resultado"),
        "enriquecimiento": _top(Counter(r["resultado"] or "sin_dato" for r in por_modo.get("enriquecimiento", [])),
                                "resultado"),
    }
