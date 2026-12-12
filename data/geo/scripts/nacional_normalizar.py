"""Normaliza las fuentes nacionales descargadas por nacional_descargar.py al formato del BRIEF_GEO.
Salida: geo/fuentes/nacional_<entidad>.csv + geo/fuentes/nacional_resumen.json
Ejecutar: python3 -I nacional_normalizar.py
"""
import csv, json, math, os, re, unicodedata, collections

GEO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = os.path.join(GEO, 'fuentes')
COLS = ['fuente_id','fuente','codigo_entidad','tipo','nombre','departamento','municipio','codigo_dane',
        'direccion','lat','lon','precision','fecha_dato','url_fuente','licencia']
RESUMEN = {}

def norm(s):
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().upper()
    s = re.sub(r'[^A-Z0-9 ]', ' ', s)
    s = re.sub(r'\b(D C|DC|DISTRITO CAPITAL|DE|DEL|LA|EL|LOS|LAS)\b', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()

def load(folder, name='datos.json'):
    return json.load(open(os.path.join(F, folder, name), encoding='utf-8'))

# --- DIVIPOLA: nombres -> DANE y centroides municipales (MinTIC kqut-4h4r trae latitud_municipio) ---
MUN = {}           # dane -> (dep, mun, lat, lon)
BYNAME = {}        # (dep_norm, mun_norm) -> dane
BYMUN = collections.defaultdict(set)
for r in load('datosgov_mintic_entidades'):
    d = str(r.get('divipola_municipio') or '').zfill(5)
    if not d.strip('0'): continue
    try: la, lo = float(r['latitud_municipio']), float(r['longitud_municipio'])
    except Exception: continue
    MUN[d] = (r.get('departamento'), r.get('municipio'), la, lo)
CAB = {}          # dane -> (lat, lon) de la cabecera municipal (DANE, tipo CM)
for r in load('datosgov_dane_centros_poblados'):
    if str(r.get('codigo_centro_poblado', '')).endswith('000'):
        try: CAB[str(r['codigo_municipio']).zfill(5)] = (float(r['latitud'].replace(',', '.')), float(r['longitud'].replace(',', '.')))
        except Exception: pass
for d, (dep, mun, la, lo) in MUN.items():
    m0 = re.split(r'\s+-\s+', mun or '')[0]   # MinTIC agrega ' - Departamento' a los homónimos
    BYNAME[(norm(dep), norm(m0))] = d
    BYMUN[norm(m0)].add(d)
ALIAS = {'BOGOTA':'11001','SANTAFE BOGOTA':'11001','CARTAGENA INDIAS':'13001','CARTAGENA':'13001','CUCUTA':'54001',
         'SAN JOSE CUCUTA':'54001','GUADALAJARA BUGA':'76111','BUGA':'76111','SANTIAGO TOLU':'70820','TOLU':'70820',
         'MOMPOS':'13468','SANTA CRUZ MOMPOX':'13468','MARIQUITA':'73443','SAN SEBASTIAN MARIQUITA':'73443',
         'RIOACHA':'44001','RIOHACHA':'44001','CHIBOLO':'47170','UBATE':'25843','VILLA SAN DIEGO UBATE':'25843',
         'PURIFICACION':'73585','ESPINAL':'73268','EL ESPINAL':'73268','PIENDAMO':'19548','PIENDAMO TUNIA':'19548',
         'SAN ANDRES':'88001','SAN ANDRES ISLA':'88001','LOPEZ MICAY':'19418','TUMACO':'52835','SAN ANDRES TUMACO':'52835'}

def dane_por_nombre(dep, mun):
    m = norm(re.split(r'\s+-\s+', str(mun or ''))[0]); dp = norm(dep)
    dp = {'SAN ANDRES': 'ARCHIPIELAGO SAN ANDRES PROVIDENCIA Y SANTA CATALINA', 'BOGOTA': 'BOGOTA'}.get(dp, dp)
    m = re.sub(r'\b(MUNICIPIO|DISTRITO ESPECIAL|DISTRITO TURISTICO|DISTRITO)\b', '', m).strip()
    if (dp, m) in BYNAME: return BYNAME[(dp, m)]
    if m in ALIAS: return ALIAS[m]
    c = BYMUN.get(m)
    if c and len(c) == 1: return next(iter(c))
    if c and dp and len(dp) > 2:
        for d in c:
            if norm(MUN[d][0]).startswith(dp[:5]): return d
    return ''

def dist_km(a, b, c, d):
    p = math.pi / 180
    x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))

def dms(s):
    """Convierte 6°18'27.0"N / -072° 58' 10,13'' / -4°12'35.7" a decimal."""
    if s is None: return None
    t = str(s).replace('\xa0', ' ').replace(',', '.').strip()
    neg = t.startswith('-') or t.upper().endswith(('S', 'W', 'O'))
    nums = re.findall(r'\d+(?:\.\d+)?', t)
    if not nums: return None
    v = float(nums[0]) + (float(nums[1]) / 60 if len(nums) > 1 else 0) + (float(nums[2]) / 3600 if len(nums) > 2 else 0)
    return -v if neg else v

def fnum(x):
    try:
        v = float(str(x).replace(',', '.'))
        return v if math.isfinite(v) else None
    except Exception: return None

def fix_latlon(la, lo):
    """Corrige el cruce lat/lon frecuente en las fuentes."""
    if la is None or lo is None: return None, None
    if -4.3 <= lo <= 13.5 and -82 <= la <= -66.8: la, lo = lo, la
    if not (-4.3 <= la <= 13.5 and -82 <= lo <= -66.8): return None, None
    return la, lo

class Writer:
    def __init__(self, entidad):
        self.entidad, self.rows, self.stats, self.desc = entidad, [], collections.Counter(), []
    def add(self, fuente_id, fuente, cod, tipo, nombre, dep, mun, dane, direccion, la, lo, fecha, url, lic, precision='sede_oficial'):
        self.stats['filas_fuente'] += 1
        la, lo = fix_latlon(la, lo)
        if la is None:
            self.stats['sin_coordenada_valida'] += 1; return
        dane = str(dane or '').strip()
        dane = dane.zfill(5) if dane.isdigit() and int(dane) > 0 else dane_por_nombre(dep, mun)
        if not re.fullmatch(r'\d{5}', dane or ''): dane = ''
        nombre = re.sub(r'\S+@\S+', '', str(nombre or '')); direccion = re.sub(r'\S+@\S+', '', str(direccion or ''))
        def lejos(d):
            if d not in MUN: return 0
            a = dist_km(la, lo, MUN[d][2], MUN[d][3]); b = dist_km(la, lo, *CAB[d]) if d in CAB else a
            return min(a, b)
        if dane in MUN and lejos(dane) > 50:
            alt = dane_por_nombre(dep, mun)
            if alt and alt != dane and lejos(alt) <= 50:
                dane = alt; self.stats['dane_corregido_por_nombre'] += 1
        if dane in MUN:
            cl, co = MUN[dane][2], MUN[dane][3]
            dk = dist_km(la, lo, cl, co)
            dc = dist_km(la, lo, *CAB[dane]) if dane in CAB else dk
            if dk < 0.15 or dc < 0.03:
                precision = 'centroide_municipio'; self.stats['igual_centroide'] += 1
            elif min(dk, dc) > 50:
                dk = round(min(dk, dc))
                self.stats['descartado_>50km_de_cabecera_y_centroide'] += 1
                self.desc.append([fuente_id, str(nombre)[:60], mun, dane, round(la, 5), round(lo, 5), round(dk)]); return
        else:
            self.stats['sin_dane'] += 1
        self.stats['con_coordenada'] += 1
        self.stats['cod_' + cod] += 1
        self.rows.append(dict(fuente_id=fuente_id, fuente=fuente, codigo_entidad=cod, tipo=tipo,
                              nombre=re.sub(r'\s+', ' ', str(nombre or '')).strip(), departamento=dep or '',
                              municipio=mun or '', codigo_dane=dane, direccion=re.sub(r'\s+', ' ', str(direccion or '')).strip(),
                              lat=f'{la:.6f}', lon=f'{lo:.6f}', precision=precision, fecha_dato=fecha,
                              url_fuente=url, licencia=lic))
    def write(self):
        # duplicados exactos (mismo nombre y punto)
        seen, out = set(), []
        for r in self.rows:
            k = (r['codigo_entidad'], norm(r['nombre']), r['lat'], r['lon'])
            if k in seen: self.stats['duplicado_exacto'] += 1; continue
            seen.add(k); out.append(r)
        pts = collections.Counter((r['lat'], r['lon']) for r in out)
        self.stats['puntos_distintos'] = len(pts)
        self.stats['filas_salida'] = len(out)
        p = os.path.join(F, f'nacional_{self.entidad}.csv')
        with open(p, 'w', newline='', encoding='utf-8') as fh:
            w = csv.DictWriter(fh, fieldnames=COLS); w.writeheader(); w.writerows(out)
        RESUMEN[self.entidad] = dict(self.stats); RESUMEN[self.entidad]['descartes'] = self.desc
        print(self.entidad, dict(self.stats))

def meta_fecha(folder):
    import time
    m = load(folder, 'metadata.json')
    ts = m.get('rowsUpdatedAt') or m.get('viewLastModified')
    lic = (m.get('license') or {}).get('name') or m.get('licenseId') or 'Sin licencia declarada en datos.gov.co'
    return time.strftime('%Y-%m-%d', time.gmtime(ts)) if ts else '', lic

# ---------------- Fiscalía (ArcGIS de la FGN) ----------------
def ag_date(name):
    import time
    m = load('fgn_arcgis', name + '_layer.json')
    ts = (m.get('editingInfo') or {}).get('lastEditDate') or (m.get('editingInfo') or {}).get('dataLastEditDate')
    return time.strftime('%Y-%m-%d', time.gmtime(ts / 1000)) if ts else ''

LIC_FGN = 'Capa pública ArcGIS Online de la FGN (fiscaliagn.maps.arcgis.com); sin licencia explícita: uso informativo con atribución'
def fiscalia():
    w = Writer('fiscalia'); wp = Writer('policia')
    # 1) Directorio completo: 5.104 despachos -> agregamos por sede (punto + dirección + municipio)
    name = 'directorio_completo'; fecha = ag_date(name)
    url = 'https://services.arcgis.com/lq8KepGWoqMa93pJ/arcgis/rest/services/DirectorioFiscaliaCompleto/FeatureServer/0'
    sedes = collections.OrderedDict()
    for f in load('fgn_arcgis', name + '.json')['features']:
        a = f['attributes']; g = f.get('geometry') or {}
        la, lo = g.get('y', a.get('LATITUD')), g.get('x', a.get('LONGITUD'))
        k = (round(la or 0, 5), round(lo or 0, 5), norm(a.get('DIRECCION')))
        s = sedes.setdefault(k, {'a': a, 'la': la, 'lo': lo, 'tipos': collections.Counter(), 'n': 0})
        s['tipos'][a.get('TIPOUNIDAD') or a.get('SERVICIO')] += 1; s['n'] += 1
    for i, (k, s) in enumerate(sedes.items()):
        a = s['a']
        dane = ''
        if a.get('IDDEPARTAMENTO') and a.get('IDMUNICIPIO') is not None:
            dane = f"{int(a['IDDEPARTAMENTO']):02d}{int(a['IDMUNICIPIO']):03d}"
        tipos = '; '.join(t for t, _ in s['tipos'].most_common())
        w.add(f'FGN-DIR-{i+1}', 'FGN ArcGIS DirectorioFiscaliaCompleto (agregado por sede)', 'FIS',
              f'Sede Fiscalía ({s["n"]} despachos): {tipos}'[:300],
              f'Fiscalía - {a.get("SECCIONAL") or ""} - {a.get("MUNICIPIO") or ""}', a.get('DEPARTAMENTO'), a.get('MUNICIPIO'),
              dane, a.get('DIRECCION'), s['la'], s['lo'], fecha, url, LIC_FGN)
    # 2) Sitios de denuncia Fiscalía + Policía
    name = 'denuncia_fiscalia_policia'; fecha = ag_date(name)
    url = 'https://services.arcgis.com/lq8KepGWoqMa93pJ/arcgis/rest/services/Directorio/FeatureServer/0'
    for f in load('fgn_arcgis', name + '.json')['features']:
        a = f['attributes']; g = f.get('geometry') or {}
        la, lo = g.get('y', a.get('LATITUD')), g.get('x', a.get('LONGITUD'))
        ent = a.get('ENTIDAD') or ''
        dane = a.get('IDMUNICIPIO') if (a.get('IDMUNICIPIO') or 0) > 1000 else ''
        if 'POLIC' in ent.upper():
            wp.add(f'FGN-DEN-{a["OBJECTID"]}', 'FGN ArcGIS Directorio de sitios de denuncia (Fiscalía y Policía)', 'POL',
                   'Recepción de denuncias - ' + (a.get('UNIDAD') or 'unidad policial'), a.get('UNIDAD') or a.get('SECCIONAL'),
                   a.get('DEPARTAMENTO'), a.get('MUNICIPIO'), dane, a.get('DIRECCION'), la, lo, fecha, url, LIC_FGN)
        else:
            w.add(f'FGN-DEN-{a["OBJECTID"]}', 'FGN ArcGIS Directorio de sitios de denuncia (Fiscalía y Policía)', 'FIS',
                  (a.get('TIPOUNIDAD') or a.get('SERVICIO') or 'Recepción de denuncias'),
                  ' - '.join(x for x in [a.get('UNIDAD'), a.get('SECCIONAL')] if x), a.get('DEPARTAMENTO'), a.get('MUNICIPIO'),
                  dane, a.get('DIRECCION'), la, lo, fecha, url, LIC_FGN)
    # 3) Puntos de recepción de denuncias (capa de 2017)
    name = 'recepcion_denuncias_2017'; fecha = ag_date(name)
    url = 'https://services.arcgis.com/lq8KepGWoqMa93pJ/arcgis/rest/services/ServiciosFiscalia/FeatureServer/0'
    for f in load('fgn_arcgis', name + '.json')['features']:
        a = f['attributes']; g = f.get('geometry') or {}
        dane = f"{int(a['IDDEPARTAMENTO']):02d}{int(a['IDMUNICIPIO']):03d}" if a.get('IDDEPARTAMENTO') and a.get('IDMUNICIPIO') is not None else ''
        w.add(f'FGN-REC-{a["OBJECTID"]}', 'FGN ArcGIS RecepcionDenunciasFiscalia (capa 2017)', 'FIS',
              a.get('TIPOUNIDAD') or 'Recepción de denuncias', ' - '.join(x for x in [a.get('TIPOUNIDAD'), a.get('UNIDAD'), a.get('SECCIONAL')] if x),
              a.get('DEPARTAMENTO'), a.get('MUNICIPIO'), dane, a.get('DIRECCION'), g.get('y', a.get('LATITUD')), g.get('x', a.get('LONGITUD')),
              fecha, url, LIC_FGN)
    # 4) CAF
    name = 'caf'; fecha = ag_date(name)
    url = 'https://services.arcgis.com/lq8KepGWoqMa93pJ/arcgis/rest/services/CAF/FeatureServer/0'
    for f in load('fgn_arcgis', name + '.json')['features']:
        a = f['attributes']; g = f.get('geometry') or {}
        la, lo = a.get('X'), a.get('Y')   # X/Y vienen cruzados en la fuente; fix_latlon los ordena
        if g: la, lo = g.get('y'), g.get('x')
        w.add(f'FGN-CAF-{a["OBJECTID"]}', 'FGN ArcGIS capa CAF', 'FIS', 'CAF Fiscalía', 'CAF ' + str(a.get('CAF') or ''),
              a.get('SECCIONAL'), a.get('CAF'), '', a.get('DIRECCIÓN'), la, lo, fecha, url, LIC_FGN)
    w.write(); return wp

def socrata_url(i): return f'https://www.datos.gov.co/resource/{i}.json'

def inpec():
    w = Writer('inpec'); fecha, lic = meta_fecha('datosgov_inpec')
    for r in load('datosgov_inpec'):
        w.add('INPEC-' + str(r.get('cod_establecimiento')), 'datos.gov.co 24zf-4cfu Directorio de Establecimientos de Reclusión (INPEC)',
              'INPEC', r.get('clasificaci_n_art_11_ley') or 'Establecimiento de reclusión', r.get('nombre_establecimiento_sisipec'),
              r.get('departamento'), r.get('ciudad'), r.get('codigo_divipola'), r.get('direcci_n'),
              dms(r.get('latitud')), dms(r.get('longitud')), fecha, socrata_url('24zf-4cfu'), lic)
    w.write()

def icbf():
    w = Writer('icbf'); fecha, lic = meta_fecha('datosgov_icbf_cz')
    for r in load('datosgov_icbf_cz'):
        la, lo = fnum(r.get('latitud_gd')), fnum(r.get('longitud_gd'))   # vienen cruzadas; fix_latlon corrige
        if la is None: la, lo = dms(r.get('latitud_gds')), dms(r.get('longitud_gds'))
        w.add('ICBF-CZ-' + str(r.get('no')), 'datos.gov.co tkbc-zme7 Georreferenciación de Centros Zonales ICBF', 'ICBF',
              'Centro zonal ICBF (regional ' + str(r.get('regional') or '') + ')', r.get('nombre_centro_zonal'),
              r.get('departamento'), r.get('municipio'), '', r.get('direccion'), la, lo, fecha, socrata_url('tkbc-zme7'), lic)
    w.write()

def comisarias():
    w = Writer('comisarias'); fecha, lic = meta_fecha('datosgov_comisarias')
    for i, r in enumerate(load('datosgov_comisarias')):
        c = r.get('coordenadas_de_ubicaci_n') or ''
        la = lo = None
        mdec = re.match(r'^\s*(-?\d{1,2}\.\d{3,})\s*[,;]\s*(-?\d{2,3}\.\d{3,})\s*$', c)
        if mdec:
            la, lo = float(mdec.group(1)), float(mdec.group(2))
        else:
            parts = re.split(r'(?<=[NSns])\s*(?=\d)', c.strip(), maxsplit=1)
            if len(parts) == 2 and '°' in c: la, lo = dms(parts[0]), dms(parts[1])
        if lo is not None and lo > 0: lo = -lo   # Colombia es longitud oeste
        dane = f"{int(r['c_digo_dane_municipio']):05d}" if str(r.get('c_digo_dane_municipio') or '').isdigit() else ''
        w.add(f'MJD-COM-{i+1}', 'datos.gov.co 7tuu-upb2 Caracterización de las comisarías de familia (MinJusticia)', 'COM',
              'Comisaría de familia', r.get('nombre_comisaria') or 'Comisaría de familia', r.get('nombre'), r.get('nombre_1'), dane,
              r.get('direcci_n_comisara'), la, lo, fecha, socrata_url('7tuu-upb2'), lic)
    w.write()

def unp():
    w = Writer('unp'); fecha, lic = meta_fecha('datosgov_unp')
    for i, r in enumerate(load('datosgov_unp')):
        if r.get('nombre_sede') == 'Nombre SEDE': continue
        w.add(f'UNP-{i}', 'datos.gov.co rjax-8qyz SEDES UNP', 'UNP', 'Sede UNP', 'UNP - ' + str(r.get('nombre_sede') or ''),
              '', r.get('ciudad'), r.get('codigo_dane'), r.get('direcci_n'), fnum(r.get('latitud')), fnum(r.get('longitud')),
              fecha, socrata_url('rjax-8qyz'), lic)
    w.write()

def mintic():
    fecha, lic = meta_fecha('datosgov_mintic_entidades')
    wa, wpers = Writer('alcaldias'), Writer('personerias')
    wn = Writer('entidades_nacionales_sede_central')
    NAC = {'Fiscalía General de la Nación':'FIS','Instituto Nacional de Medicina Legal':'MED','Instituto Nacional Penitenciario':'INPEC',
           'Registraduría Nacional':'REG','Registraduría Distrital':'REG','Ministerio del Trabajo':'ITR','COLPENSIONES':'COLP',
           'Unidad Nacional de Protección':'UNP','Defensoría del Pueblo':'DEF','Procuraduría General':'PRO','Unidad para la Atención y Reparación':'UV',
           'Restitución de Tierras':'URT','Agencia Nacional de Tierras':'ANT','Migración Colombia':'MIG','Superintendencia de Notariado':'SNS',
           'Instituto Colombiano de Bienestar Familiar':'ICBF','Ministerio de Justicia':'MJD','Consejo Superior de la Judicatura':'JUD',
           'Dirección Nacional Ejecutiva de Administración Judicial':'JUD','Jurisdicción Especial para la Paz':'JEP',
           'Superintendencia de Industria':'SIC','Superintendencia Financiera':'SFC','Superintendencia de Servicios Públicos':'SSP',
           'Superintendencia Nacional de Salud':'SNS','Dirección General de la Policía Nacional':'POL'}
    url = socrata_url('kqut-4h4r')
    for r in load('datosgov_mintic_entidades'):
        n = r.get('nombre_entidad') or ''
        la, lo = fnum(r.get('latitud_entidad')), fnum(r.get('longitud_entidad'))
        args = (r.get('departamento'), r.get('municipio'), r.get('divipola_municipio'), r.get('direcci_n_entidad'), la, lo, fecha, url, lic)
        fid = 'MINTIC-' + str(r.get('c_digo_entidad_sigep') or '') + '-' + norm(n)[:40].replace(' ', '_')
        src = 'datos.gov.co kqut-4h4r Directorio Georreferenciado de Entidades Públicas (MinTIC)'
        if re.match(r'Alcald[ií]a', n): wa.add(fid, src, 'ALC', 'Alcaldía', n, *args)
        elif re.match(r'Personer[ií]a', n): wpers.add(fid, src, 'PER', 'Personería', n, *args)
        else:
            for k, cod in NAC.items():
                if k.lower() in n.lower():
                    wn.add(fid, src, cod, 'Sede central / entidad (directorio MinTIC)', n, *args); break
    wa.write(); wpers.write(); wn.write()

def osm(wp):
    p = os.path.join(F, 'osm_overpass', 'colombia_police_courthouse_notary_prison.json')
    if not os.path.exists(p): print('OSM no descargado'); wp.write(); return
    els = json.load(open(p, encoding='utf-8')).get('elements', [])
    wj, wn, wi = Writer('osm_juzgados'), Writer('osm_notarias'), Writer('osm_carceles')
    lic = 'ODbL 1.0 (© colaboradores de OpenStreetMap)'
    for e in els:
        t = e.get('tags', {})
        la, lo = (e.get('lat'), e.get('lon')) if e['type'] == 'node' else ((e.get('center') or {}).get('lat'), (e.get('center') or {}).get('lon'))
        nombre = t.get('name') or t.get('official_name') or ''
        mun = t.get('addr:city') or ''
        direc = ' '.join(x for x in [t.get('addr:street'), t.get('addr:housenumber')] if x)
        fid = f"OSM-{e['type'][0]}{e['id']}"
        url = f"https://www.openstreetmap.org/{e['type']}/{e['id']}"
        fecha = (e.get('timestamp') or '')[:10] or '2026-12-12 (descarga)'
        src = 'OpenStreetMap vía Overpass API'
        if not nombre:   # sin nombre no sirve para emparejar
            continue
        if t.get('amenity') == 'police':
            tipo = 'CAI' if re.search(r'\bCAI\b', nombre, re.I) else ('Estación/Subestación de Policía' if re.search(r'estaci', nombre, re.I) else 'Policía (OSM)')
            wp.add(fid, src, 'POL', tipo, nombre, t.get('addr:state'), mun, '', direc, la, lo, fecha, url, lic)
        elif t.get('amenity') == 'courthouse':
            wj.add(fid, src, 'JUD', 'Sede judicial / palacio de justicia (OSM)', nombre, t.get('addr:state'), mun, '', direc, la, lo, fecha, url, lic)
        elif t.get('office') == 'notary':
            wn.add(fid, src, 'NOT', 'Notaría (OSM)', nombre, t.get('addr:state'), mun, '', direc, la, lo, fecha, url, lic)
        elif t.get('amenity') == 'prison':
            wi.add(fid, src, 'INPEC', 'Establecimiento de reclusión (OSM)', nombre, t.get('addr:state'), mun, '', direc, la, lo, fecha, url, lic)
    wp.write(); wj.write(); wn.write(); wi.write()

if __name__ == '__main__':
    wp = fiscalia(); inpec(); icbf(); comisarias(); unp(); mintic(); osm(wp)
    json.dump(RESUMEN, open(os.path.join(F, 'nacional_resumen.json'), 'w'), ensure_ascii=False, indent=1)
