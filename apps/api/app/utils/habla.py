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


# "usted" también por formas de cortesía ("le cuento", "disculpe", "ayúdeme"); "ustedes" (plural) no cuenta.
_USTED = (r"\busted\b|\ble cuento\b|\ble explico\b|\ble pregunto\b|\bdisculpe\b|\bperdone\b|\bay[uú]deme\b"
          r"|\bcolab[oó]reme\b|\bori[eé]nteme\b|\bd[ií]game\b|\bquisiera que me\b")
_SUMERCE = r"\bsumerc[eé]\b|\bsu merced\b|\bsumers[eé]\b"


def detect(text: str) -> tuple[str, str]:
    low = text.lower()
    habla = next((h for h, rx in _MARKERS if re.search(rx, low)), "neutro")
    if re.search(_SUMERCE, low):
        trato = "sumerce"
    elif re.search(_USTED, low):
        trato = "usted"
    else:
        trato = "tu"  # la pantalla tutea: mezclar "usted" en el texto y "tú" en los botones se siente raro
    return habla, trato


def checked_trato(trato: str, relato: str) -> str:
    """"Sumercé" solo si la persona lo dijo: dicho a quien no lo usa suena impostado."""
    if trato == "sumerce" and not re.search(_SUMERCE, relato.lower()):
        return "usted" if re.search(_USTED, relato.lower()) else "tu"
    if trato == "usted" and not re.search(_USTED, relato.lower()):
        return "tu"
    return trato if trato in ("usted", "tu", "sumerce") else "tu"
