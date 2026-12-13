"""Corre TODOS los casos contra el motor y dice cuántos acierta.

Dos modos:
  oraculo  aplica solo las reglas que cita cada caso: prueba que los DATOS
           (situación + variante + reglas) explican la etiqueta.
  completo aplica todas las reglas cuya condición se cumple con el relato: prueba
           que las CONDICIONES de las reglas se disparan bien.
Uso: python3 probar_casos.py [oraculo|completo] [--fallos N]
"""
import csv, json, sys
from collections import Counter
from pathlib import Path
from motor_entiapp import Motor

AQUI = Path(__file__).parent
modo = sys.argv[1] if len(sys.argv) > 1 else "oraculo"
nf = int(sys.argv[sys.argv.index("--fallos") + 1]) if "--fallos" in sys.argv else 15
m = Motor.desde_carpeta(AQUI)
casos = [json.loads(l) for l in (AQUI / "casos.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
campos = ["id_situacion", "tipo_ruta", "puerta_1", "conciliar", "remitir_a_persona", "urgencia"]
equiv = Counter(); ok = Counter(); total = Counter(); fallos = []; pleno = Counter()
for c in casos:
    if c["id_situacion"] not in m.sit:
        fallos.append((c["id_caso"], "situación inexistente", c["id_situacion"], "")); continue
    r = m.decidir(c["id_situacion"], c.get("respuesta") or None, c["relato"],
                  solo_reglas=(c["regla_id"].split() if modo == "oraculo" else None))
    esp = {"id_situacion": c["id_situacion_final"], "tipo_ruta": c["tipo_ruta"], "puerta_1": c["puerta_1"],
           "conciliar": c["conciliar"], "remitir_a_persona": c["remitir_a_persona"], "urgencia": c["urgencia"]}
    todo = True
    for k in campos:
        total[(c["tipo"], k)] += 1
        if esp[k] is None or r[k] == esp[k]:
            ok[(c["tipo"], k)] += 1
        elif k == "puerta_1" and r[k] and m.competente(esp[k], esp["id_situacion"]) and m.competente(r[k], esp["id_situacion"]) \
                and esp[k] in [p["puerta"] for p in r["pasos"]]:
            # cruce de funciones: las dos entidades tienen competencia y la esperada también está en la ruta
            ok[(c["tipo"], k)] += 1; equiv[c["tipo"]] += 1
        else:
            todo = False
            fallos.append((c["id_caso"], k, esp[k], r[k]))
    if not todo and r.get("descartadas_por_competencia"):
        fallos.append((c["id_caso"], "competencia", "la ficha de la entidad no cubre esta situación", " ".join(r["descartadas_por_competencia"])))
    pleno[(c["tipo"], todo)] += 1
print(f"modo {modo} · {len(casos)} casos · puerta 1 equivalente por competencia: normal {equiv['normal']}, compleja {equiv['compleja']}")
for t in ("normal", "compleja"):
    n = pleno[(t, True)] + pleno[(t, False)]
    if not n: continue
    print(f"  {t}: {pleno[(t, True)]}/{n} casos con TODO correcto ({100*pleno[(t, True)]/n:.1f} %)")
    print("    " + " · ".join(f"{k} {100*ok[(t,k)]/total[(t,k)]:.1f} %" for k in campos))
for f in fallos[:nf]:
    print("   ✗", f)
json.dump(fallos, open(AQUI / f"fallos_{modo}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
if modo == "oraculo":  # por_revisar.csv: solo los desajustes reales (lo equivalente por competencia ya no entra)
    porc = {}
    for idc, k, e, r_ in fallos:
        porc.setdefault(idc, []).append(f"{k}: esperado {e}, motor {r_}")
    cs = {c["id_caso"]: c for c in casos}
    with open(AQUI / "por_revisar.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id_caso", "tipo", "id_situacion", "variante", "relato", "respuesta", "reglas_citadas", "diferencias"])
        for idc, difs in porc.items():
            c = cs.get(idc, {})
            w.writerow([idc, c.get("tipo"), c.get("id_situacion"), c.get("variante_caso", c.get("variante")), c.get("relato"),
                        c.get("respuesta"), c.get("regla_id"), " | ".join(difs)])
    print(f"por_revisar.csv: {len(porc)} casos")
# regla de alcance: lo que no tiene conflicto ni derecho en juego no recibe ruta
fa = [json.loads(l) for l in (AQUI / "casos_fuera_de_alcance.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()] \
    if (AQUI / "casos_fuera_de_alcance.jsonl").exists() else []
oka = sum(1 for c in fa if (not m.alcance(c["relato"])["en_alcance"]) == (c["esperado"] == "fuera_de_alcance"))
if fa:
    print(f"alcance: {oka}/{len(fa)} casos bien separados (fuera de alcance vs. con conflicto)")
