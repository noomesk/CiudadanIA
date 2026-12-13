"""Tablero de prueba del equipo: métricas de ClickHouse y preguntas y respuestas redactadas de Postgres.

- GET /monitor        página sencilla (propuesta de backend; el tablero definitivo lo hace el front).
- GET /monitor/datos  los mismos datos en JSON, para el front o para un script.
Protegido con HTTP Basic (MONITOR_USER / MONITOR_PASSWORD). Sin contraseña configurada responde 404.
Nada de esto llega a la persona: no hay relatos sin redactar, ni llaves, ni datos de conexión.
"""
from __future__ import annotations

import asyncio
import logging
import secrets
from pathlib import Path
from typing import Annotated, Any

import httpx
import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from psycopg_pool import PoolTimeout

from app.config import get_settings
from app.db import turnos
from app.observability import agregados, tablero
from app.observability.almacen import BOGOTA, get_almacen
from app.observability.campos import MODOS_NO_TURNO

log = logging.getLogger(__name__)
router = APIRouter(include_in_schema=False)  # herramienta interna: fuera del contrato público
basic = HTTPBasic(auto_error=False)
HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex"}
CROMA_DAILY_LIMIT = 100  # por endpoint y por día
PAGE = Path(__file__).with_name("monitor.html")

# Turnos de personas (el enriquecimiento va aparte). {h:UInt32} es un parámetro de ClickHouse, no texto pegado.
_TURNS = ("ts >= now() - INTERVAL {h:UInt32} HOUR AND mode NOT IN ("
          + ", ".join(f"'{m}'" for m in MODOS_NO_TURNO) + ")")  # sin curaduría, enriquecimiento, voz ni explicar
QUERIES: dict[str, str] = {
    "resumen": f"""
        SELECT count() AS turnos, countIf(error_code != '') AS errores, uniqExact(session_hash) AS sesiones,
               round(sum(cost_usd), 4) AS costo_usd, round(avg(cost_usd), 5) AS costo_por_turno_usd,
               quantile(0.5)(latency_ms['total']) AS p50_ms, quantile(0.95)(latency_ms['total']) AS p95_ms,
               countIf(conciliacion) AS con_conciliacion, countIf(canales > 0) AS con_canal_en_linea,
               countIf(clarify_count > 0) AS con_pregunta, countIf(referred) AS remitidos,
               countIf(triage_triggered) AS emergencias, sum(verify_dropped) AS frases_descartadas
        FROM ciudadania_events WHERE {_TURNS}""",
    "por_via": f"SELECT via, count() AS turnos, round(avg(cost_usd), 5) AS costo_medio_usd, "
               f"quantile(0.5)(latency_ms['total']) AS p50_ms FROM ciudadania_events WHERE {_TURNS} "
               f"GROUP BY via ORDER BY turnos DESC",
    "por_tipo": f"SELECT tipo, certeza, count() AS turnos FROM ciudadania_events WHERE {_TURNS} "
                f"GROUP BY tipo, certeza ORDER BY turnos DESC",
    "etapas": f"""
        SELECT etapa, count() AS n, quantile(0.5)(latency_ms[etapa]) AS p50_ms, quantile(0.95)(latency_ms[etapa]) AS p95_ms
        FROM ciudadania_events ARRAY JOIN mapKeys(latency_ms) AS etapa WHERE {_TURNS}
        GROUP BY etapa ORDER BY p50_ms DESC""",
    "tokens": """
        SELECT splitByChar('|', k)[1] AS modelo, splitByChar('|', k)[2] AS clase, sum(tokens[k]) AS total
        FROM ciudadania_events ARRAY JOIN mapKeys(tokens) AS k WHERE ts >= now() - INTERVAL {h:UInt32} HOUR
        GROUP BY modelo, clase ORDER BY modelo, clase""",
    "llamadas_hoy": """
        SELECT k AS servicio, sum(calls[k]) AS llamadas FROM ciudadania_events ARRAY JOIN mapKeys(calls) AS k
        WHERE toDate(ts, 'America/Bogota') = toDate(now(), 'America/Bogota') GROUP BY servicio ORDER BY llamadas DESC""",
    "submaterias": f"SELECT submateria_id, any(rama) AS rama, count() AS turnos FROM ciudadania_events "
                   f"WHERE {_TURNS} AND submateria_id != '' GROUP BY submateria_id ORDER BY turnos DESC LIMIT 12",
    "errores": f"SELECT error_code, count() AS n FROM ciudadania_events WHERE {_TURNS} AND error_code != '' "
               f"GROUP BY error_code ORDER BY n DESC",
    "por_hora": f"SELECT toStartOfHour(ts) AS hora, count() AS turnos, round(sum(cost_usd), 4) AS costo_usd "
                f"FROM ciudadania_events WHERE {_TURNS} GROUP BY hora ORDER BY hora",
    "curaduria": """
        SELECT resultado, count() AS n, round(sum(cost_usd), 4) AS costo_usd, quantile(0.5)(latency_ms['total']) AS p50_ms
        FROM ciudadania_events WHERE ts >= now() - INTERVAL {h:UInt32} HOUR AND mode = 'curaduria'
        GROUP BY resultado ORDER BY n DESC""",
    "enriquecimiento": """
        SELECT resultado, count() AS n, round(sum(cost_usd), 4) AS costo_usd, quantile(0.5)(latency_ms['total']) AS p50_ms
        FROM ciudadania_events WHERE ts >= now() - INTERVAL {h:UInt32} HOUR AND mode = 'enriquecimiento'
        GROUP BY resultado ORDER BY n DESC""",
}


def require_monitor(creds: Annotated[HTTPBasicCredentials | None, Depends(basic)]) -> None:
    s = get_settings()
    if not s.monitor_password:
        raise HTTPException(404)
    ok = creds is not None and secrets.compare_digest(creds.username.encode(), s.monitor_user.encode()) \
        and secrets.compare_digest(creds.password.encode(), s.monitor_password.encode())
    if not ok:
        raise HTTPException(401, headers={"WWW-Authenticate": 'Basic realm="monitor"'})


async def _clickhouse(name: str, sql: str, hours: int) -> list[dict[str, Any]] | None:
    s = get_settings()
    if not s.clickhouse_url:
        return None
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(s.clickhouse_url.rstrip("/"), auth=(s.clickhouse_user, s.clickhouse_password),
                                  params={"query": sql + " FORMAT JSON", "param_h": hours})
            r.raise_for_status()
            return r.json()["data"]
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        log.warning("Monitor: consulta %s sin respuesta: %s", name, type(exc).__name__)
        return None


def _postgres() -> dict[str, Any]:
    if not turnos.enabled():
        return {"turnos": None, "enriquecimientos": None, "curaduria": None}
    from app.db.postgres import get_pool

    try:
        recent = turnos.recent(30)
        with get_pool().connection() as conn:
            enr = conn.execute("select resultado, count(*) as n from enriquecimientos "
                               "where creado > now() - interval '7 days' group by resultado order by n desc").fetchall()
            casos = conn.execute("select count(*) as n from casos_verificados where id like 'caso:%'").fetchone()
            hallazgos = conn.execute(
                "select tipo, severidad, accion, count(*) as n from curaduria_hallazgos "
                "where creado > now() - interval '7 days' group by tipo, severidad, accion "
                "order by array_position(array['alta','media','baja'], severidad), n desc").fetchall()
            ultimos = conn.execute(
                "select creado, submateria_id, tipo_respuesta, origen, tipo, severidad, detalle, accion "
                "from curaduria_hallazgos order by creado desc limit 20").fetchall()
            retirados = conn.execute(
                "select id, version, datos->>'tema' as tema, consultado from casos_verificados "
                "where estado = 'retirado' order by consultado desc limit 20").fetchall()
    except (psycopg.Error, PoolTimeout) as exc:
        log.warning("Monitor: Postgres sin respuesta: %s", type(exc).__name__)
        return {"turnos": None, "enriquecimientos": None, "curaduria": None}
    for row in [*recent, *ultimos]:
        row["creado"] = row["creado"].isoformat()
    for row in retirados:
        row["consultado"] = row["consultado"].isoformat()
    return {"turnos": recent, "enriquecimientos": {"ultimos_7_dias": enr, "casos_nuevos_en_la_base": casos["n"]},
            "curaduria": {"por_tipo_7_dias": hallazgos, "ultimos": ultimos, "retirados": retirados}}


def _tablero(horas: int) -> dict[str, Any] | None:
    """Uso y proceso (app/observability/tablero.py) con el JSONL local o con ClickHouse. None si no respondió."""
    almacen = get_almacen()
    filas = almacen.filas(horas)
    if filas is None:
        return None
    return {"fuente": almacen.nombre, **tablero.calcular(filas)}


def _impacto(dias: int) -> dict[str, Any] | None:
    """Lo mismo que /v1/publico/metricas/* (mismas funciones), pero con conteos exactos (k = 1): es interno.
    Incluye los toques del front (POST /v1/metricas/eventos). None si el almacén no respondió."""
    from datetime import datetime, timedelta

    hasta = datetime.now(BOGOTA).date()
    f = agregados.Filtros(desde=hasta - timedelta(days=dias - 1), hasta=hasta)
    almacen = get_almacen()
    turnos_, toques = almacen.turnos(f.desde, f.hasta), almacen.interacciones(f.desde, f.hasta)
    if turnos_ is None:
        return None
    return {
        "desde": f.desde.isoformat(), "hasta": f.hasta.isoformat(), "fuente": almacen.nombre,
        "resumen": agregados.resumen(turnos_, 1, 1),
        "series": agregados.series(turnos_, f, "dia", 1),
        "entidades": agregados.entidades(turnos_, 1),
        "materias": agregados.materias(turnos_, 1, 1),
        "municipios": agregados.municipios(turnos_, 1, "municipio"),
        "toques": None if toques is None else agregados.mapa(toques, f, 1),
    }


@router.get("/monitor/datos", dependencies=[Depends(require_monitor)])
async def datos(horas: Annotated[int, Query(ge=1, le=720)] = 24):
    names = list(QUERIES)
    results = await asyncio.gather(*(_clickhouse(n, QUERIES[n], horas) for n in names))
    ch = dict(zip(names, results, strict=True))
    for row in ch.get("llamadas_hoy") or []:
        if row["servicio"].startswith("croma:"):
            row["cupo_diario"] = CROMA_DAILY_LIMIT
    pg = await asyncio.to_thread(_postgres)
    tab = await asyncio.to_thread(_tablero, horas)
    imp = await asyncio.to_thread(_impacto, max(1, -(-horas // 24)))  # días completos que cubre la ventana
    from fastapi.responses import JSONResponse

    return JSONResponse({"horas": horas, "clickhouse": ch, "postgres": pg, "tablero": tab, "impacto": imp,
                         "clickhouse_configurado": bool(get_settings().clickhouse_url),
                         "notas": {"costo": "Estimado con los precios de app/observability/meter.py; la factura real "
                                            "está en la consola de Anthropic.",
                                   "turnos": "Texto redactado (sin correos, teléfonos, cédulas ni nombres); se "
                                             f"borra a los {turnos.RETENCION_DIAS} días."}},
                        headers=HEADERS)


@router.get("/monitor", dependencies=[Depends(require_monitor)])
def page():
    return HTMLResponse(PAGE.read_text(encoding="utf-8"), headers=HEADERS)
