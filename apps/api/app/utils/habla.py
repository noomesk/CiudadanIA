"""Habla de la persona: región aproximada y trato, para que la voz le hable cerca.

Lo detecta el modelo en la extracción; esto es el respaldo sin modelo (marcadores muy claros).
No se guarda ni se registra: solo vive durante el turno.
"""
from __future__ import annotations

import re
from typing import Literal

Habla = Literal["neutro", "rolo", "cundiboyacense", "paisa", "costeno", "santandereano", "valluno", "pastuso",
                "llanero"]
Trato = Literal["usted", "tu", "sumerce"]
HABLAS: tuple[str, ...] = Habla.__args__  # type: ignore[attr-defined]

_MARKERS: list[tuple[str, str]] = [
    ("cundiboyacense", r"\bsumerc[eé]\b|\bsu merced\b"),
    ("paisa", r"\bparce(ro|ra)?\b|\bmijo\b.*\bpues\b|\bqu[eé] pues\b|\bave mar[ií]a\b"),
    ("costeno", r"\bajá\b|\beche\b|\bnojoda\b|\bvale\b.*\bmondá\b|\bmi llave\b"),
    ("valluno", r"\bmir[aá] ve\b|\boís\b|\bve,|\bpues ve\b"),
    ("santandereano", r"\bhome\b|\bjueputa\b|\bberriondo\b"),
    ("rolo", r"\bqu[eé] oso\b|\bchévere\b.*\bparcero\b|\bjartera\b"),
    ("pastuso", r"\bachichay\b|\bachachay\b|\bguagua\b"),
    ("llanero", r"\bcompai\b|\bmi compa\b.*\bllano\b"),
]


def detect(text: str) -> tuple[str, str]:
    low = text.lower()
    habla = next((h for h, rx in _MARKERS if re.search(rx, low)), "neutro")
    if re.search(r"\bsumerc[eé]\b|\bsu merced\b", low):
        trato = "sumerce"
    elif re.search(r"\b(t[uú]|te|ti|contigo|puedes|sabes|dime|ayúdame|ayudame)\b", low) and not re.search(r"\busted\b", low):
        trato = "tu"
    else:
        trato = "usted"
    return habla, trato


def checked_trato(trato: str, relato: str) -> str:
    """"Sumercé" solo si la persona lo dijo: dicho a quien no lo usa suena impostado."""
    if trato == "sumerce" and not re.search(r"\bsumerc[eé]\b|\bsu merced\b", relato.lower()):
        return "usted"
    return trato if trato in ("usted", "tu", "sumerce") else "usted"
