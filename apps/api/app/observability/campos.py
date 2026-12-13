"""Campos de métricas que se agregan al evento de cada turno (sin datos personales).

Se calculan en un solo lugar (verify_log.log_event) para que el JSONL local, ClickHouse, el tablero /monitor y las
métricas públicas cuenten lo mismo. Las filas viejas, que no traen estos campos, se completan con `derivar` al leerlas.

- Ubicación: solo el código DANE del municipio (5 dígitos) y el del departamento (2). Si la persona mandó coordenadas,
  se guarda el municipio más cercano y nunca las coordenadas.
- Materia: la rama de la taxonomía (FAM, LAB, PEN…) que corresponde a la submateria.
- Canal: "voz" (nota de voz, voz en tiempo real o modo voz) o "texto".
- Primer nivel: la regla de app/pipeline/primer_nivel.py que decidió el turno (saludo, vago, proteccion, relato…).
- Croma: si el turno consultó Croma (trámites, casos o la regla 3).
- Protección: emergencia o violencia, sin el motivo (los `triage_reasons` nunca se publican).
"""
from __future__ import annotations

import math
import re
from functools import lru_cache
from typing import Any

# Reglas de primer nivel (app/pipeline/primer_nivel.py). Lo que viene después de "primer_nivel:" y no es una de
# estas (croma, croma_sin_respuesta, croma_no_disponible) es la regla 3, que se cuenta aparte.
REGLAS = ("proteccion_urgente", "proteccion", "amenaza_sin_contexto", "saludo", "vago", "sin_sentido", "vago_llm",
          "ajeno", "ajeno_llm", "mecanismo", "abogado_gratis", "contraparte", "acuerdo", "relato")
MODOS_NO_TURNO = ("enriquecimiento", "curaduria", "voz", "explicar")  # filas que no son una consulta de una persona
VIAS_VOZ = ("nota_voz", "voz_tiempo_real")
_ID = re.compile(r"^[A-Za-z0-9_:.-]{1,40}$")  # solo identificadores: nunca texto libre
_DANE = re.compile(r"^\d{5}$")


def _ids(valores: Any, limite: int = 10) -> list[str]:
    out: list[str] = []
    for v in valores or []:
        for cand in (v, getattr(v, "tipo", None), getattr(v, "codigo", None), getattr(v, "id", None),
                     v.get("tipo") if isinstance(v, dict) else None):
            if isinstance(cand, str) and _ID.match(cand):
                out.append(cand)
                break
    return out[:limite]


def _id(valor: Any) -> str:
    valor = getattr(valor, "value", valor)  # Enum
    return valor if isinstance(valor, str) and _ID.match(valor) else ""


def de_la_tarjeta(obj: Any) -> dict[str, Any]:
    """Puertas siguientes, etapa y (si ya existen en la tarjeta) el rol de la contraparte y las acciones.

    `obj` es una RouteCard o una RouteDecision. El rol y las acciones también los registra
    primer_nivel.campos_evento (las acciones van en el mensaje, no siempre en la tarjeta): aquí solo se agregan si
    traen algo, para no pisar con vacío lo que ya está en el evento."""
    out: dict[str, Any] = {
        "other_doors": [d.codigo for d in getattr(obj, "otras_puertas", None) or []],
        "etapa": _id(getattr(obj, "etapa", None)),
    }
    if rol := _id(getattr(obj, "contraparte_rol", None)):
        out["contraparte_rol"] = rol
    if accs := _ids(getattr(obj, "acciones", None)):
        out["acciones"] = accs
    return out


@lru_cache
def _centros() -> list[tuple[str, float, float]]:
    """Un punto por municipio: el promedio de sus cabeceras o palacios municipales (o de todas sus sedes)."""
    from app.db.local_store import get_store

    cabecera: dict[str, list[tuple[float, float]]] = {}
    todas: dict[str, list[tuple[float, float]]] = {}
    for recs in get_store().sedes.values():
        for r in recs:
            dane = (r.get("codigo_dane") or "").zfill(5)
            if r["lat"] is None or not _DANE.match(dane):
                continue
            todas.setdefault(dane, []).append((r["lat"], r["lon"]))
            if r["precision"] in ("cabecera_municipal", "palacio_municipal", "centroide_municipio"):
                cabecera.setdefault(dane, []).append((r["lat"], r["lon"]))
    out = []
    for dane, pts in todas.items():
        pts = cabecera.get(dane) or pts
        out.append((dane, sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)))
    return out


def municipio_cercano(lat: float, lon: float) -> str:
    """Código DANE del municipio cuyo centro está más cerca. Es aproximado: sirve para contar, no para ubicar."""
    best, dist = "", math.inf
    k = math.cos(math.radians(lat))
    for dane, la, lo in _centros():
        d = (la - lat) ** 2 + ((lo - lon) * k) ** 2
        if d < dist:
            best, dist = dane, d
    return best


def ubicacion(codigo_dane: str | None, lat: float | None = None, lon: float | None = None) -> dict[str, str]:
    """Municipio y departamento del turno. Las coordenadas se usan aquí y se descartan."""
    if codigo_dane and _DANE.match(codigo_dane):
        return {"codigo_dane": codigo_dane, "departamento": codigo_dane[:2], "ubicacion": "dane"}
    if lat is not None and lon is not None:
        try:
            dane = municipio_cercano(lat, lon)
        except Exception:  # noqa: BLE001 - sin matriz de sedes no se pierde el turno
            dane = ""
        if dane:
            return {"codigo_dane": dane, "departamento": dane[:2], "ubicacion": "coordenadas"}
    return {"codigo_dane": "", "departamento": "", "ubicacion": ""}


@lru_cache(maxsize=4096)
def materia_de(submateria_id: str) -> str:
    """FAM01 -> FAM. Los ids especiales (EMERGENCIA, FUERA_DE_ALCANCE, ASESORIA) quedan como están; "" sin ruta."""
    if not submateria_id:
        return ""
    try:
        from app.db.local_store import get_store

        sub = get_store().submaterias.get(submateria_id)
    except Exception:  # noqa: BLE001
        sub = None
    if sub:
        return sub["id_rama"]
    m = re.match(r"^([A-Z]{3})\d{2}$", submateria_id)
    return m.group(1) if m else submateria_id


def regla_primer_nivel(rules: list[str] | None) -> str:
    for r in rules or []:
        if r.startswith("primer_nivel:") and (regla := r.split(":", 1)[1]) in REGLAS:
            return regla
    return ""


def regla_croma(rules: list[str] | None) -> str:
    """Regla 3 de primer nivel: "croma", "croma_sin_respuesta", "croma_no_disponible" o ""."""
    for r in rules or []:
        if r.startswith("primer_nivel:croma"):
            return r.split(":", 1)[1]
    return ""


def canal_de(via: str | None, mode: str | None) -> str:
    return "voz" if (via in VIAS_VOZ or mode in ("voice", "voz")) else "texto"


def derivar(event: dict[str, Any]) -> dict[str, Any]:
    """Los campos que se pueden calcular de los demás. Respeta lo que el evento ya trae."""
    rules = event.get("rules_applied") or []
    calls = event.get("calls") or {}
    regla = event.get("primer_nivel") or regla_primer_nivel(rules)
    sid = event.get("submateria_id") or ""
    dane = event.get("codigo_dane") or ""
    out = {
        "canal": event.get("canal") or canal_de(event.get("via"), event.get("mode")),
        "primer_nivel": regla,
        "materia": event.get("materia") or materia_de(sid),
        "departamento": event.get("departamento") or (dane[:2] if _DANE.match(dane) else ""),
        # Croma consultado: "usado" o "sin_respuesta" (primer_nivel.campos_evento); "no_disponible" no cuenta
        "croma": event.get("croma") in (True, "usado", "sin_respuesta") or any(k.startswith("croma:") for k in calls)
                 or "primer_nivel:croma" in rules or "primer_nivel:croma_sin_respuesta" in rules,
        "proteccion": bool(event.get("proteccion")) or bool(event.get("triage_triggered")) or sid == "EMERGENCIA"
                      or regla in ("proteccion", "proteccion_urgente") or "proteccion_sin_ia" in rules,
    }
    return out
