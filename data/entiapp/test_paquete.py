"""Pruebas del paquete (pytest). Las dos primeras deben pasar siempre; la tercera mide el acierto."""
import json
from pathlib import Path
from motor_entiapp import Motor
A = Path(__file__).parent
M = Motor.desde_carpeta(A)
CASOS = [json.loads(l) for l in (A / "casos.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]

def test_toda_situacion_tiene_explicacion_conceptual_y_pasos():
    for s in M.sit.values():
        assert s["explicacion"]["titulo"].startswith("Lo que cuentas"), s["id"]
        assert all(v["pasos"] for v in s["variantes"]), s["id"]
        if s["pregunta"]:
            assert any(o["valor"] == "no_se" for o in s["pregunta"]["opciones"]), s["id"]

def test_el_motor_responde_todos_los_casos_sin_error():
    for c in CASOS:
        if c["id_situacion"] in M.sit:
            r = M.decidir(c["id_situacion"], c.get("respuesta") or None, c["relato"])
            assert r["pasos"] and r["explicacion"]

def test_acierto_minimo_normales():
    ok = n = 0
    for c in CASOS:
        if c["tipo"] != "normal" or c["id_situacion"] not in M.sit: continue
        r = M.decidir(c["id_situacion"], c.get("respuesta") or None, c["relato"], solo_reglas=c["regla_id"].split())
        n += 1; ok += r["puerta_1"] == c["puerta_1"]
    assert ok / n >= 0.95, f"puerta 1 en normales: {ok}/{n}"
