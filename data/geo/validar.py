"""Validación de la matriz de puntos (salida/matriz_puntos_*.csv) -> salida/VALIDACION.md y salida/muestra_revision.csv.
Corre después de consolidar.py: python3 -I validar.py"""
import csv, json, os, random, collections

AQUI = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(AQUI, "salida")
import glob
r = [x for f in sorted(glob.glob(os.path.join(S, "matriz_puntos_*.csv"))) for x in csv.DictReader(open(f, encoding="utf-8"))]
res = json.load(open(os.path.join(S, "resumen.json"), encoding="utf-8"))
PRIMER_NIVEL = ["COM", "INS", "PER", "CJ", "CC", "CJU", "ICBF", "ITR", "DEF", "FIS", "MED", "UV", "REG", "JFA", "JCM", "ALC", "POL"]
APROX = {"centro_poblado", "cabecera_municipal", "centroide_municipio", "sin_coordenada"}  # no llevan a la sede
REAL = {x["precision"] for x in r} - APROX
fallas = []
def chequeo(nombre, ok, detalle=""):
    fallas.append((nombre, ok, detalle))

ids = collections.Counter(x["id"] for x in r)
chequeo("Identificadores únicos", all(v == 1 for v in ids.values()), f"{sum(v > 1 for v in ids.values())} repetidos")
con = [x for x in r if x["lat"]]
fuera = [x for x in con if not (-4.3 <= float(x["lat"]) <= 13.5 and -82 <= float(x["lon"]) <= -66.8)]
chequeo("Todos los puntos dentro de Colombia", not fuera, f"{len(fuera)} fuera")
val = collections.Counter(x["validacion"] for x in r)
chequeo("Puntos reales validados dentro de su municipio", all(x["validacion"] in ("en_municipio", "cerca_del_centro", "sin_validar", "inferido_en_municipio") for x in con if x["precision"] in REAL),
        ", ".join(f"{k}: {v}" for k, v in val.most_common()))
pers = [x for x in r if "CONCILIADOR" in x["tipo_institucion"].upper()]
chequeo("Sin conciliadores en equidad (personas naturales)", not pers, f"{len(pers)} filas")
sin_link = [x for x in con if not x["google_maps"].startswith("https://www.google.com/maps/")]
chequeo("Cada punto tiene enlace de Google Maps", not sin_link, f"{len(sin_link)} sin enlace")
comillas = [x for x in r if any(c in x["nombre"] for c in "«»“”")]
chequeo("Sin comillas tipográficas en los nombres", not comillas, f"{len(comillas)} filas")

# muestra para revisión humana: 40 puntos geocodificados, estratificada por precisión
random.seed(12)
m = random.sample([x for x in con if x["precision"] == "geocodificado_direccion"], 25) + random.sample([x for x in con if x["precision"] == "sede_oficial"], 15)
with open(os.path.join(S, "muestra_revision.csv"), "w", encoding="utf-8", newline="") as fh:
    w = csv.writer(fh); w.writerow(["id", "entidad", "nombre", "direccion", "municipio", "precision", "google_maps", "google_maps_busqueda", "revisado_por", "coincide (sí/no)", "nota"])
    for x in m: w.writerow([x["id"], x["entidad"], x["nombre"], x["direccion"], x["municipio"], x["precision_texto"], x["google_maps"], x["google_maps_busqueda"], "", "", ""])

c = res["control_geocodificacion_vs_oficial"]
L = ["# Validación de la matriz de puntos", "", f"Matriz: {len(r):,} sedes; {len(con):,} con coordenada.".replace(",", "."), "",
     "## Chequeos automáticos", "", "| Chequeo | Resultado | Detalle |", "|---|---|---|"]
L += [f"| {n} | {'pasa' if ok else 'FALLA'} | {d} |" for n, ok, d in fallas]
L += ["", "## Calidad de la ubicación", "", "| Ubicación | Sedes |", "|---|---|"]
txt = collections.Counter(x["precision_texto"] for x in r)
L += [f"| {k} | {v:,} |".replace(",", ".") for k, v in txt.most_common()]
L += ["", "## Error de la geocodificación", "",
      f"Se compararon {c['sedes_comparadas']:,} sedes que tienen a la vez punto oficial y punto geocodificado.".replace(",", "."),
      f"Distancia mediana: {round(c['mediana_km'] * 1000)} m; 75 % a menos de {round(c['p75_km'] * 1000)} m; 90 % a menos de {c['p90_km']:.1f} km.",
      f"{c['a_menos_de_300m']:,} a menos de 300 m y {c['a_menos_de_1km']:,} a menos de 1 km.".replace(",", "."),
      "El punto geocodificado es el cruce de las dos vías de la dirección: sirve para llegar a la cuadra, no a la puerta.", "",
      "## Puertas de primer nivel", "", "| Código | Entidad | Sedes | Con ubicación de la sede | % |", "|---|---|---|---|---|"]
for cod in PRIMER_NIVEL:
    xs = [x for x in r if x["codigo_entidad"] == cod]
    if not xs: continue
    re_ = sum(x["precision"] in REAL for x in xs)
    L.append(f"| {cod} | {xs[0]['entidad']} | {len(xs):,} | {re_:,} | {round(100 * re_ / len(xs))} % |".replace(",", "."))
L += ["", "## Alertas para revisar", "",
      f"- {sum(1 for x in r if x['alerta'])} sedes con alerta en la columna `alerta`: " + "; ".join(f"{k} ({v})" for k, v in collections.Counter(x['alerta'].split(' (')[0].split(':')[0] for x in r if x['alerta']).most_common()) + ".",
      f"- {res['sede_compartida']} sedes comparten punto con otras 5 o más (palacios de justicia, casas de justicia, alcaldías): columna `sede_compartida`.",
      f"- {sum(res['descartes_por_validacion'].values())} puntos descartados por caer fuera de su municipio o lejos de él (" + ", ".join(f"{k}: {v}" for k, v in res['descartes_por_validacion'].items()) + ").",
      "- `muestra_revision.csv`: 40 puntos al azar para que una persona los abra en Google Maps y marque si coinciden.", ""]
cob = res["cobertura"]
L += ["## Cobertura por municipio", "",
      f"Se revisan los {str(cob['municipios'])[0]}.{str(cob['municipios'])[1:]} municipios y áreas no municipalizadas del DANE contra las 7 puertas que todo municipio debe tener: alcaldía, personería, comisaría de familia, inspección de policía, Policía Nacional, juzgado civil o promiscuo municipal y Registraduría. El detalle está en `cobertura_municipios.csv` (una fila por municipio) y en `alertas_cobertura.csv` (una fila por puerta que falta o que solo tiene ubicación aproximada).", "",
      "| Estado del municipio | Municipios |", "|---|---|"] + [f"| {k} | {v} |" for k, v in sorted(cob["por_estado"].items(), key=lambda kv: -kv[1])]
L += ["", "| Puerta | Municipios sin sede en las fuentes | Municipios con sede solo aproximada |", "|---|---|---|"]
for e in ["Alcaldía", "Personería", "Comisaría de familia", "Inspección de policía", "Policía Nacional", "Juzgado civil o promiscuo municipal", "Registraduría"]:
    L.append(f"| {e} | {cob['faltantes_por_entidad'].get(e, 0)} | {cob['aproximadas_por_entidad'].get(e, 0)} |")
L += ["", "Un municipio sin sede en las fuentes no quiere decir que la entidad no exista allí: quiere decir que ni LegalApp ni las fuentes oficiales ni OpenStreetMap la traen. Esos casos se confirman con la entidad antes de recomendar la puerta.",
      "Las áreas no municipalizadas (Amazonas, Guainía, Vaupés) no tienen alcaldía ni personería propias: las atiende el departamento.", ""]
open(os.path.join(S, "VALIDACION.md"), "w", encoding="utf-8").write("\n".join(L))
print("\n".join(L))
