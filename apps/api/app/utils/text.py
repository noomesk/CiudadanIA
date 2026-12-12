"""Normalización de texto en español (minúsculas, sin tildes)."""
import re
import unicodedata

_STOP = set(
    "de la el los las un una y o que me mi mis en a por con no se lo le del al es para su ya hay pero como muy mas".split()
)


def norm(text: str | None) -> str:
    t = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def roots(text: str, size: int = 6) -> set[str]:
    """Raíces de palabras (primeros `size` caracteres), sin palabras vacías."""
    return {w[:size] for w in re.findall(r"[a-zñ0-9]+", norm(text)) if w not in _STOP and len(w) > 2}


def contains_any(text: str, patterns: list[str]) -> list[str]:
    """Devuelve los patrones (texto normalizado) que aparecen en `text`."""
    t = norm(text)
    return [p for p in patterns if norm(p) in t]
