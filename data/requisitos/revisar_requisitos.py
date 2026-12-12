"""Segunda capa de validación (automática) de los requisitos habilitantes validados.
Revisa cobertura, campos vacíos, lenguaje para el ciudadano y coherencia con la taxonomía."""
import csv, os, re, sys, json
AQUI = os.path.dirname(os.path.abspath(__file__))
_t = os.path.join(AQUI, "..", "taxonomia_submaterias.csv")
if not os.path.exists(_t): _t = os.path.join(AQUI, "..", "csv", "taxonomia_submaterias.csv")  # estructura del repo
tax = {x["id_submateria"]: x for x in csv.DictReader(open(_t, encoding="utf-8"))}
CAMPOS = ["requisito_previo", "constancia_que_prueba", "documentos_para_llevar", "plazo", "causas_de_inadmision", "abogado", "excepciones", "norma_requisito", "fuente", "verificado"]
PROHIBIDO = re.compile(r"\b(ilegal(es)?|es legal|no es legal|legalmente|delincuente|culpable|inocente|ganar[aá]s?|gane|vas a ganar|seguro que)\b", re.I)
CURVAS = re.compile(r"[«»“”]")
filas, alertas = {}, []
for g in "ABC":
    f = os.path.join(AQUI, f"requisitos_{g}_validado.csv")
    if not os.path.exists(f): alertas.append(("—", "archivo", f"falta requisitos_{g}_validado.csv")); continue
    for x in csv.DictReader(open(f, encoding="utf-8")):
        i = x["id_submateria"].strip()
        if i in filas: alertas.append((i, "id", "duplicado"))
        filas[i] = x
for i in tax:
    if i not in filas: alertas.append((i, "id", "sin fila de requisitos"))
for i, x in filas.items():
    if i not in tax: alertas.append((i, "id", "no existe en la taxonomía")); continue
    for c in CAMPOS:
        v = (x.get(c) or "").strip()
        if not v and c not in ("excepciones",): alertas.append((i, c, "vacío"))
        if PROHIBIDO.search(v) and c not in ("norma_requisito", "fuente"): alertas.append((i, c, f"lenguaje: '{PROHIBIDO.search(v).group(0)}'"))
        if CURVAS.search(v): alertas.append((i, c, "comillas curvas"))
    rp = x["requisito_previo"].lower(); conc = tax[i]["conciliacion_previa"]
    if conc == "requisito" and "concilia" not in rp: alertas.append((i, "coherencia", f"taxonomía dice conciliación requisito y el requisito previo no la menciona"))
    if conc in ("no se concilia",) and re.search(r"(debes|tienes que|es obligatori\w*)[^.]{0,40}concilia", rp): alertas.append((i, "coherencia", "taxonomía dice no se concilia y el requisito la pide"))
    if (x.get("validacion") or "").strip() == "retirar": alertas.append((i, "validacion", "retirada por el verificador: queda remitida a confirmar"))
w = csv.writer(open(os.path.join(AQUI, "revision_automatica.csv"), "w", encoding="utf-8", newline=""))
w.writerow(["id_submateria", "campo", "alerta"]); w.writerows(alertas)
print(f"{len(filas)} filas · {len(alertas)} alertas")
for a in alertas: print("  ", *a)
