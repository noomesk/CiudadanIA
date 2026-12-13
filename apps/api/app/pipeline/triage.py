"""Paso 1 · Triage de riesgo (determinista, sin LLM).

Si el relato muestra violencia, un menor en riesgo o una emergencia, corta el flujo y
devuelve primero las líneas de atención. Reglas en app/rules/triage.yaml.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.pipeline import contacto
from app.db.local_store import LocalStore
from app.schemas.models import Door, EmergencyLine, Referral, RouteCard, Source, TriageResult
from app.utils.text import contains_any, norm

TRIAGE_FILE = Path(__file__).resolve().parents[1] / "rules" / "triage.yaml"


@lru_cache
def load_triage_rules(path: Path = TRIAGE_FILE) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def run(relato: str, rules: dict[str, Any] | None = None) -> TriageResult:
    rules = rules or load_triage_rules()
    relato = norm(relato)
    for phrase in rules.get("ignore_phrases", []):
        relato = relato.replace(norm(phrase), " ")
    reasons, lines, enfoques = [], [], []
    for line in rules["lines"]:
        if contains_any(relato, line["triggers"]):
            reasons.append(line["id"])
            lines.append(_linea(line))
            if line.get("enfoque"):
                enfoques.append(line["enfoque"])
    return TriageResult(triggered=bool(reasons), reasons=reasons, lineas=lines, enfoques=enfoques,
                        source=rules.get("source", "data/guia_respuesta.md"))


def _linea(line: dict[str, Any]) -> EmergencyLine:
    return EmergencyLine(numero=line["numero"], descripcion=line["descripcion"],
                         tel_url=contacto.tel_url_corto(line["numero"]))


def lineas_sin_corte(relato: str, submateria_id: str, rules: dict[str, Any] | None = None) -> TriageResult | None:
    """Líneas que se agregan a una tarjeta normal, sin cortar la ruta (triggered=False).

    - `avisos`: señales de agresión que pueden no ser de la familia ("me empujó" en el trabajo).
    - `por_tema`: temas de violencia (p. ej. FAM03) aunque el relato no traiga una frase de peligro.
    Así el front pregunta si la persona está en peligro y le deja llamar, y la ruta sigue igual.
    """
    rules = rules or load_triage_rules()
    texto = norm(relato)
    for phrase in rules.get("ignore_phrases", []):
        texto = texto.replace(norm(phrase), " ")
    por_id = {line["id"]: line for line in rules["lines"]}
    ids = [line["id"] for line in rules["lines"] if contains_any(texto, line.get("avisos", []))]
    reasons = [f"aviso:{i}" for i in ids]
    for i in rules.get("por_tema", {}).get(submateria_id, []):
        if i in por_id and i not in ids:
            ids.append(i)
    if rules.get("por_tema", {}).get(submateria_id):
        reasons.append(f"tema:{submateria_id}")
    if not ids:
        return None
    return TriageResult(triggered=False, reasons=reasons, lineas=[_linea(por_id[i]) for i in ids],
                        enfoques=[por_id[i]["enfoque"] for i in ids if por_id[i].get("enfoque")],
                        source=rules.get("source", "data/guia_respuesta.md"))


def emergency_card(store: LocalStore, tri: TriageResult) -> RouteCard:
    """Tarjeta de emergencia: líneas primero y puertas del enfoque diferencial (taxonomia.json#enfoques)."""
    enfoques = {e["id"]: e for e in store.taxonomy.get("enfoques", [])}
    codes: list[str] = []
    normas: list[str] = []
    notas: list[str] = []
    for eid in tri.enfoques:
        e = enfoques.get(eid)
        if not e:
            continue
        codes += [c for c in e["puertas"] if c not in codes]
        if e.get("norma") and e["norma"] not in normas:
            normas.append(e["norma"])
        if e.get("nota"):
            notas.append(e["nota"])
    doors = [Door(codigo=c, nombre=store.door_name(c)) for c in codes]
    return RouteCard(
        submateria_id="EMERGENCIA",
        submateria="Atención urgente",
        rama="Emergencia",
        certeza="alta",
        emergencia=tri,
        primera_puerta=doors[:1],
        otras_puertas=doors[1:],
        normas=normas,
        notas=notas,
        remitir_a_persona=Referral(
            motivo="Tu relato muestra un posible riesgo. Primero comunícate con estas líneas.",
            a_quien=", ".join(f"Línea {line.numero}" for line in tri.lineas),
        ),
        fuentes=[Source(titulo="Guía de respuesta del agente", ref=tri.source),
                 Source(titulo="Enfoques diferenciales", ref="data/json/taxonomia.json#enfoques")],
        estado_validacion="guia_respuesta.md",
    )
