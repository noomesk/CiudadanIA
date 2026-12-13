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
            assert (r["pasos"] and r["explicacion"]) or r.get("fuera_de_alcance")

def test_acierto_minimo_normales():
    ok = n = 0
    for c in CASOS:
        if c["tipo"] != "normal" or c["id_situacion"] not in M.sit: continue
        r = M.decidir(c["id_situacion"], c.get("respuesta") or None, c["relato"], solo_reglas=c["regla_id"].split())
        n += 1; ok += r["puerta_1"] == c["puerta_1"]
    assert ok / n >= 0.95, f"puerta 1 en normales: {ok}/{n}"


def test_regla_de_alcance_tramites_sin_conflicto():
    """Sin conflicto ni derecho en juego (registrar una marca, crear una empresa) no hay ruta; con conflicto sí."""
    fa = [json.loads(l) for l in (A / "casos_fuera_de_alcance.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    for c in fa:
        fuera = not M.alcance(c["relato"])["en_alcance"]
        assert fuera == (c["esperado"] == "fuera_de_alcance"), c["id_caso"]
    r = M.decidir("COM06", None, "quiero registrar la marca de mi emprendimiento de café")
    assert r["fuera_de_alcance"] and not r["pasos"] and r["alcance"]["tramite"]["entidad"] == "SIC"
    r = M.decidir("COM06", None, "otra tienda está usando mi marca sin permiso")
    assert r["id_situacion"] == "COM07" and r["puerta_1"] == "SIC"


if __name__ == "__main__":  # sin pytest: python3 test_paquete.py
    import sys
    fallas = 0
    for nombre, f in list(globals().items()):
        if nombre.startswith("test_") and callable(f):
            try:
                f(); print("ok   ", nombre)
            except AssertionError as e:
                fallas += 1; print("FALLA", nombre, e)
    sys.exit(1 if fallas else 0)
