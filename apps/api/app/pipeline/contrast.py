"""Contraste con Jev y Croma, entre la extracción y las reglas.

- Jev dice qué tan bien encaja el tema elegido y qué guías tratan del mismo problema.
  Solo puede BAJAR la confianza: nunca la sube ni cambia la submateria o la puerta.
- Si el tema no encaja o está fuera de la taxonomía, se buscan guías de LegalApp y trámites oficiales
  de SUIT (con Croma), y solo quedan los que Jev confirma. Sin Jev no se muestra ninguno.
"""
from __future__ import annotations

from app.config import get_settings
from app.integrations import jev
from app.integrations.croma import Procedure
from app.pipeline.retrieve import Retrieved
from app.rag.retriever import Doc
from app.schemas.models import Extraction

FIT_HIGH, FIT_MEDIUM = 0.80, 0.50   # bandas de la spec 03 (alta / media / baja)
DOC_MIN = 0.50
OFFICIAL_MIN = 0.70                  # certeza por defecto del ejemplo de Croma y Jev
MAX_DOCS, MAX_OFFICIAL = 3, 2


def _state(ext: Extraction) -> dict:
    return {"hechos": ext.hechos, "partes": ext.partes, "relacion": ext.relacion}


def _guide_question(d: Doc) -> dict:
    return jev.question(
        f"¿La guía «{d.title}» le sirve a esta persona para su problema?",
        "La guía trata del mismo problema que cuentan los hechos.",
        "La guía trata de otro problema o de otra situación.",
    )


async def check(ext: Extraction, sub: dict | None, found: Retrieved) -> float | None:
    """Pregunta a Jev en una sola llamada. Filtra `found.docs` y devuelve qué tan bien encaja el tema."""
    if not sub or not ext.hechos:
        found.docs = found.docs[:MAX_DOCS]
        return None
    questions = {"tema": jev.question(
        f"¿El problema de la persona es de este tema: «{sub['submateria']}»?",
        f"Los hechos se parecen a estos ejemplos: {sub['ejemplos']}",
        "Los hechos tratan de otro asunto, o los debe atender otro tipo de autoridad.",
    )}
    for i, d in enumerate(found.docs):
        questions[f"guia_{i}"] = _guide_question(d)
    answers = await jev.ask(_state(ext), questions)
    if answers is None:
        found.docs = found.docs[:MAX_DOCS]
        return None
    scored = [(answers.get(f"guia_{i}", 0.0), d) for i, d in enumerate(found.docs)]
    found.docs = [d for p, d in sorted(scored, key=lambda x: -x[0]) if p >= DOC_MIN][:MAX_DOCS]
    return answers.get("tema")


def cap_confidence(ext: Extraction, fit: float | None) -> Extraction:
    """Traduce la banda de Jev a la confianza que leen las reglas (alta >= 0.8, media >= 0.6)."""
    if fit is None or fit >= FIT_HIGH:
        return ext
    return ext.model_copy(update={"confianza": min(ext.confianza, 0.79 if fit >= FIT_MEDIUM else 0.55)})


def needs_official(ext: Extraction, fit: float | None) -> bool:
    """Fuera de la taxonomía, encaje bajo según Jev, o Jev sin responder con una confianza que no es alta."""
    s = get_settings()
    if ext.submateria_id == "FUERA_DE_ALCANCE":
        return True
    if fit is None:
        return ext.confianza < s.croma_confianza_min
    return fit < s.croma_encaje_min


async def official(ext: Extraction, docs: list[Doc], procs: list[Procedure]) -> tuple[list[Doc], list[Procedure]]:
    """Guías de LegalApp y trámites de SUIT que Jev confirma para este problema (sin Jev, ninguno)."""
    if not ext.hechos or not (docs or procs):
        return [], []
    questions = {f"guia_{i}": _guide_question(d) for i, d in enumerate(docs)}
    questions |= {f"tramite_{i}": jev.question(
        f"¿Este trámite le sirve a la persona para su problema? Trámite: «{p.nombre}», de {p.entidad}. {p.proposito}",
        "El trámite atiende justo lo que la persona necesita hacer.",
        "El trámite es para otra situación, otro tipo de persona u otro asunto.",
    ) for i, p in enumerate(procs)}
    answers = await jev.ask(_state(ext), questions)
    if answers is None:
        # Sin Jev: lo que ya está en la base y se parece mucho se usa igual (no hace falta volver a Croma);
        # lo demás no se muestra, como antes.
        minimo = get_settings().base_similitud_min
        cercanos = sorted((p for p in procs if p.similitud is not None and p.similitud >= minimo), key=lambda p: -p.similitud)
        return [], cercanos[:MAX_OFFICIAL]

    def confirmed(prefix: str, items: list) -> list:
        good = sorted(((answers.get(f"{prefix}_{i}", 0.0), i) for i in range(len(items))), reverse=True)
        return [items[i] for p, i in good if p >= OFFICIAL_MIN][:MAX_OFFICIAL]

    return confirmed("guia", docs), confirmed("tramite", procs)
