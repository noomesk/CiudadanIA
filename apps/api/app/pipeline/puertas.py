"""Competencia paralela: cada puerta desarrollada, no solo nombrada (equipo de Derecho, R2).

Extiende lo que ya estaba en main (2dffc85, e60e181: la plantilla y compose.md explican hasta 3 `otras_puertas` con su
`que_atiende`). Lo nuevo es `Door.detalle`: qué puede resolver, qué no, qué pide y cómo se activa, armado SOLO con datos
de la base (matriz: rol y qué atiende; notas y requisito de la taxonomía; canales en línea verificados). Si la base no
lo dice, el campo queda vacío: aquí no se escribe derecho.
"""
from __future__ import annotations

import re

from app.schemas.models import Door, PuertaDetalle, RouteCard
from app.utils.text import norm

# Cómo nombran las notas de la taxonomía a cada entidad.
CLAVES: dict[str, list[str]] = {
    "SNS": ["supersalud", "superintendencia de salud", "superintendencia nacional de salud"],
    "ITR": ["inspeccion de trabajo", "inspector de trabajo", "inspector", "ministerio de trabajo", "mintrabajo"],
    "JLA": ["juez laboral", "juzgado laboral"], "JFA": ["juez de familia", "juzgado de familia"],
    "COM": ["comisaria"], "ICBF": ["icbf", "defensoria de familia", "defensor de familia"], "FIS": ["fiscalia"],
    "PER": ["personeria", "personero"], "CC": ["centro de conciliacion", "centros de conciliacion"],
    "CJU": ["consultorio juridico"], "DEF": ["defensoria del pueblo"], "SIC": ["superintendencia de industria", "la sic"],
    "SFC": ["superfinanciera", "superintendencia financiera"], "INS": ["inspeccion de policia", "inspector de policia"],
    "POL": ["policia"], "NOT": ["notaria"], "EPS": ["eps"],
}
_FRASE = re.compile(r"(?<=[.;])\s+")


def _frases_de(card: RouteCard) -> list[str]:
    textos = card.notas + [card.requisito_previo, card.conciliacion_previa or ""]
    return [f.strip() for t in textos for f in _FRASE.split(t or "") if f.strip()]


def _no_puede(door: Door, frases: list[str]) -> str:
    claves = CLAVES.get(door.codigo, [norm(door.nombre)])
    for f in frases:
        n = f" {norm(f)} "
        if any(k in n for k in claves) and re.search(r"\b(no decide|no puede|no tramita|no decreta|no declara|no obliga|"
                                                    r"no ordena|no es juez|solo orienta|no resuelve)\b", n):
            return f
    if norm(door.rol) == "solo orienta":
        return "Orienta, pero no decide el caso."
    return ""


def _como_activar(door: Door, primera: bool, card: RouteCard) -> str:
    radicar = next((c for c in door.en_linea if c.tipo == "radicar"), None)
    if radicar:
        return f"En línea: {radicar.nombre}" + (" (sin abogado)" if norm(radicar.requiere_abogado) in ("no", "false") else "") + \
            ", o en persona en la sede."
    if primera and card.sede:
        return "En persona, en la sede que aparece en tu ruta."
    return "En persona, en la sede de tu municipio."


def desarrollar(card: RouteCard) -> RouteCard:
    """Pone `detalle` en cada puerta (primera y otras) con lo que la base sabe."""
    frases = _frases_de(card)

    def con_detalle(d: Door, primera: bool) -> Door:
        det = PuertaDetalle(puede=d.que_atiende, no_puede=_no_puede(d, frases),
                            requisitos=card.requisito_previo if primera else "", como_activar=_como_activar(d, primera, card))
        return d.model_copy(update={"detalle": det})

    card.primera_puerta = [con_detalle(d, True) for d in card.primera_puerta]
    card.otras_puertas = [con_detalle(d, False) for d in card.otras_puertas]
    return card
