"""Genera apps/web/src/data/normas-verificadas.json a partir de
data/croma/verificacion_normas_croma.csv (solo lectura; data/ no se modifica).

Uso:  python scripts/build_normas_web.py
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "croma" / "verificacion_normas_croma.csv"
OUT = ROOT / "apps" / "web" / "src" / "data" / "normas-verificadas.json"

# Prefijos de trabajo de quien verificó; no aportan al ciudadano.
JARGON = re.compile(r"^(?:Art\.?\s*[\w.]+\s+)?(?:le[ií]do(?: textual)?|Texto confirmado)\s*:\s*", re.IGNORECASE)


def first_sentence(nota: str) -> str:
    text = JARGON.sub("", nota.strip()).strip().replace('"', "")
    text = re.sub(r"\bFP\b", "Función Pública", text)
    parts = re.split(r"(?<=[.;])\s+(?=[A-ZÁÉÍÓÚÑ¿(])", text)
    sentence = ""
    for part in parts:
        sentence = f"{sentence} {part}".strip()
        # "Artículo 384." o "Art. 86." solos no son una frase: se une con la siguiente.
        if not re.fullmatch(r"(?:Art(?:ículo)?\.?\s*[\w.]+\.?)", sentence, re.IGNORECASE):
            break
    sentence = sentence.rstrip(";").strip()
    if re.fullmatch(r"(?:vigente|coincide|s[ií])\.?", sentence, re.IGNORECASE):
        return ""  # es un estado, no una descripción
    return sentence[:1].upper() + sentence[1:] if sentence else ""


def precision(name: str, corregida: str) -> str | None:
    """Solo aclaraciones sobre la misma cita (p. ej. un inciso derogado), no citas de otros temas."""
    corregida = corregida.strip()
    return corregida if corregida.startswith(f"{name} (") else None


def funcion_publica_id(fuente: str) -> str | None:
    match = re.search(r"funci[oó]n[ _]p[uú]blica\s+(\d+)", fuente, re.IGNORECASE)
    return match.group(1) if match else None


def main() -> None:
    normas: dict[str, dict[str, str | None]] = {}
    with SRC.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            name = row["norma_citada"].strip()
            if not name or row["existe"].strip().lower() != "sí":
                continue  # solo normas cuya existencia fue confirmada
            normas[name] = {
                "resumen": first_sentence(row["nota"]),
                "vigente": row["vigente"].strip(),
                "cita_corregida": precision(name, row["cita_corregida"]),
                "fp_id": funcion_publica_id(row["fuente"]),
            }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(normas, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(normas)} normas -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
