"""Motor de reglas determinista.

La decisión de entidad y paso previo NO la toma el LLM. Se arma así:
  1. Base: la ficha de la submateria en data/json/taxonomia.json (verificada por el equipo de Derecho).
  2. Reglas declarativas en app/rules/*.yaml que ajustan la base (cada una con `source`).
  3. Certeza: confianza de la extracción + estado de validación de la submateria.

Ningún texto jurídico se escribe aquí: todo sale de data/ o de los YAML con su fuente.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.db.local_store import LocalStore
from app.schemas.models import Certainty, Door, Extraction, Referral, RouteDecision, Source
from app.utils.text import contains_any, norm

RULES_DIR = Path(__file__).parent
_CERT_ORDER: dict[str, int] = {"baja": 0, "media": 1, "alta": 2}
SPECIAL_IDS = {"ASESORIA", "FUERA_DE_ALCANCE"}


@dataclass
class Rule:
    id: str
    description: str
    source: str
    validated: bool
    when: dict[str, Any]
    then: dict[str, Any]
    priority: int = 100
    rescue: str = ""  # submateria a la que entra un relato "fuera de alcance" que cumple el texto

    def matches(self, ext: Extraction, relato: str) -> bool:
        w = self.when
        if "submateria_in" in w and ext.submateria_id not in w["submateria_in"]:
            return False
        if "rama_in" in w and ext.rama_id not in w["rama_in"]:
            return False
        if "text_any" in w and not contains_any(relato, w["text_any"]):
            return False
        if "text_also" in w and not contains_any(relato, w["text_also"]):  # segunda condición obligatoria
            return False
        if "text_none" in w and contains_any(relato, w["text_none"]):
            return False
        if "confidence_below" in w and not ext.confianza < float(w["confidence_below"]):
            return False
        return True


@dataclass
class RuleSet:
    rules: list[Rule] = field(default_factory=list)
    version: str = ""


def load_rules(directory: Path = RULES_DIR) -> RuleSet:
    rules: list[Rule] = []
    digest = hashlib.sha256()
    for path in sorted(directory.glob("*.yaml")):
        if path.name == "triage.yaml":
            continue
        raw = path.read_bytes()
        digest.update(raw)
        for item in yaml.safe_load(raw) or []:
            for key in ("id", "source", "when", "then"):
                if key not in item:
                    raise ValueError(f"{path.name}: la regla {item.get('id', '?')} no tiene '{key}'")
            rules.append(
                Rule(
                    id=item["id"],
                    description=item.get("description", ""),
                    source=item["source"],
                    validated=bool(item.get("validated", False)),
                    when=item["when"],
                    then=item["then"],
                    priority=int(item.get("priority", 100)),
                    rescue=item.get("rescue", ""),
                )
            )
    rules.sort(key=lambda r: r.priority)
    return RuleSet(rules=rules, version=digest.hexdigest()[:12])


@lru_cache
def default_rules() -> RuleSet:
    return load_rules()


def _doors(store: LocalStore, codes: str) -> list[Door]:
    return [Door(codigo=c, nombre=store.door_name(c)) for c in codes.split() if c]


def _split_norms(text: str) -> list[str]:
    return [n.strip() for n in (text or "").split(";") if n.strip()]


def _certainty_from_confidence(conf: float) -> Certainty:
    if conf >= 0.8:
        return "alta"
    if conf >= 0.6:
        return "media"
    return "baja"


def _cap(cert: Certainty, cap: str) -> Certainty:
    return cap if _CERT_ORDER[cap] < _CERT_ORDER[cert] else cert  # type: ignore[return-value]


def disambiguation_questions(store: LocalStore, relato: str, limit: int = 2) -> list[str]:
    """Preguntas de desempate de la taxonomía cuyo disparador aparece en el relato."""
    out: list[str] = []
    for d in store.taxonomy.get("desempate", []):
        triggers = [t.strip() for t in d["si_el_relato_dice"].split("/")]
        if contains_any(relato, triggers) and d["pregunta"] not in out:
            out.append(d["pregunta"])
        if len(out) >= limit:
            break
    return out


def _free_help_decision(store: LocalStore, ext: Extraction) -> RouteDecision:
    doors = [Door(codigo=a["codigo"], nombre=a["nombre"]) for a in store.taxonomy.get("asesoria_gratuita", [])]
    out_of_scope = ext.submateria_id == "FUERA_DE_ALCANCE"
    return RouteDecision(
        submateria_id=ext.submateria_id,
        submateria="Asesoría gratuita" if not out_of_scope else "Sin ruta clara",
        rama="ASESORIA",
        certeza="baja" if out_of_scope else "media",
        paso_previo=None,
        conciliacion_previa="",
        primera_puerta=doors[:1],
        otras_puertas=doors[1:],
        si_no_hay_acuerdo=None,
        normas=[],
        remitir_a_persona=Referral(
            motivo="No encontramos una ruta segura para tu caso." if out_of_scope else "Pediste ayuda gratuita.",
            a_quien=", ".join(d.nombre for d in doors),
        ),
        estado_validacion="taxonomia.json#asesoria_gratuita",
        reglas_aplicadas=["asesoria_gratuita"],
    )


def rescue(ext: Extraction, relato: str, rules: RuleSet | None = None) -> Extraction:
    """La extracción a veces deja "fuera de alcance" un tema que una regla sí reconoce (DIAN, marcas)."""
    if ext.submateria_id != "FUERA_DE_ALCANCE":
        return ext
    for rule in (rules or default_rules()).rules:
        if rule.rescue:
            cand = ext.model_copy(update={"submateria_id": rule.rescue, "rama_id": rule.rescue[:3],
                                          "confianza": max(ext.confianza, 0.6)})
            if rule.matches(cand, relato):
                return cand
    return ext


def decide(store: LocalStore, ext: Extraction, relato: str, rules: RuleSet | None = None) -> RouteDecision:
    rules = rules or default_rules()
    sub = store.submaterias.get(ext.submateria_id)
    if sub is None:
        if ext.submateria_id not in SPECIAL_IDS:
            ext = ext.model_copy(update={"submateria_id": "FUERA_DE_ALCANCE"})
        return _free_help_decision(store, ext)

    rama = store.ramas.get(sub["id_rama"], {}).get("rama", sub["id_rama"])
    cert = _certainty_from_confidence(ext.confianza)
    notas: list[str] = [sub["nota"]] if sub.get("nota") else []
    applied: list[str] = [f"taxonomia:{sub['id_submateria']}"]

    estado = sub.get("estado", "")
    if estado != "verificada":
        cert = _cap(cert, "media")
        notas.append("Esta ruta está pendiente de validación jurídica.")
    referral = None
    remitir = sub.get("remitir_a_persona_si", "")
    if norm(remitir).startswith("siempre"):
        referral = Referral(motivo=remitir, a_quien="Consultorio jurídico, Defensoría del Pueblo o personería")

    decision = RouteDecision(
        submateria_id=sub["id_submateria"],
        submateria=sub["submateria"],
        rama=rama,
        certeza=cert,
        paso_previo=sub.get("paso_previo") or None,
        conciliacion_previa=sub.get("conciliacion_previa", ""),
        primera_puerta=_doors(store, sub.get("primera_puerta_codigos", "")),
        otras_puertas=_doors(store, sub.get("otras_puertas_codigos", "")),
        si_no_hay_acuerdo=sub.get("si_no_hay_acuerdo") or None,
        normas=_split_norms(sub.get("norma_base", "")),
        notas=notas,
        remitir_a_persona=referral,
        estado_validacion=f"{estado} (taxonomia.json)",
        reglas_aplicadas=applied,
        requisito_previo=sub.get("req_requisito_previo", ""),
        plazo=sub.get("req_plazo", ""),
        abogado=sub.get("req_abogado", ""),
    )

    for rule in rules.rules:
        if rule.matches(ext, relato):
            decision = _apply(store, decision, rule)

    if decision.certeza == "baja":
        for q in disambiguation_questions(store, relato):
            if q not in decision.preguntas:
                decision.preguntas.append(q)
    return decision


def _apply(store: LocalStore, d: RouteDecision, rule: Rule) -> RouteDecision:
    t = rule.then
    upd = d.model_copy(deep=True)
    tag = rule.id if rule.validated else f"{rule.id} (pendiente validar con abogado)"
    upd.reglas_aplicadas.append(tag)
    if "set_conciliation" in t:
        upd.conciliacion_previa = t["set_conciliation"]
    if "set_prior_step" in t:
        upd.paso_previo = t["set_prior_step"] or None
    if "set_norms" in t:
        upd.normas = list(t["set_norms"])
    if t.get("clear_requirements"):  # la ficha base no aplica a este caso
        upd.requisito_previo = upd.plazo = upd.abogado = ""
    if "set_procedure" in t:
        upd.tramite = Source(**t["set_procedure"])
    if "set_bring" in t:
        upd.que_llevar = list(t["set_bring"])
    if "add_note" in t:
        upd.notas.append(t["add_note"])
    if "add_norms" in t:
        upd.normas.extend(n for n in t["add_norms"] if n not in upd.normas)
    if "primary_doors" in t:
        names = t.get("door_names", {})  # entidades que la taxonomía aún no tiene
        upd.primera_puerta = [d.model_copy(update={"nombre": names.get(d.codigo, d.nombre)})
                              for d in _doors(store, t["primary_doors"])]
    if "cap_certainty" in t:
        upd.certeza = _cap(upd.certeza, t["cap_certainty"])
    if "refer" in t:
        upd.remitir_a_persona = Referral(**t["refer"])
        upd.certeza = _cap(upd.certeza, "media")
    if "add_question" in t:
        upd.preguntas.append(t["add_question"])
    return upd
