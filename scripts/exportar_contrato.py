"""Escribe el contrato de la API en contracts/openapi.json (HTTP, SSE y mensajes de WebSocket).

Uso, desde apps/api:
    uv run python ../../scripts/exportar_contrato.py
Después, en apps/web: npm run gen:api (genera los tipos TypeScript desde este archivo).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "contracts" / "openapi.json"
sys.path.insert(0, str(ROOT / "apps" / "api"))
os.environ.setdefault("LLM_PROVIDER", "mock")  # el contrato no depende de las llaves


def render() -> str:
    from app.main import app
    return json.dumps(app.openapi(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(render(), encoding="utf-8", newline="\n")
    print(f"Contrato escrito en {OUT.relative_to(ROOT)}")
