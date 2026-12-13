"""Arma el paquete de datos de ENTIAPP para los programadores a partir de las fuentes revisadas.
Fuentes: ../casos_normales/{situaciones,casos,reglas}_{g1..g4,complejas}.* y kit/justicia/json/taxonomia.json
Salida (esta carpeta): situaciones.json, reglas.json, casos.jsonl, entidades.json, enfoques.json, indice.json
"""
import csv, json, glob, os, re
from normalizar_reglas import accion as norm_accion, condicion as norm_condicion
from collections import Counter
from pathlib import Path
A = Path(__file__).parent; N = A.parent / "casos_normales"; SC = A.parent / "situaciones_complejas"
tax = json.load(open(A.parent.parent / "kit/justicia/json/taxonomia.json", encoding="utf-8"))
import sys
grupos = [g for g in (sys.argv[1:] or ["g1", "g2", "g3", "g4", "complejas"]) if all((N / f"{k}_{g}.{e}").exists() for k, e in [("situaciones","json"),("casos","csv"),("reglas","csv")])]
sits, reglas, casos = [], [], []
for g in grupos:
    for s in json.load(open(N / f"situaciones_{g}.json", encoding="utf-8")):
        s.setdefault("tipo", "compleja" if g == "complejas" else "normal"); sits.append(s)
    for r in csv.DictReader(open(N / f"reglas_{g}.csv", encoding="utf-8")):
        reglas.append({"regla_id": r["regla_id"], "tipo": r["tipo"], "si": r["si"], "entonces": r["entonces"],
                       "excepto": r["excepto"], "norma": r["norma"], "situaciones": r["situaciones"].split(),
                       "n_casos": int(r["n_casos"] or 0), "condicion": norm_condicion(json.loads(r["condicion_json"])),
                       "accion": norm_accion(json.loads(r["accion_json"])), "condicion_original": json.loads(r["condicion_json"]),
                       "accion_original": json.loads(r["accion_json"]), "origen": g})
    for c in csv.DictReader(open(N / f"casos_{g}.csv", encoding="utf-8")):
        c = dict(c); c["tipo"] = "compleja" if g == "complejas" else "normal"
        c["remitir_a_persona"] = c["remitir_a_persona"] == "si"; c["urgencia"] = c["urgencia"] == "si"
        c["id_situacion_final"] = re.match(r"^([A-Z]+\d+)_", c["id_variante"]).group(1) if re.match(r"^([A-Z]+\d+)_", c.get("id_variante") or "") else c["id_situacion"]
        c["puertas_siguientes"] = c["puertas_siguientes"].split()
        # compatibilidad con eval/cases.jsonl del repo
        sub = next((s.get("submateria_actual", s["id"]) for s in sits if s["id"] == c["id_situacion"]), None)
        c["expected_submateria"] = [sub] if sub and sub != "ninguna" else []
        c["expected_entity"] = [c["puerta_1"]]
        c["requires_conciliation"] = c["conciliar"] == "si"
        casos.append(c)
# Convención única de urgencia (decisión de diseño, igual a triage.yaml de la API y a las complejas):
# urgencia = se muestra una línea (123, 155, 141, 165, 106...) ANTES de la ruta. Si la situación final
# tiene urgencia.aplica = true, el caso es urgente aunque el agente lo haya etiquetado "no".
# Verificación de normas en fuente oficial (verificacion/resultado_*.json): corrige la cita y marca norma_verificada
V = {}; VS = {}
for f in sorted((A / "verificacion").glob("resultado_*.json")):
    for r in json.load(open(f, encoding="utf-8")):
        if "clave" in r: VS.setdefault(r["clave"], []).append(r)
        else: V[r["norma"]] = r
verif = Counter()
def _ver(obj, clave, k_norma="norma", k_ok="norma_verificada"):
    if obj.get(k_ok): return
    r = (VS.get(clave) or [None]).pop(0) if obj.get(k_norma) == "Sin norma específica en la tabla" else V.get(obj.get(k_norma))
    if not r: return
    if r.get("verificada"):
        obj[k_norma] = r.get("norma_corregida") or r["norma"]; obj[k_ok] = True
        if r.get("fuente"): obj["norma_fuente"] = r["fuente"]
        verif["verificadas"] += 1
    else: verif["sin_comprobar"] += 1
for s in sits:
    _ver(s["explicacion"], None)
    for v in s["variantes"]:
        for pso in v["pasos"]: _ver(pso, f'{v["id"]}#{pso["orden"]}')
SIT = {s["id"]: s for s in sits}; ajustes = []
for c in casos:
    s = SIT.get(c["id_situacion"])
    if s and s.get("urgencia", {}).get("aplica") and not c["urgencia"]:
        c["urgencia"] = True; ajustes.append(c["id_caso"])
print(f"urgencia ajustada por convención en {len(ajustes)} casos")
json.dump(ajustes, open(A / "ajustes_urgencia.json", "w", encoding="utf-8"), ensure_ascii=False)
# alineación con las etiquetas de los casos (ajustes_alineacion.json, ver criterio dentro)
AJ = json.load(open(A / "ajustes_alineacion.json", encoding="utf-8"))
_rid = {r["regla_id"]: r for r in reglas}
for x in AJ["reglas"]:
    if x["regla_id"] in _rid: _rid[x["regla_id"]]["accion"][x["campo"]] = x["valor"]
_var = {v["id"]: v for s in sits for v in s["variantes"]}
for x in AJ["variantes"]:
    if x["variante"] in _var: _var[x["variante"]][x["campo"]] = x["valor"]
print(f"ajustes de alineación: {len(AJ['reglas'])} reglas, {len(AJ['variantes'])} variantes")
# urgentes primero, luego reglas con cambio de situación, luego el resto
orden = {"urgencia": 0, "remitir": 5, "enfoque_diferencial": 3, "territorial": 4}
reglas.sort(key=lambda r: (orden.get(r["tipo"], 2), r["regla_id"]))
# entidades: taxonomía + códigos nuevos con el nombre que usan los textos
ent = {k: {"codigo": k, **v} for k, v in tax["entidades"].items()}
nombres = Counter()
for s in sits:
    for v in s["variantes"]:
        for p in v["pasos"]:
            if p.get("nombre_ciudadano"): nombres[(p["puerta"], p["nombre_ciudadano"])] += 1
for (cod, nom), _ in nombres.most_common():
    ent.setdefault(cod, {"codigo": cod, "nombre": nom, "donde_esta_la_direccion": "sin_directorio", "nuevo": True})
json.dump(sits, open(A / "situaciones.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(reglas, open(A / "reglas.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
# funciones y atribuciones de cada entidad (entidades_trabajo/resultado_*.json, investigadas en fuentes oficiales)
FUN = {}
for f in sorted((A / "entidades_trabajo").glob("resultado_*.json")):
    for e in json.load(open(f, encoding="utf-8")):
        FUN[e["codigo"]] = e
sids = {s["id"] for s in sits}
for k, e in ent.items():
    f = FUN.get(k)
    if f:
        for c in ("naturaleza", "funciones", "atribuciones", "no_hace", "palabras_clave", "norma", "norma_verificada", "fuente", "nota"):
            if c in f:
                e[c] = f[c]
        e["temas"] = sorted(set(f.get("temas", [])) & sids)
    usadas = {s["id"] for s in sits for v in s["variantes"] for ps in v["pasos"] if ps["puerta"] == k}
    e["usada_en_rutas"] = sorted(usadas)
    if f:  # la ficha general no le encontró competencia, pero el paso cita un artículo comprobado que se la da
        e["competencia_por_paso"] = sorted(usadas - set(e["temas"]))
# transversales: su función no depende del tema (las ponen las reglas de urgencia, enfoque o falta de recursos)
TRANSV = {"PER": "Ley 136 de 1994 art. 178 num. 15: orientar a los habitantes ante cualquier autoridad",
          "DEF": "Constitución art. 282: orientar e instruir en el ejercicio de los derechos",
          "CJU": "Ley 2113 de 2021: asesoría y representación gratuita en asuntos de mínima cuantía",
          "AUT": "Constitución art. 246: jurisdicción especial indígena en su territorio",
          "POL": "Ley 1801 de 2016: protección inmediata de personas y convivencia",
          "CJ": "Ley 2220 de 2022: conciliación en equidad en asuntos conciliables",
          "CC": "Ley 2220 de 2022: conciliación en derecho en asuntos conciliables",
          "COM": "Ley 2126 de 2021: protección ante violencia en el contexto familiar",
          "JCM": "Ley 1564 de 2012 arts. 17 y 18: juez municipal o promiscuo de primera instancia",
          "ALC": "Ley 136 de 1994: primera autoridad del municipio"}
for k, por in TRANSV.items():
    if k in ent:
        ent[k]["transversal"] = True; ent[k]["transversal_por"] = por
competencia = {}
for e in ent.values():
    for sid in set(e.get("temas", [])) | set(e.get("usada_en_rutas", [])):
        competencia.setdefault(sid, []).append(e["codigo"])
json.dump({k: sorted(v) for k, v in sorted(competencia.items())}, open(A / "competencia.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"entidades con funciones: {sum(1 for e in ent.values() if e.get('funciones'))}/{len(ent)}")
json.dump(list(ent.values()), open(A / "entidades.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
import shutil
shutil.copy(N / "alcance.json", A / "alcance.json")
import csv as _csv
with open(A / "casos_fuera_de_alcance.jsonl", "w", encoding="utf-8") as fh:
    for row in _csv.DictReader(open(N / "casos_fuera_de_alcance.csv", encoding="utf-8")):
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
json.dump(tax["enfoques"], open(A / "enfoques.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
with open(A / "casos.jsonl", "w", encoding="utf-8") as f:
    for c in casos: f.write(json.dumps(c, ensure_ascii=False) + "\n")
# índice para el clasificador: id, nombre, frase, señales, no_confundir_con
idx = [{"id": s["id"], "tipo": s["tipo"], "rama": s["rama"], "nombre": s["nombre"], "frase_ciudadana": s["frase_ciudadana"],
        "senales": s["senales"], "no_confundir_con": s.get("no_confundir_con", []),
        "pregunta": (s["pregunta"] or {}).get("texto")} for s in sits]
json.dump(idx, open(A / "indice_clasificador.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
nv = sum(1 for s in sits for v in s["variantes"] for p in v["pasos"] if not p.get("norma_verificada"))
np_ = sum(1 for s in sits for v in s["variantes"] for p in v["pasos"])
print("normas verificadas en esta corrida:", dict(verif))
print(f"grupos {grupos} · situaciones {len(sits)} ({Counter(s['tipo'] for s in sits)}) · variantes {sum(len(s['variantes']) for s in sits)} · pasos {np_} (sin verificar {nv}) · reglas {len(reglas)} · casos {len(casos)} · entidades {len(ent)}")
dup = [k for k, n in Counter(s["id"] for s in sits).items() if n > 1]
if dup: print("IDS REPETIDOS", dup)
