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
            lines.append(EmergencyLine(numero=line["numero"], descripcion=line["descripcion"],
                                       tel_url=contacto.tel_url_corto(line["numero"])))
            if line.get("enfoque"):
                enfoques.append(line["enfoque"])
    return TriageResult(triggered=bool(reasons), reasons=reasons, lineas=lines, enfoques=enfoques,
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
