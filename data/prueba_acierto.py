"""Prueba de acierto de CiudadanIA con los 120 casos de prueba.

Califica en tres niveles:
  1. Rama del derecho (¿clasificó bien el problema?)
  2. Submateria (¿eligió la ruta correcta?)
  3. Puerta (¿la primera puerta o el paso previo que da coincide con la esperada?)

Uso:
  python3 prueba_acierto.py                         -> línea base con palabras clave (sin IA)
  python3 prueba_acierto.py --predicciones mis.csv  -> califica al agente
     mis.csv: columnas id,submateria (ej. C01,FAM01). Plantilla: predicciones_plantilla.csv

Escribe resultados_acierto.csv y json/resultados_acierto.json.
"""
import csv, json, os, re, sys, unicodedata, collections

AQUI = os.path.dirname(os.path.abspath(__file__))
leer = lambda f: list(csv.DictReader(open(os.path.join(AQUI, f), encoding="utf-8")))

def norm(t):
    t = unicodedata.normalize("NFD", (t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")

# Texto libre de una puerta -> códigos de entidad
ALIAS = [
    ("COM", r"comisari"), ("ICBF", r"icbf|defensor[ia]* de familia|bienestar familiar"),
    ("INS", r"inspec\w* de policia|inspector de policia|querella policiva"), ("PER", r"personeri"),
    ("CJ", r"casa de justicia|centro de convivencia"), ("CC", r"centro de conciliacion|\bconciliacion\b|conciliar"),
    ("CEQ", r"conciliador\w* en equidad"), ("CJU", r"consultorio"), ("NOT", r"notari"),
    ("JFA", r"juez de familia|juzgado de familia"), ("JCM", r"juez civil|juzgado civil|juez municipal|juzgado municipal|pequenas causas"),
    ("JLA", r"juez laboral|juzgado laboral"), ("ITR", r"inspec\w* de trabajo|inspector de trabajo|ministerio del trabajo|mintrabajo"),
    ("FIS", r"fiscal|denuncia"), ("DEF", r"defensoria del pueblo|defensor publico"), ("PRO", r"procuradur"),
    ("SIC", r"\bsic\b|industria y comercio|superindustria"), ("SFC", r"superfinanciera|financiera|consumidor financiero"),
    ("SSP", r"superservicios|servicios publicos"), ("SNS", r"supersalud|superintendencia de salud"),
    ("POL", r"policia|\b123\b|cai\b"), ("TTO", r"transito|movilidad"), ("ALC", r"alcaldi|secretaria de (?:obras|hacienda|planeacion)"),
    ("SIS", r"sisben"), ("REG", r"registradur"), ("UV", r"unidad (?:para las|de) victimas"), ("URT", r"restitucion de tierras"),
    ("ANT", r"agencia nacional de tierras"), ("CCV", r"comite de convivencia|administracion del conjunto|consejo de administracion"),
    ("MIG", r"migracion"), ("SED", r"secretaria de educacion"), ("JCI", r"junta\w* de calificacion"),
    ("TUT", r"tutela"), ("PREV", r"reclamo|peticion|pqr|directo|por escrito|a la eps|al banco|a la empresa|al operador|al vendedor|al fondo|colpensiones|al colegio|a la arl"),
    ("REMITIR", r"remitir|abogado|asesori"),
]
def codigos_de(texto):
    t = norm(texto)
    return {c for c, p in ALIAS if re.search(p, t)}

subs = {s["id_submateria"]: s for s in leer("taxonomia_submaterias.csv")}
ramas = {r["id_rama"]: r for r in leer("taxonomia_ramas.csv")}
casos = leer("casos_taxonomia.csv")
esperado = {x["id"]: x for x in leer("casos_prueba.csv") + leer("casos_prueba_ampliados.csv")}

def puertas_predichas(sid):
    if sid == "ASESORIA": return {"CJU", "DEF", "PER", "CJ"}
    s = subs.get(sid)
    if not s: return set()
    cs = set(s["primera_puerta_codigos"].split()) | codigos_de(s["paso_previo"])
    if s["remitir_a_persona_si"].lower().startswith("siempre"): cs |= {"REMITIR", "CJU"}
    if "tutela" in norm(s["nota"]): cs.add("TUT")
    return cs

# ---------------------------------------------------------------- Línea base sin IA
STOP = set("de la el los las un una y o que me mi mis en a por con no se lo le del al es para su ya hay pero como muy mas".split())
def raices(t):
    return {w[:6] for w in re.findall(r"[a-zñ0-9]+", norm(t)) if w not in STOP and len(w) > 2}

INDICE = {}
for sid, s in subs.items():
    r = ramas[s["id_rama"]]
    INDICE[sid] = (raices(s["ejemplos"] + " " + s["submateria"]), raices(r["palabras_clave"]))
INDICE["ASESORIA"] = (raices("abogado gratis quien me ayuda gratis asesoria sin plata"), set())

def linea_base(relato):
    w = raices(relato); mejor, puntos = "SIN", 0
    for sid, (fuerte, debil) in INDICE.items():
        p = 2 * len(w & fuerte) + len(w & debil)
        if p > puntos: mejor, puntos = sid, p
    return mejor

# ---------------------------------------------------------------- Predicciones
modo = "linea_base"
if "--predicciones" in sys.argv:
    f = sys.argv[sys.argv.index("--predicciones") + 1]
    pred = {r["id"]: r["submateria"].strip() for r in csv.DictReader(open(f, encoding="utf-8"))}
    modo = os.path.basename(f)
else:
    pred = {c["id"]: linea_base(c["relato"]) for c in casos}

filas, tot = [], collections.Counter()
for c in casos:
    sid = pred.get(c["id"], "SIN")
    rama_p = "ASESORIA" if sid == "ASESORIA" else subs.get(sid, {}).get("id_rama", "SIN")
    validas = c["submaterias_validas"].split()
    ok_rama = rama_p in c["rama_esperada"].split() or (sid == "ASESORIA" and "ASESORIA" in validas)
    ok_sub = sid in validas
    e = esperado[c["id"]]
    esp = codigos_de(e["puerta_esperada"]); tam = codigos_de(e.get("tambien_valido", ""))
    pp = puertas_predichas(sid)
    ok_puerta = bool(pp & esp)
    otras = set(subs.get(sid, {}).get("otras_puertas_codigos", "").split())
    ok_acept = ok_puerta or bool((pp | otras) & (esp | tam))
    tot.update(rama=ok_rama, sub=ok_sub, puerta=ok_puerta, aceptable=ok_acept)
    filas.append({"id": c["id"], "relato": c["relato"], "predicho": sid, "rama_predicha": rama_p,
                  "rama_esperada": c["rama_esperada"], "submaterias_validas": c["submaterias_validas"],
                  "puerta_esperada": e["puerta_esperada"], "acierto_rama": int(ok_rama), "acierto_submateria": int(ok_sub),
                  "acierto_puerta": int(ok_puerta), "puerta_aceptable": int(ok_acept)})

n = len(casos)
pct = lambda k: round(100 * tot[k] / n, 1)
por_rama = collections.defaultdict(lambda: [0, 0])
for f in filas:
    for r in f["rama_esperada"].split()[:1]:
        por_rama[r][0] += f["acierto_submateria"]; por_rama[r][1] += 1

with open(os.path.join(AQUI, "resultados_acierto.csv"), "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(filas[0].keys())); w.writeheader(); w.writerows(filas)
resumen = {"modo": modo, "casos": n, "acierto_rama": pct("rama"), "acierto_submateria": pct("sub"),
           "acierto_puerta": pct("puerta"), "puerta_aceptable": pct("aceptable"),
           "por_rama": {r: f"{a}/{b}" for r, (a, b) in sorted(por_rama.items())},
           "fallos_submateria": [f["id"] for f in filas if not f["acierto_submateria"]]}
json.dump({"resumen": resumen, "casos": filas}, open(os.path.join(AQUI, "json", "resultados_acierto.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

with open(os.path.join(AQUI, "predicciones_plantilla.csv"), "w", encoding="utf-8", newline="") as fh:
    w = csv.writer(fh); w.writerow(["id", "relato", "submateria"])
    for c in casos: w.writerow([c["id"], c["relato"], ""])

print(f"Modo: {modo} · {n} casos")
print(f"  Rama:       {pct('rama')} %")
print(f"  Submateria: {pct('sub')} %")
print(f"  Puerta:     {pct('puerta')} % (aceptable si la esperada está entre sus otras puertas: {pct('aceptable')} %)")
print("  Por rama (submateria):", resumen["por_rama"])
