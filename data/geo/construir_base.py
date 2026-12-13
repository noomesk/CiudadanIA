"""Base de entidades a georreferenciar (ENTIAPP, equipo CiudadanIA, 12-dic-2026).
Une LegalApp (MinJusticia) y sedes_por_localidad, asigna el código de entidad de la
taxonomía y el código DANE, y marca si la coordenada de LegalApp es un centroide municipal."""
import csv, collections, os, unicodedata, re
AQUI = os.path.dirname(os.path.abspath(__file__)); RAIZ = os.path.dirname(AQUI)
def norm(s):
    s = unicodedata.normalize("NFD", (s or "").upper()); s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"\(.*?\)", "", s); s = re.sub(r"[^A-Z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()
MAPA = [  # (contiene, código, capa)
    ("COMISARIA DE FAMILIA", "COM", "Familia"), ("DEFENSORIA DE FAMILIA", "ICBF", "Familia"), ("INSTITUTO COLOMBIANO DE BIENESTAR", "ICBF", "Familia"),
    ("INSPECCION DE POLICIA", "INS", "Convivencia y policía"), ("CENTRO DE CONVIVENCIA", "CJ", "Acceso a la justicia"), ("CASA DE JUSTICIA", "CJ", "Acceso a la justicia"),
    ("PERSONERIA", "PER", "Ministerio Público"), ("PROCURADURIA", "PRO", "Ministerio Público"), ("DEFENSORIA DEL PUEBLO", "DEF", "Ministerio Público"),
    ("CENTRO DE CONCILIACION", "CC", "Acceso a la justicia"), ("CONSULTORIO JURIDICO", "CJU", "Acceso a la justicia"), ("CENTROS DE ARBITRAJE", "CC", "Acceso a la justicia"),
    ("NOTARIA", "NOT", "Registro y notariado"), ("REGISTRADURIA", "REG", "Registro y notariado"), ("OFICINAS DE REGISTRO DE INSTRUMENTOS", "ORIP", "Registro y notariado"),
    ("JUZGADO DE FAMILIA", "JFA", "Juzgados"), ("JUZGADO DE MENORES", "JFA", "Juzgados"), ("JUZGADO PROMISCUO MUNICIPAL", "JCM", "Juzgados"), ("JUZGADO CIVIL", "JCM", "Juzgados"),
    ("JUZGADO DE PEQUENAS CAUSAS", "JCM", "Juzgados"), ("JUZGADO LABORAL", "JLA", "Juzgados"), ("JUZGADO ADMINISTRATIVO", "JAD", "Juzgados"),
    ("JUZGADO DE EJECUCION DE PENAS", "JEP", "Juzgados"), ("JUZGADO PENAL PARA ADOLESCENTES", "JPA", "Juzgados"), ("JUZGADO PENAL", "JPE", "Juzgados"),
    ("JUZGADO PROMISCUO DEL CIRCUITO", "JPC", "Juzgados"), ("JUEZ DE RESTITUCION", "JRT", "Juzgados"), ("CENTROS DE SERVICIOS ADMINISTRATIVOS", "CSJ", "Juzgados"),
    ("INSPECCION DE TRABAJO", "ITR", "Trabajo y seguridad social"), ("COLPENSIONES", "COLP", "Trabajo y seguridad social"), ("BEPS", "COLP", "Trabajo y seguridad social"),
    ("FISCALIA", "FIS", "Penal y víctimas"), ("MEDICINA LEGAL", "MED", "Penal y víctimas"), ("POLICIA NACIONAL", "POL", "Convivencia y policía"),
    ("INSTITUTO NACIONAL PENITENCIARIO", "INPEC", "Penal y víctimas"), ("UNIDAD ADMINISTRATIVA ESPECIAL PARA LA ATENCI", "UV", "Penal y víctimas"),
    ("UNIDAD DE RESTITUCION", "URT", "Tierras y ambiente"), ("AGENCIA NACIONAL DE TIERRAS", "ANT", "Tierras y ambiente"), ("CORPORACION AUTONOMA", "CAR", "Tierras y ambiente"),
    ("UNIDAD NACIONAL DE PROTECCION", "UNP", "Penal y víctimas"), ("MIGRACION COLOMBIA", "MIG", "Trámites del Estado"),
    ("ALCALDIA", "ALC", "Trámites del Estado"), ("SECRETARIA DE TRANSITO", "TTO", "Trámites del Estado"), ("OFICINA DE TRANSITO", "TTO", "Trámites del Estado"),
    ("SECRETARIA DE SALUD", "SSM", "Trámites del Estado"), ("SECRETARIA DE EDUCACION", "SED", "Trámites del Estado"),
    ("SUPERINTENDENCIA DE SERVICIOS PUBLICOS", "SSP", "Superintendencias"), ("SUPERINTENDENCIA DE INDUSTRIA", "SIC", "Superintendencias"),
    ("SUPERINTENDENCIA FINANCIERA", "SFC", "Superintendencias"), ("DEFENSOR DEL CONSUMIDOR FINANCIERO", "SFC", "Superintendencias"),
    ("SUPERINTENDENCIA NACIONAL DE SALUD", "SNS", "Superintendencias"), ("SUPERINTENDENCIA DE SOCIEDADES", "SSO", "Superintendencias"),
    ("JEP", "JEPAZ", "Penal y víctimas"),
]
def codigo(tipo):
    t = norm(tipo)
    for k, c, capa in MAPA:
        if k in t: return c, capa
    return "", ""
# DANE por (departamento, municipio)
dane = {}
for x in csv.DictReader(open(os.path.join(RAIZ, "directorio_puertas.csv"), encoding="utf-8")):
    dane[(norm(x["departamento"]), norm(x["municipio"]))] = x["codigo_dane"]
    dane.setdefault(("*", norm(x["municipio"])), []).append(x["codigo_dane"]) if False else None
f_div = os.path.join(AQUI, "fuentes", "divipola_centroides.csv")
if os.path.exists(f_div):
    for x in csv.DictReader(open(f_div, encoding="utf-8")):
        dane.setdefault((norm(x["departamento"]), norm(x["municipio"])), x["codigo_dane"].zfill(5))
mun_unico = collections.defaultdict(set)
for (d, m), c in dane.items(): mun_unico[m].add(c)
ALIAS_D = {"BOGOTA D C": "BOGOTA D C", "BOGOTA": "BOGOTA D C", "SAN ANDRES": "ARCHIPIELAGO DE SAN ANDRES PROVIDENCIA Y SANTA CATALINA", "VALLE": "VALLE DEL CAUCA", "NORTE SANTANDER": "NORTE DE SANTANDER"}
ALIAS_M = {"SAN ENSTANISLAO": "SAN ESTANISLAO", "CHIBOLO": "CHIVOLO", "MOMPOS": "MOMPOX", "CALI": "SANTIAGO DE CALI", "CUCUTA": "SAN JOSE DE CUCUTA", "SANTAFE DE ANTIOQUIA": "SANTA FE DE ANTIOQUIA",
           "DON MATIAS": "DONMATIAS", "SAN JUAN DE RIO SECO": "SAN JUAN DE RIOSECO", "LEGUIZAMO": "PUERTO LEGUIZAMO", "SAN PEDRO": "SAN PEDRO DE LOS MILAGROS",
           "SAN VICENTE": "SAN VICENTE FERRER", "CERRO SAN ANTONIO": "CERRO DE SAN ANTONIO", "SAN ANDRES SOTAVENTO": "SAN ANDRES DE SOTAVENTO", "SINCE": "SAN LUIS DE SINCE", "PALMITO": "SAN ANTONIO DE PALMITO", "TOLU VIEJO": "SAN JOSE DE TOLUVIEJO"}
def cod_dane(dep, mun):
    d, m = norm(dep), norm(mun)
    d = ALIAS_D.get(d, d)
    if (d, m) in dane: return dane[(d, m)]
    for (dd, mm), c in dane.items():
        if mm == m and (dd.startswith(d[:5]) or d.startswith(dd[:5])): return c
    m = ALIAS_M.get(m, m)
    if len(mun_unico.get(m, ())) == 1: return next(iter(mun_unico[m]))
    cand = [c for (dd, mm), c in dane.items() if (dd.startswith(d[:5]) or d.startswith(dd[:5])) and m and (set(m.split()) <= set(mm.split()) or m in mm or mm in m)]
    if len(cand) == 1: return cand[0]
    if m.startswith("BOGOTA"): return "11001"
    return ""
def cod_dane_sin_municipio(dep, nombre, tel):
    """LegalApp deja el municipio vacío en algunas sedes. Se infiere solo cuando hay una señal clara."""
    d = ALIAS_D.get(norm(dep), norm(dep)); t = re.sub(r"\D", "", tel or "")
    if (d, d) in dane: return dane[(d, d)], dep.strip()  # Arauca (Arauca), Boyacá (Boyacá)
    if d == "BOLIVAR":  # hay municipios Bolívar en Cauca, Valle y Santander, y Ciudad Bolívar en Antioquia: se decide por el indicativo
        if "CAUCA" in norm(nombre) or t.startswith("572827"): return "19100", "BOLÍVAR"
        if t.startswith("57222") or t.startswith("572229") or (len(t) == 7 and t[:3] in ("222", "229")) or re.search(r"NARANJAL|PRIMAVERA|LA TULIA", norm(nombre)):
            return "76100", "BOLÍVAR"  # Bolívar (Valle) y sus corregimientos
        if t.startswith("574"): return "05101", "CIUDAD BOLÍVAR"
        if t.startswith("577"): return "68101", "BOLÍVAR"
        if t.startswith("575"): return "13001", "CARTAGENA DE INDIAS"
    return "", ""
def corregir_municipio(cd, nombre, tel, lat, lon):
    """Errores de municipio de LegalApp que se corrigen con señal clara:
    - Armenia (Quindío) aparece como Armenia (Antioquia): se decide por la coordenada de LegalApp, el indicativo 576 o el nombre.
    - Las sedes "de Buga" aparecen en Bugalagrande."""
    n, t = norm(nombre), re.sub(r"\D", "", tel or "")
    if cd == "05059" and ((lat is not None and 4.3 < lat < 4.8 and -75.9 < lon < -75.5) or t.startswith("576") or "QUINDIO" in n):
        return "63001", "ARMENIA"
    if cd == "76113" and re.search(r"\bDE (GUADALAJARA DE )?BUGA\b", n):
        return "76111", "GUADALAJARA DE BUGA"
    return cd, None
dane_nombre = {}
for x in csv.DictReader(open(f_div, encoding="utf-8")): dane_nombre[(x["departamento"], x["municipio"])] = x["codigo_dane"]
ORIP_SNR = collections.defaultdict(set)
f_snr = os.path.join(AQUI, "fuentes", "snr_sedes.csv")
if os.path.exists(f_snr):
    for x in csv.DictReader(open(f_snr, encoding="utf-8")):
        if x["codigo_entidad"] == "ORIP": ORIP_SNR[norm(x["municipio"])].add(x["codigo_dane"])
ORIP_ALIAS = {"PATIA EL BORDO": "19532", "SAN ANDRES ISLA": "88001", "MOMPOS": "13468", "PUERTO INIRIDA": "94001", "AGUA DE DIOS": "25001",
              "SALAZAR DE LAS PALMAS": "54660", "SANTA ROSA DE VITERBO": "15693", "SANTA ROSA D": "15693", "SAN ANDRES I": "88001"}
# --- Sedes cuyo nombre dice en qué municipio están ("Estación de Policía de Caldono", "Registraduría municipal de Gamarra",
# "Defensoría de familia del centro zonal Yopal") pero que LegalApp registra en otro municipio.
MUN_DANE = collections.defaultdict(set)   # nombre normalizado del municipio -> códigos DANE
DEP_DE = {}
for (d_, m_), cc in dane_nombre.items():
    MUN_DANE[norm(m_)].add(cc); DEP_DE[cc] = norm(d_)
    for alias in re.findall(r"^(?:SAN |SANTA |PUERTO |VILLA |EL |LA |LOS |LAS )?\S+(?: DE \S+)?", norm(m_))[:0]: pass
for corto, largo in {"CALI": "SANTIAGO DE CALI", "CARTAGENA": "CARTAGENA DE INDIAS", "CUCUTA": "SAN JOSE DE CUCUTA", "BUGA": "GUADALAJARA DE BUGA",
                     "MOMPOS": "SANTA CRUZ DE MOMPOX", "MOMPOX": "SANTA CRUZ DE MOMPOX", "TOLU": "SANTIAGO DE TOLU", "TUMACO": "SAN ANDRES DE TUMACO",
                     "LEYVA": "VILLA DE LEYVA", "UBATE": "VILLA DE SAN DIEGO DE UBATE", "MARIQUITA": "SAN SEBASTIAN DE MARIQUITA"}.items():
    if largo in MUN_DANE: MUN_DANE[corto] |= MUN_DANE[largo]
CP_NOM = collections.defaultdict(set)   # centros poblados por municipio: "Subestación de Policía de Montebello" en Cali es un corregimiento de Cali
f_cp = os.path.join(AQUI, "fuentes", "divipola_centros_poblados.csv")
if os.path.exists(f_cp):
    for x in csv.DictReader(open(f_cp, encoding="utf-8")):
        cdm = next((x[k] for k in ("codigo_dane", "codigo_municipio", "cod_mpio") if x.get(k)), "")
        nom = next((x[k] for k in ("centro_poblado", "nombre_centro_poblado", "nombre") if x.get(k)), "")
        if cdm and nom: CP_NOM[cdm[:5]].add(norm(nom))
PROVINCIAS = r"GARCIA ROVIRA|MAGDALENA MEDIO|BAJO CAUCA|ALTO SAN JORGE|SABANA CENTRO|SABANA OCCIDENTE|ALTO MAGDALENA"
DEPTOS = {v for v in DEP_DE.values()}
RX_MUN_B = re.compile(r"\b(" + "|".join(sorted((re.escape(m) for m in MUN_DANE if len(m) >= 4), key=len, reverse=True)) + r")\b")
CZ_ICBF = {}
f_icbf = os.path.join(AQUI, "fuentes", "nacional_icbf.csv")
if os.path.exists(f_icbf):
    for x in csv.DictReader(open(f_icbf, encoding="utf-8")):
        CZ_ICBF.setdefault(norm(re.sub(r"^CZ\s+", "", x["nombre"], flags=re.I)), set()).add(x["codigo_dane"])
NOMBRA_SEDE = {"POL", "REG", "UV", "PRO", "PER", "ALC", "COM", "INS", "DEF", "TTO", "MED", "CJ", "JCM", "JPE", "JFA", "JLA", "JAD", "JPA", "JPC", "NOT", "ORIP", "INPEC", "COLP", "SSM"}
def dane_por_nombre(c, nombre, dep, cd):
    """Si el nombre nombra un solo municipio distinto del registrado, devuelve su DANE: el del mismo departamento,
    el del departamento escrito tras el guion, o el único del país con ese nombre. Si hay duda, deja el registrado."""
    if cd == "11001": return cd  # Bogotá: los nombres de localidades (San Cristóbal, Kennedy, Suba) coinciden con municipios
    n = norm(nombre); propio = {norm(m) for (d, m), cc in dane_nombre.items() if cc == cd}
    if c == "ICBF":
        m = re.search(r"CENTRO ZONAL (.+)$", n)
        if m:
            cz = CZ_ICBF.get(m.group(1).strip()) or CZ_ICBF.get(re.sub(r"^DE ", "", m.group(1).strip()))
            if cz and len(cz) == 1: return next(iter(cz))
            n = m.group(1)
        else: return cd
    elif c not in NOMBRA_SEDE: return cd
    partes = n.split(" - "); n = norm(nombre.split(" - ")[0]); dep_g = norm(nombre.split(" - ")[1]) if len(nombre.split(" - ")) > 1 else ""
    if c == "ICBF": n = m.group(1)
    n = re.sub(PROVINCIAS, " ", n); n = re.sub(r"\bBARRIO \S+( \S+)?", " ", n)
    if any(re.search(r"\b" + re.escape(cp) + r"\b", n) for cp in CP_NOM.get(cd, ()) if len(cp) >= 4 and cp not in propio): return cd
    hall = [h for h in RX_MUN_B.findall(n) if h not in DEPTOS or h in propio]
    if not hall or any(h in propio or any(h in p_ or p_ in h for p_ in propio) for h in hall): return cd
    otros = {h for h in hall}
    if len(otros) != 1: return cd
    cods = MUN_DANE[otros.pop()]
    for d_ in (norm(dep), dep_g):
        en = {cc for cc in cods if DEP_DE[cc] == d_ or (d_ and d_ in DEP_DE[cc])}
        if len(en) == 1: return next(iter(en))
    if c == "INS" or (c == "POL" and re.search(r"SUBESTACI|PUESTO|\bCAI\b", n)): return cd  # suelen estar en corregimientos: solo dentro del departamento
    return next(iter(cods)) if len(cods) == 1 else cd
def dane_del_nombre(c, nombre, dep, cd):
    """Notarías y oficinas de registro: LegalApp las pone a menudo en otro municipio del departamento,
    pero el nombre dice cuál es ("Notaría Única de Teorama - Norte de Santander"). Si el nombre nombra
    sin ambigüedad otro municipio del mismo departamento, se usa ese."""
    if c not in ("NOT", "ORIP"): return cd
    n = norm(nombre.split(" - ")[0])
    m = re.search(r".*\bDE ([A-Z ]+)$", n)
    if not m: return cd
    mun = re.sub(r"^(EL CIRCULO DE |CIRCULO DE )", "", m.group(1)).strip()
    if c == "ORIP":  # las 197 oficinas de la SNR son la lista completa: si el nombre apunta a una sola, manda esa
        for k, v in ORIP_ALIAS.items():
            if k in n: return v
        for suf in [n.split(" DE ", i)[-1] for i in range(1, n.count(" DE ") + 1)][::-1]:
            cands = ORIP_SNR.get(suf, set()) or set().union(*[v for k, v in ORIP_SNR.items() if k.endswith(" " + suf) or k.startswith(suf + " ")] or [set()])
            if len(cands) == 1: return next(iter(cands))
    if cd and norm(mun) in {norm(m) for (d, m), cc in dane_nombre.items() if cc == cd}: return cd
    return cod_dane(dep, mun) or cd
filas = []; n_nombre = 0
la = list(csv.DictReader(open(os.path.join(RAIZ, "legalapp_instituciones.csv"), encoding="utf-8")))
pc = collections.Counter((x["latitud"], x["longitud"]) for x in la if x["latitud"])
for x in la:
    if x["tipo_institucion"] in ("CONCILIADOR EN EQUIDAD",): continue
    c, capa = codigo(x["tipo_institucion"])
    if not c: continue
    cd_forzado = ""
    if not x["municipio"].strip():
        cd_forzado, mn = cod_dane_sin_municipio(x["departamento"], x["nombre"], x["telefono"])
        if cd_forzado: x["municipio"] = mn
    try: lat, lon = float(x["latitud"]), float(x["longitud"])
    except ValueError: lat = lon = None
    centroide = bool(lat is not None and pc[(x["latitud"], x["longitud"])] >= 3)
    cd_forzado, mn = corregir_municipio(cd_forzado or cod_dane(x["departamento"], x["municipio"]), x["nombre"], x["telefono"], lat, lon)
    if mn: x["municipio"] = mn; x["departamento"] = {"63001": "QUINDÍO", "76111": "VALLE DEL CAUCA"}[cd_forzado]
    antes = cd_forzado or cod_dane(x["departamento"], x["municipio"]); nuevo = dane_del_nombre(c, x["nombre"], x["departamento"], antes)
    if not nuevo or nuevo == antes: nuevo = dane_por_nombre(c, x["nombre"], x["departamento"], antes)
    if nuevo and nuevo != antes:
        cd_forzado = nuevo; x["departamento"], x["municipio"] = next(k for k, cc in dane_nombre.items() if cc == nuevo); n_nombre += 1
    filas.append(dict(id=f"LA{x['id']}", fuente_registro="LegalApp (MinJusticia)", codigo_entidad=c, capa=capa, tipo_institucion=x["tipo_institucion"].strip(),
        nombre=x["nombre"].strip(), departamento=x["departamento"].strip(), municipio=x["municipio"].strip(), codigo_dane=cd_forzado or cod_dane(x["departamento"], x["municipio"]),
        localidad=x["localidad"].strip(), direccion=x["direccion"].strip(), telefono=x["telefono"].strip(), correo=x["correo"].strip(), web=(x["web"] or x["portal_web"]).strip(),
        horario=x["horario"].strip(), lat_legalapp=x["latitud"] if lat is not None and lat != 0 else "", lon_legalapp=x["longitud"] if lat is not None and lat != 0 else "",
        legalapp_es_centroide="sí" if centroide else ("sin dato" if not lat else "no")))
TIPO_SL = {"inspeccion_policia": ("INS", "Convivencia y policía", "INSPECCIÓN DE POLICÍA"), "comisaria_familia": ("COM", "Familia", "COMISARÍA DE FAMILIA"),
           "personeria_local": ("PER", "Ministerio Público", "PERSONERÍA LOCAL"), "casa_justicia": ("CJ", "Acceso a la justicia", "CASA DE JUSTICIA")}
for i, x in enumerate(csv.DictReader(open(os.path.join(RAIZ, "sedes_por_localidad.csv"), encoding="utf-8")), 1):
    c, capa, t = TIPO_SL[x["tipo"]]
    filas.append(dict(id=f"SL{i}", fuente_registro="Sedes por localidad (equipo, " + x["fecha_dato"] + ")", codigo_entidad=c, capa=capa, tipo_institucion=t,
        nombre=x["nombre"], departamento="", municipio=x["ciudad"], codigo_dane=x["codigo_dane"], localidad=x["localidad_o_comuna"], direccion=x["direccion"],
        telefono=x["telefono"], correo=x["correo"], web=x["fuente_url"], horario=x["horario"], lat_legalapp="", lon_legalapp="", legalapp_es_centroide="sin dato"))
cols = list(filas[0].keys())
with open(os.path.join(AQUI, "base_entidades.csv"), "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(filas)
print(n_nombre, "notarías u oficinas de registro reubicadas por su nombre;", len(filas), "entidades;", sum(1 for x in filas if not x["codigo_dane"]), "sin DANE;",
      collections.Counter(x["legalapp_es_centroide"] for x in filas))
print(collections.Counter(x["codigo_entidad"] for x in filas).most_common())
