"""Prueba de verdad cada servicio externo del backend y muestra su latencia.

Uso, desde apps/api con las llaves en el entorno:
    uv run python ../../scripts/verificar_conexiones.py
Sale con código 1 si algún servicio configurado falla. No imprime llaves.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))

from app.api.checks import run_all  # noqa: E402

MARK = {"ok": "OK   ", "error": "FALLA", "off": "--   "}


def main() -> int:
    report = asyncio.run(run_all(use_cache=False))
    for name, c in report.checks.items():
        ms = f"{c.ms:>5} ms" if c.ms is not None else "        "
        print(f"{MARK[c.status]} {name:<11} {ms}  {c.detail}")
    print("Todo responde." if report.status == "ok" else "Hay servicios que no responden.")
    return 0 if report.status == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
