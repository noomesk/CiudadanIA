"""Directorios OFICIALES de sedes de atención al público (reto MinJusticia "¿A qué puerta toco?").

Descarga y normaliza: Procuraduría (PRO), Unidad para las Víctimas (UV), Defensoría (DEF), ICBF,
Colpensiones (COLP) y Ministerio del Trabajo (MT). Revisa también MinJusticia (casas de justicia) y
datos.gov.co (centros de conciliación / casas de justicia) solo para comparar con lo que ya hay.

- Crudos en geo/fuentes/directorios2_crudo/ . Donde la página publica nombres o correos de
  funcionarios, se guarda un extracto SIN datos de personas (no el HTML completo).
- Salida: geo/fuentes/dir_<entidad>.csv con las columnas del brief.
- Solo fuentes públicas sin login. Coordenadas solo si la fuente oficial las trae.

Ejecutar:  python3 -I directorios2_descargar.py            (descarga + normaliza)
           python3 -I directorios2_descargar.py --local    (solo normaliza con los crudos ya guardados)
"""
import csv, datetime, email.utils, html, json, math, os, re, sys, unicodedata, urllib.request

GEO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = os.path.join(GEO, 'fuentes')
CR = os.path.join(F, 'directorios2_crudo')
UA = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'}
HOY = datetime.date.today().isoformat()
LIC = 'Información pública (Ley 1712 de 2014)'
COLS = ['fuente_id', 'fuente', 'codigo_entidad', 'tipo', 'nombre', 'departamento', 'municipio', 'codigo_dane',
        'direccion', 'telefono', 'horario', 'lat', 'lon', 'precision', 'fecha_dato', 'url_fuente', 'licencia', 'notas']
LOCAL = '--local' in sys.argv
MANIF = {}

URL = {
    'pro_pagina': 'https://apps.procuraduria.gov.co/portal/sedes.page',
    'pro_prov': 'https://docs.google.com/spreadsheets/d/e/2PACX-1vQsKL-Rcv6p79tuN-JrjXCuws89lAylITAbgYaQkTmvWNFyNzSlwqN6GowrJHqHbsBia2PjeD98t01z/pub?gid=798715752&single=true&output=csv',
    'pro_reg': 'https://docs.google.com/spreadsheets/d/e/2PACX-1vQsKL-Rcv6p79tuN-JrjXCuws89lAylITAbgYaQkTmvWNFyNzSlwqN6GowrJHqHbsBia2PjeD98t01z/pub?gid=1160064317&single=true&output=csv',
    'uv_puntos': 'https://www.unidadvictimas.gov.co/atencion-y-servicios-a-la-ciudadania/',
    'uv_dt': 'https://www.unidadvictimas.gov.co/direcciones-territoriales/',
    'def': 'https://www.defensoria.gov.co/directorio-de-dependencias',
    'colp_pagina': 'https://www.colpensiones.gov.co/publicaciones/763/puntos-de-atencion-colpensiones/',
    'colp_json': 'https://www.colpensiones.gov.co/PubEspeciales2/rpm_mapa/rpm.json',
    'colp_pdf': 'https://www.colpensiones.gov.co/PubEspeciales2/rpm_mapa/descargar.php',
    'mt': 'https://www.mintrabajo.gov.co/web/guest/el-ministerio/directorio/direcciones-territoriales',
    'icbf': 'https://www.icbf.gov.co/puntos-de-atencion-icbf-1',
    'icbf_cz_datosgov': 'https://www.datos.gov.co/resource/tkbc-zme7.json',
    'cj_minjusticia': 'https://www.minjusticia.gov.co/programas-co/casas-de-justicia/Documents/Directorios/DIRECTORIO-PNCJCC-DATOS-PUBLICOS-DICIEMBRE-2025.xlsx',
}


# ----------------------------------------------------------------------------- utilidades
def get(url, timeout=90):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        lm = r.headers.get('Last-Modified')
        return r.read(), lm


def fecha_lm(lm):
    try:
        return email.utils.parsedate_to_datetime(lm).date().isoformat()
    except Exception:
        return ''


def guardar(nombre, data, modo='wb'):
    p = os.path.join(CR, nombre)
    with open(p, modo, **({} if 'b' in modo else {'encoding': 'utf-8'})) as fh:
        fh.write(data)
    return p


def leer(nombre, binario=False):
    p = os.path.join(CR, nombre)
    if binario:
        return open(p, 'rb').read()
    return open(p, encoding='utf-8').read()


def descargar(clave, nombre):
    """Descarga URL[clave] a crudo/nombre (salvo --local). Devuelve fecha Last-Modified o ''."""
    if LOCAL and os.path.exists(os.path.join(CR, nombre)):
        return MANIF.get(nombre, {}).get('last_modified', '')
    data, lm = get(URL[clave])
    guardar(nombre, data)
    MANIF[nombre] = {'url': URL[clave], 'descargado': HOY, 'last_modified': fecha_lm(lm), 'bytes': len(data)}
    return fecha_lm(lm)


def txt(s):
    s = re.sub(r'<br\s*/?>', ' ', s or '')
    s = html.unescape(re.sub(r'<[^>]+>', ' ', s))
    return re.sub(r'\s+', ' ', s).strip()


def norm(s):
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().upper()
    s = re.sub(r'[^A-Z0-9 ]', ' ', s)
    s = re.sub(r'\b(D C|DC|DE|DEL|LA|EL|LOS|LAS|Y)\b', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def hav(a, b, c, d):
    r = math.radians
    x = math.sin(r(c - a) / 2) ** 2 + math.cos(r(a)) * math.cos(r(c)) * math.sin(r(d - b) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(x))


# ----------------------------------------------------------------------------- DIVIPOLA
MUN = {}                     # dane -> dict
for r in csv.DictReader(open(os.path.join(F, 'divipola_centroides.csv'), encoding='utf-8')):
    MUN[r['codigo_dane']] = r
BYDEP = {}                   # cod_dep -> {nombre_norm: dane}
for d, r in MUN.items():
    BYDEP.setdefault(d[:2], {})[norm(r['municipio'])] = d
# alias revisados a mano (nombre corriente -> código DANE)
ALIAS = {'BOGOTA': '11001', 'BOGOTA D C': '11001', 'CARTAGENA': '13001', 'CARTAGENA INDIAS': '13001',
         'CUCUTA': '54001', 'SAN JOSE CUCUTA': '54001', 'BUGA': '76111', 'GUADALAJARA BUGA': '76111',
         'MARIQUITA': '73443', 'SAN SEBASTIAN MARIQUITA': '73443', 'UBATE': '25843', 'TUMACO': '52835',
         'SAN ANDRES TUMACO': '52835', 'MOMPOX': '13468', 'MOMPOS': '13468', 'SAN ANDRES ISLAS': '88001',
         'CARMEN BOLIVAR': '13244', 'PASTO': '52001', 'SAN JUAN PASTO': '52001', 'TOLU': '70820',
         'PUERTO INIRIDA': '94001', 'INIRIDA': '94001', 'PIVIJAI': '47551', 'TIERRA ALTA': '23807',
         'VILLA SAN DIEGO UBATE': '25843', 'LOPEZ MICAY': '19418', 'PUENTE INTERNACIONAL SIMON BOLIVAR': '54874',
         'EL LITORAL SAN JUAN': '27250', 'LITORAL SAN JUAN': '27250', 'MEDIO BAUDO': '27430',
         'NUEVO BELEN BAJIRA': '27493', 'BELEN BAJIRA': '27493', 'TAMINANGO': '52786', 'TAMINAGO': '52786',
         'PURIFICACION': '73585', 'SANTAFE ANTIOQUIA': '05042', 'SANTA FE ANTIOQUIA': '05042',
         'CARMEN VIBORAL': '05148', 'VIGIA FUERTE': '05873', 'PUERTO SANTANDER': '54553',
         'SAN VICENTE CAGUAN': '18753', 'SAN JOSE FRAGUA': '18610', 'CARTAGENA CHAIRA': '18150',
         'PAZ ARIPORO': '85250', 'SAN JOSE GUAVIARE': '95001', 'CHIQUINQUIRA': '15176',
         'LA GABARRA': '54810', 'GABARRA': '54810', 'GRANIZAL': '05088', 'ITAGUI': '05360',
         'VALLE GUAMUEZ': '86865', 'SANTA ROSA CABAL': '66682', 'RIO VIEJO': '13600', 'RIOVIEJO': '13600',
         'MAGANGUE': '13430', 'SANTA CECILIA': '66572', 'RIO VERDE GENOVA': '63302',
         'JUAN JOSE': '23580', 'TIERRADENTRO': '23466', 'CALI': '76001', 'SANTIAGO CALI': '76001',
         'SANTA FE': '05042', 'SAN JUAN RIO SECO': '25662', 'EL BORDO': '19532', 'BORDO': '19532',
         'TABLON COMEZ': '52258', 'TABLON GOMEZ': '52258', 'LLORENTE': '52835'}
# El Bordo es la cabecera de Patía; Llorente es corregimiento de Tumaco; 'Tablón de Cómez' es errata de El Tablón de Gómez.
# Granizal (vereda de Bello), La Gabarra (corregimiento de Tibú), Juan José (corregimiento de Puerto
# Libertador), Tierradentro (corregimiento de Montelíbano), Santa Cecilia (corregimiento de Pueblo Rico),
# Río Verde-Génova (Génova): la propia fuente los nombra así; se asignan al municipio que los contiene
# solo cuando la dirección o la ficha lo indica (ver notas de cada fila).
CORREG = {'GRANIZAL': 'vereda de Bello', 'GABARRA': 'corregimiento de Tibú', 'JUAN JOSE': 'corregimiento de Puerto Libertador',
          'TIERRADENTRO': 'corregimiento de Montelíbano', 'SANTA CECILIA': 'corregimiento de Pueblo Rico',
          'LLORENTE': 'corregimiento de Tumaco', 'BORDO': 'la cabecera de Patía', 'DIVISO': 'sector de Barbacoas (según la dirección)',
          'PUENTE INTERNACIONAL SIMON BOLIVAR': 'paso fronterizo en Villa del Rosario'}
CAPITAL = {d[:2]: d for d in MUN if d.endswith('001')}
CAPITAL['25'] = '11001'      # la sede departamental de Cundinamarca está en Bogotá


def dep_nombre(dane):
    return MUN[dane]['departamento'] if dane in MUN else ''


def mun_nombre(dane):
    return MUN[dane]['municipio'] if dane in MUN else ''


def buscar(texto, deps, exacto=False):
    """Código DANE de un municipio mencionado en `texto`, limitado a los departamentos `deps`."""
    n = norm(texto)
    if not n:
        return ''
    if n in ALIAS and (not deps or ALIAS[n][:2] in deps):
        return ALIAS[n]
    for dp in deps:
        if n in BYDEP.get(dp, {}):
            return BYDEP[dp][n]
    if exacto:
        return ''
    # nombre de municipio contenido en el texto (el más largo gana)
    cands = []
    for dp in deps:
        for m, d in BYDEP.get(dp, {}).items():
            if len(m) >= 4 and re.search(r'\b' + re.escape(m) + r'\b', n):
                cands.append((len(m), d))
    for a, d in ALIAS.items():
        if (not deps or d[:2] in deps) and len(a) >= 4 and re.search(r'\b' + re.escape(a) + r'\b', n):
            cands.append((len(a), d))
    if cands:
        cands.sort(reverse=True)
        return cands[0][1]
    return ''


DEPTO = {norm(r['departamento']): d[:2] for d, r in MUN.items()}
DEPTO.update({'BOGOTA': '11', 'SAN ANDRES': '88', 'SAN ANDRES PROVIDENCIA': '88', 'VALLE': '76',
              'GUAJIRA': '44', 'NARINO': '52', 'ARCHIPIELAGO SAN ANDRES PROVIDENCIA SANTA CATALINA': '88'})


def cod_dep(nombre):
    n = norm(nombre)
    if n in DEPTO:
        return DEPTO[n]
    for k, v in DEPTO.items():
        if n and (n.startswith(k) or k.startswith(n)):
            return v
    return ''


def fila(**k):
    r = {c: '' for c in COLS}
    r.update({a: ('' if b is None else re.sub(r'[\s\u00a0\u200b]+', ' ', str(b)).strip()) for a, b in k.items()})
    d = r['codigo_dane']
    if d:
        r['departamento'] = r['departamento'] or dep_nombre(d)
        r['municipio'] = r['municipio'] or mun_nombre(d)
    r['licencia'] = r['licencia'] or LIC
    return r


def escribir(nombre, filas):
    p = os.path.join(F, nombre)
    with open(p, 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        w.writerows(filas)
    con_dir = sum(1 for r in filas if r['direccion'])
    con_xy = sum(1 for r in filas if r['lat'])
    muns = len({r['codigo_dane'] for r in filas if r['codigo_dane']})
    sin_dane = sum(1 for r in filas if not r['codigo_dane'])
    print(f'{nombre}: {len(filas)} filas | con dirección {con_dir} | con coordenadas {con_xy} | municipios {muns} | sin DANE {sin_dane}')
    RES[nombre] = {'filas': len(filas), 'con_direccion': con_dir, 'con_coordenadas': con_xy, 'municipios': muns, 'sin_dane': sin_dane}


RES = {}
INST = re.compile(r'^(provincial|regional|dt|oe|conciliacion|atencion|notificacion|[a-z]+\.?[a-z]*@defensoria)', re.I)


# ----------------------------------------------------------------------------- 1. Procuraduría
def procuraduria():
    filas = []
    for clave, nombre, tipo in (('pro_reg', 'procuraduria_regionales.csv', 'Procuraduría Regional'),
                                ('pro_prov', 'procuraduria_provinciales.csv', 'Procuraduría Provincial')):
        if not (LOCAL and os.path.exists(os.path.join(CR, nombre))):
            data, lm = get(URL[clave])
            rows = list(csv.reader(data.decode('utf-8').splitlines()))
            head = rows[0]
            # se quitan columnas con nombres y correos personales de funcionarios
            keep = [i for i, h in enumerate(head) if not re.search(r'PROCURADOR|SECRETARIA|^EXT$', h.strip(), re.I)]
            with open(os.path.join(CR, nombre), 'w', newline='', encoding='utf-8') as fh:
                w = csv.writer(fh)
                for r in rows:
                    w.writerow([r[i] if i < len(r) else '' for i in keep])
            MANIF[nombre] = {'url': URL[clave], 'pagina': URL['pro_pagina'], 'descargado': HOY,
                             'nota': 'Hoja de Google publicada e incrustada en la página oficial de sedes; columnas de funcionarios eliminadas'}
        for r in csv.DictReader(open(os.path.join(CR, nombre), encoding='utf-8')):
            lugar = (r.get('LUGAR') or '').strip()
            if not lugar or not (r.get('ID') or '').strip().isdigit():
                continue
            notas = []
            if tipo.endswith('Regional'):
                dp = cod_dep(lugar)
                dane = CAPITAL.get(dp, '')
                notas.append('municipio = capital del departamento (la fuente solo indica el departamento)')
                nom = f'Procuraduría Regional de {lugar.title()}'
            else:
                dane = buscar(lugar, list(BYDEP), exacto=True) or buscar(lugar, list(BYDEP))
                if norm(lugar) == 'VALLE ABURRA':
                    dane = '05001'
                    notas.append('sede en Medellín: misma dirección que la Procuraduría Regional de Antioquia')
                nom = f'Procuraduría Provincial de {lugar.title()}'
            correo = (r.get('CORREO DEPENDENCIA') or '').strip()
            if '@procuraduria.gov.co' in correo and INST.match(correo):
                notas.append('correo: ' + correo)
            cr = (r.get('* CORREO PARA RECUSOS PROCESALES') or '').strip()
            if '@procuraduria.gov.co' in cr:
                notas.append('correo recursos: ' + cr)
            if not dane:
                notas.append('municipio sin código DANE: ' + lugar)
            hor = (r.get('HORARIO') or '').strip()
            filas.append(fila(fuente_id=f"PRO-{'REG' if 'Regional' in tipo else 'PROV'}-{int(r['ID']):03d}",
                              fuente='Procuraduría General de la Nación - Sedes (Procuradurías Regionales y Provinciales)',
                              codigo_entidad='PRO', tipo=tipo, nombre=nom, codigo_dane=dane,
                              direccion=r.get('DIRECCION', ''), telefono=r.get('TELEFONO', ''),
                              horario=('Lunes a viernes ' + hor) if hor else '',
                              fecha_dato=HOY, url_fuente=URL['pro_pagina'],
                              notas='; '.join(notas + ['fecha_dato = fecha de consulta (la hoja no trae fecha)'])))
    escribir('dir_procuraduria.csv', filas)


# ----------------------------------------------------------------------------- 2. Unidad para las Víctimas
TERR_DEPS = {'ANTIOQUIA': ['05'], 'NARINO': ['52'], 'CAUCA': ['19'], 'CENTRAL': ['11', '25', '73', '15'],
             'MAGDALENA': ['47'], 'EJE CAFETERO': ['17', '63', '66'], 'NORTE SANTANDER ARAUCA': ['54', '81'],
             'VALLE CAUCA': ['76'], 'META LLANOS ORIENTALES': ['50', '95', '94', '97', '99', '91', '85'],
             'PUTUMAYO': ['86'], 'CORDOBA': ['23'], 'SUCRE': ['70'], 'CESAR GUAJIRA': ['20', '44'],
             'CAQUETA HUILA': ['18', '41'], 'BOLIVAR SAN ANDRES': ['13', '88'], 'ATLANTICO': ['08'],
             'URABA DARIEN': ['05', '27', '23'], 'CHOCO': ['27'], 'SANTANDER': ['68'],
             'MAGDALENA MEDIO': ['68', '13', '05', '15', '20']}
PREF = re.compile(r'^(PAV|CRAV|PA|CR|PUNTO DE ATENCI[ÓO]N( DE)?|CENTRO REGIONAL( DE)?|CASA DE (LA )?JUSTICIA|'
                  r'MUNICIPIO DE|MUNICIPO DE|CORREGIMIENTO|DIRECCI[ÓO]N TERRITORIAL)\b\s*', re.I)


def uv_extraer(t):
    j = t.find('id="puntosatencion"')
    s = t[j:]
    ms = list(re.finditer(r'<a class="elementor-toggle-title"[^>]*>(.*?)</a>', s))
    LAB = re.compile(r'^(DIRECCI[ÓO]N|HORARIO|MODALIDAD DE ATENCI[ÓO]N|MODALIDAD|TEL[ÉE]FONO|CORREO)\s*:?\s*(.*)$', re.I)
    DAYS = re.compile(r'\b(lunes|martes|mi[ée]rcoles|jueves|viernes|s[áa]bado|domingo)\b', re.I)
    res = []
    for a, b in zip(ms, ms[1:]):
        terr = html.unescape(a.group(1)).strip()
        if terr.startswith('¿'):
            break
        c = s[a.end():b.start()]
        c = re.sub(r'<svg.*?</svg>', '', c, flags=re.S)
        c = re.sub(r'<img[^>]*alt="([^"]*)"[^>]*>', r'\1', c)
        c = re.sub(r'<br\s*/?>', '\n', c)
        c = re.sub(r'</?(p|h\d|div|li|ul|tr|td)[^>]*>', '\n', c)
        c = html.unescape(re.sub(r'<[^>]+>', '', c))
        L = [re.sub(r'\s+', ' ', l).strip() for l in c.split('\n')]
        L = [l for l in L if l and l != '/']
        hint, cur, state = '', None, ''
        for l in L:
            if '📌' in l:
                hint = l.replace('📌', '').strip(' :')
                continue
            if '📍' in l:
                cur = {'territorial': terr, 'subtitulo': hint, 'nombre': l.replace('📍', '').strip(' :'),
                       'direccion': '', 'horario': [], 'modalidad': []}
                res.append(cur)
                state = 'dir0'
                continue
            if cur is None:
                continue
            m = LAB.match(l)
            if m:
                k, v = m.group(1).upper(), m.group(2).strip()
                state = {'D': 'dir', 'H': 'hor', 'M': 'mod', 'T': 'tel', 'C': 'cor'}[k[0]]
                if v:
                    if state == 'dir' and not cur['direccion']:
                        cur['direccion'] = v
                    elif state == 'hor':
                        cur['horario'].append(v)
                    elif state == 'mod':
                        cur['modalidad'].append(v)
                continue
            if state in ('dir', 'dir0') and not cur['direccion']:
                if state == 'dir0' and DAYS.search(l):
                    cur['horario'].append(l)
                    state = 'hor'
                    continue
                cur['direccion'] = l
                state = 'hor0' if state == 'dir0' else 'dir'
                continue
            if state == 'hor' or (state in ('hor0', 'dir') and DAYS.search(l)):
                cur['horario'].append(l)
                continue
            if state == 'mod' and len(cur['modalidad']) < 2:
                cur['modalidad'].append(l)
    return res


UV_DT = [  # (nombre en la fuente, sede, municipio DANE). El municipio sale de la dirección o del nombre de la sede.
    ('Dirección Territorial Antioquia', '', '05001'), ('Dirección Territorial Atlántico', '', '08001'),
    ('Dirección Territorial Bolívar', '', '13001'), ('Dirección Territorial Caquetá – Huila', 'Sede Neiva', '41001'),
    ('Dirección Territorial Caquetá – Huila', 'Sede Florencia', '18001'), ('Dirección Territorial Cauca', '', '19001'),
    ('Dirección Territorial Central', '', '11001'), ('Dirección Territorial Cesar – La Guajira', '', '20001'),
    ('Dirección Territorial Chocó', '', '27001'), ('Dirección Territorial Córdoba', '', '23001'),
    ('Dirección Territorial Eje Cafetero', '', '66001'), ('Dirección Territorial Eje Cafetero', 'Manizales', '17001'),
    ('Dirección Territorial Eje Cafetero', 'Armenia', '63001'), ('Dirección Territorial Magdalena Medio', '', '68081'),
    ('Dirección Territorial Magdalena', '', '47001'), ('Dirección Territorial Meta – Llanos Orientales', 'Villavicencio-sede administrativa', '50001'),
    ('Dirección Territorial Nariño', '', '52001'), ('Dirección Territorial Norte de Santander', '', '54001'),
    ('Dirección Territorial Putumayo', '', '86001'), ('Dirección Territorial Santander', '', '68001'),
    ('Dirección Territorial Sucre', '', '70001'), ('Dirección Territorial Urabá', '', '05045'),
    ('Dirección Territorial Valle', '', '76001')]


def uv_dt_extraer(t):
    t = re.sub(r'<script.*?</script>|<style.*?</style>|<svg.*?</svg>', '', t, flags=re.S)
    x = html.unescape(re.sub(r'<[^>]+>', '\n', t))
    L = [re.sub(r'\s+', ' ', l).strip() for l in x.split('\n') if l.strip()]
    i = L.index('Dirección Territorial Antioquia')
    j = [k for k in range(i + 1, len(L)) if L[k] == 'Dirección Territorial Antioquia']
    L = L[i:j[0] if j else len(L)]
    out, cur, sede = [], None, None
    for k, l in enumerate(L):
        if l.startswith('Dirección Territorial '):
            cur = {'nombre': l, 'sedes': [], 'telefono': ''}
            out.append(cur)
            sede = None
            continue
        if cur is None or '@' in l or l in ('📞', '📧', '📱', '🏛️', 'Correo:', 'Celular:') or l.startswith('Sedes '):
            continue
        if l == 'Teléfono fijo:':
            cur['telefono'] = L[k + 1] if k + 1 < len(L) else ''
            continue
        if cur['telefono'] == l or re.fullmatch(r'[\d ]{7,}', l):
            continue
        if re.match(r'^(Sede |Manizales:|Armenia:|Villavicencio|Centro Regional|Meta – Llanos)', l):
            if l.startswith('Meta – Llanos'):
                continue
            sede = {'sede': l.rstrip('.: '), 'direccion': ''}
            cur['sedes'].append(sede)
            continue
        if sede is None:
            sede = {'sede': '', 'direccion': ''}
            cur['sedes'].append(sede)
        sede['direccion'] = (sede['direccion'] + ' ' + l).strip()
    return out


def victimas():
    descargar('uv_puntos', '_tmp_uv.html') if not LOCAL else None
    if not LOCAL:
        t = leer('_tmp_uv.html')
        guardar('unidadvictimas_puntos_atencion.json', json.dumps(uv_extraer(t), ensure_ascii=False, indent=1), 'w')
        MANIF['unidadvictimas_puntos_atencion.json'] = dict(MANIF.pop('_tmp_uv.html'), nota='extracto de la sección #puntosatencion')
        os.remove(os.path.join(CR, '_tmp_uv.html'))
        data, lm = get(URL['uv_dt'])
        guardar('unidadvictimas_direcciones_territoriales.json',
                json.dumps(uv_dt_extraer(data.decode('utf-8', 'replace')), ensure_ascii=False, indent=1), 'w')
        MANIF['unidadvictimas_direcciones_territoriales.json'] = {'url': URL['uv_dt'], 'descargado': HOY,
                                                                   'nota': 'extracto sin correos ni celulares personales'}
    pts = json.loads(leer('unidadvictimas_puntos_atencion.json'))
    filas, n = [], 0
    for p in pts:
        deps = TERR_DEPS.get(norm(p['territorial']), [])
        base = PREF.sub('', PREF.sub('', p['nombre'])).strip(' .-')
        base = re.sub(r'\(.*?\)', '', base).strip()
        notas = []
        dane = buscar(base, deps, exacto=True)
        if not dane:
            first = re.split(r'[/–-]', base)[0].strip()
            dane = buscar(first, deps, exacto=True)
        if not dane:
            dane = buscar(p['nombre'], deps) or buscar(p['direccion'], deps)
            if dane:
                notas.append('municipio tomado del nombre o la dirección del punto')
        if not dane and norm(p['subtitulo']) == 'BOGOTA':
            dane = '11001'
            notas.append("municipio según el subtítulo 'Bogotá' de la fuente")
        if not dane:
            notas.append('la fuente no indica el municipio de este punto')
        for k_, v_ in CORREG.items():
            if dane and re.search(r'\b' + k_ + r'\b', norm(p['nombre'])):
                notas.append(f'{k_.title()} es {v_}; se asigna a ese municipio')
                break
        if re.search(r'cerrad', p['nombre'] + ' ' + p['direccion'], re.I):
            notas.append('la fuente lo marca como cerrado: ' + p['direccion'][:120] if 'errad' in p['direccion'] else 'la fuente lo marca como cerrado temporalmente')
        nm = p['nombre']
        tipo = ('Centro Regional de Atención a Víctimas' if re.match(r'^(CRAV|CENTRO REGIONAL)', nm, re.I)
                else 'Punto de Atención a Víctimas')
        if p['modalidad']:
            notas.append('modalidad: ' + ' '.join(p['modalidad'])[:160])
        n += 1
        filas.append(fila(fuente_id=f'UV-PA-{n:03d}', fuente='Unidad para las Víctimas - Puntos de atención y centros regionales',
                          codigo_entidad='UV', tipo=tipo, nombre=nm, codigo_dane=dane,
                          departamento='' if dane else '', direccion=p['direccion'],
                          telefono='', horario=' '.join(p['horario'])[:300], fecha_dato=HOY,
                          url_fuente=URL['uv_puntos'] + '#puntosatencion',
                          notas='; '.join(notas + [f"dirección territorial: {p['territorial'].title()}",
                                                   'fecha_dato = fecha de consulta'])))
    dts = json.loads(leer('unidadvictimas_direcciones_territoriales.json'))
    k = 0
    for dt in dts:
        for s in dt['sedes'] or [{'sede': '', 'direccion': ''}]:
            dane = ''
            for nom, sede, d in UV_DT:
                if nom == dt['nombre'] and (sede == s['sede'] or (sede == '' and s['sede'] == '')):
                    dane = d
            if not dane and s['sede'] == '':
                continue
            if not dane:
                continue   # sedes sin municipio explícito (p. ej. "Centro Regional" ya listado como CRAV)
            k += 1
            nombre = dt['nombre'] + (f" - {s['sede']}" if s['sede'] else '')
            tel = dt['telefono']
            filas.append(fila(fuente_id=f'UV-DT-{k:02d}', fuente='Unidad para las Víctimas - Direcciones territoriales',
                              codigo_entidad='UV', tipo='Dirección Territorial', nombre=nombre, codigo_dane=dane,
                              direccion=s['direccion'], telefono=tel,
                              fecha_dato=HOY, url_fuente=URL['uv_dt'],
                              notas='municipio según la dirección o el nombre de la sede; fecha_dato = fecha de consulta'))
    escribir('dir_victimas.csv', filas)


# ----------------------------------------------------------------------------- 3. Defensoría
DEF_DEPS = {'BAJO CAUCA ANTIOQUENO': ['05'], 'MAGDALENA MEDIO': ['68'], 'PACIFICO': ['76'], 'SOACHA': ['25'],
            'SUR BOLIVAR': ['13'], 'SUR CORDOBA': ['23'], 'TUMACO': ['52'], 'URABA DARIEN': ['05'],
            'OCANA': ['54'], 'BOGOTA CUNDINAMARCA': ['11'], 'BOGOTA': ['11'], 'CUNDINAMARCA': ['11', '25'],
            'SAN ANDRES PROVIDENCIA SANTA CATALINA': ['88'], 'VAUPES': ['97']}
DEF_TIPO = {'regionales': 'Defensoría Regional', 'casas': 'Casa de los Derechos', 'centros': 'Centro de atención Defensoría'}


def defensoria_extraer(t):
    out = []
    for a in re.findall(r'<article class="dd26-card"(.*?)</article>', t, flags=re.S):
        tipo = re.search(r'data-tipo="([^"]*)"', a).group(1)
        if tipo == 'dependencias':
            continue
        h2 = txt(re.search(r'<h2[^>]*>(.*?)</h2>', a, flags=re.S).group(1))
        def dato(c):
            m = re.search(r'dd26-dato--' + c + r'">.*?<span>(.*?)</span>\s*</li>', a, flags=re.S)
            return m.group(1) if m else ''
        tel = dato('tel')
        tel = re.split(r'<strong>\s*Celular', tel)[0]           # se omiten celulares
        correo = re.findall(r'mailto:([^"]+)"', a)
        out.append({'tipo': tipo, 'region': h2, 'direccion': txt(dato('dir')), 'telefono': txt(tel).replace('Teléfonos:', '').strip(),
                    'horario': txt(dato('horario')), 'correo': [c for c in correo if c.endswith('@defensoria.gov.co')]})
    return out


def defensoria():
    if not LOCAL:
        data, lm = get(URL['def'])
        guardar('defensoria_sedes.json', json.dumps(defensoria_extraer(data.decode('utf-8', 'replace')), ensure_ascii=False, indent=1), 'w')
        MANIF['defensoria_sedes.json'] = {'url': URL['def'], 'descargado': HOY,
                                          'nota': 'extracto de las tarjetas regionales/casas/centros; sin nombres de defensores ni celulares; se omiten las 59 dependencias del nivel central'}
    filas, cnt = [], {}
    for s in json.loads(leer('defensoria_sedes.json')):
        r = norm(s['region'])
        deps = DEF_DEPS.get(r) or ([cod_dep(s['region'])] if cod_dep(s['region']) else list(BYDEP))
        dir_ = re.sub(r'\s+', ' ', s['direccion'])
        notas = []
        dane = buscar(dir_, deps)
        if not dane and s['tipo'] == 'regionales':
            dane = CAPITAL.get(deps[0], '')
            notas.append('municipio = capital del departamento (la dirección no lo nombra)')
        if not dane:
            notas.append('la fuente no indica el municipio')
        if s['correo']:
            notas.append('correo: ' + ', '.join(sorted(set(s['correo']))))
        cnt[s['tipo']] = cnt.get(s['tipo'], 0) + 1
        tipo = DEF_TIPO[s['tipo']]
        filas.append(fila(fuente_id=f"DEF-{s['tipo'][:3].upper()}-{cnt[s['tipo']]:02d}", fuente='Defensoría del Pueblo - Directorio de dependencias y regionales',
                          codigo_entidad='DEF', tipo=tipo, nombre=f"{tipo} {s['region']}", codigo_dane=dane,
                          direccion=dir_, telefono=s['telefono'], horario=('Lunes a viernes ' + s['horario']) if s['horario'] else '',
                          fecha_dato=HOY, url_fuente=URL['def'], notas='; '.join(notas + ['fecha_dato = fecha de consulta'])))
    escribir('dir_defensoria.csv', filas)


# ----------------------------------------------------------------------------- 4. ICBF
ICBF_DEPS = {}


def icbf_regionales(md):
    out = []
    for blk in re.split(r'\n(?=\[Dirección Regional )', md):
        m = re.match(r'\[(Dirección Regional [^\]]+)\]\(([^)]+)\)', blk)
        if not m:
            continue
        g = lambda k: (re.search(k + r':\s*\n\s*\n(.*?)\n\s*\n', blk, flags=re.S) or [None, ''])[1]
        out.append({'nombre': m.group(1).strip(), 'url': m.group(2), 'horario': g('Horario de Atención').strip(),
                    'direccion': g('Dirección').replace('📍', '').strip(), 'telefono': g('Teléfonos').strip(),
                    'centros_listados': re.findall(r'^- \[([^\]]+)\]', blk, flags=re.M)})
    return out


def icbf():
    fuente_web = 'icbf_puntos_atencion_firecrawl.json'
    if not LOCAL:
        try:   # el portal del ICBF rechaza conexiones desde varios clientes; si responde, se guarda directo
            data, lm = get(URL['icbf'], timeout=40)
            guardar('icbf_puntos_atencion.html', data)
            MANIF['icbf_puntos_atencion.html'] = {'url': URL['icbf'], 'descargado': HOY}
        except Exception as e:
            MANIF['icbf_puntos_atencion.html'] = {'url': URL['icbf'], 'error': str(e)[:200],
                                                  'nota': 'sin respuesta directa; se usa la copia leída con Firecrawl (mismo URL público) guardada en ' + fuente_web}
    md = json.loads(leer(fuente_web))['markdown']
    MANIF[fuente_web] = {'url': URL['icbf'], 'descargado': HOY, 'nota': 'página pública leída con Firecrawl (el portal no responde a conexiones directas desde este equipo)'}
    regs = icbf_regionales(md)
    guardar('icbf_direcciones_regionales.json', json.dumps(regs, ensure_ascii=False, indent=1), 'w')
    filas = []
    for i, r in enumerate(regs, 1):
        dir_ = r['direccion']
        reg = norm(r['nombre'].replace('Dirección Regional', ''))
        dp = cod_dep(reg)
        dane = buscar(re.split(r'📩', dir_)[0], [dp] if dp else list(BYDEP)) or (CAPITAL.get(dp, '') if dp else '')
        if 'Bogotá' in dir_:
            dane = '11001'
        filas.append(fila(fuente_id=f'ICBF-REG-{i:02d}', fuente='ICBF - Puntos de atención (direcciones regionales)',
                          codigo_entidad='ICBF', tipo='Dirección Regional ICBF', nombre=r['nombre'], codigo_dane=dane,
                          direccion=re.split(r'📩', dir_)[0].strip(), telefono=r['telefono'], horario=r['horario'],
                          fecha_dato=HOY, url_fuente=r['url'],
                          notas='fecha_dato = fecha de consulta' + ('; ' + dir_.split('📩')[1].strip() if '📩' in dir_ else '')))
    # Centros zonales: datos.gov.co tkbc-zme7 (misma fuente que fuentes/datosgov_icbf_cz, verificada vigente)
    cz_path = os.path.join(F, 'datosgov_icbf_cz', 'datos.json')
    meta = json.load(open(os.path.join(F, 'datosgov_icbf_cz', 'metadata.json'), encoding='utf-8'))
    fecha_cz = datetime.datetime.utcfromtimestamp(meta.get('rowsUpdatedAt', 0)).date().isoformat()
    lic = (meta.get('license') or {}).get('name') or LIC
    if not LOCAL:
        try:
            data, lm = get(URL['icbf_cz_datosgov'] + '?$select=count(*)')
            MANIF['datosgov_tkbc-zme7_conteo'] = {'url': URL['icbf_cz_datosgov'], 'consultado': HOY, 'respuesta': data.decode()[:80],
                                                  'nota': 'se reutiliza fuentes/datosgov_icbf_cz/datos.json (mismo número de filas y fecha)'}
        except Exception:
            pass
    for r in json.load(open(cz_path, encoding='utf-8')):
        dp = cod_dep(r.get('departamento'))
        dane = buscar(r.get('municipio'), [dp] if dp else list(BYDEP), exacto=True) or buscar(r.get('municipio'), [dp] if dp else list(BYDEP))
        notas = [f"regional {r.get('regional', '').strip()}"]
        lat = lon = ''
        try:
            la, lo = float(str(r.get('latitud_gd')).replace(',', '.')), float(str(r.get('longitud_gd')).replace(',', '.'))
            if abs(la) > abs(lo) and -82 < la < -66:   # la fuente trae latitud_gd/longitud_gd invertidas
                la, lo = lo, la
                notas.append('lat/lon invertidas en la fuente (latitud_gd <-> longitud_gd), corregidas')
            if dane and dane in MUN:
                dist = hav(la, lo, float(MUN[dane]['lat']), float(MUN[dane]['lon']))
                if dist > 15:
                    notas.append(f'coordenada oficial descartada: a {dist:.0f} km del centro de su municipio')
                else:
                    lat, lon = f'{la:.6f}', f'{lo:.6f}'
            elif -5 < la < 14 and -82 < lo < -66:
                notas.append('coordenada oficial sin verificar contra municipio (sin código DANE)')
        except Exception:
            pass
        if not dane:
            notas.append('municipio sin código DANE: ' + str(r.get('municipio')))
        filas.append(fila(fuente_id=f"ICBF-CZ-{str(r.get('no', '')).strip()}", fuente='datos.gov.co tkbc-zme7 Georreferenciación de Centros Zonales ICBF',
                          codigo_entidad='ICBF', tipo='Centro Zonal ICBF', nombre=(r.get('nombre_centro_zonal') or '').strip(),
                          codigo_dane=dane, direccion=(r.get('direccion') or '').strip(), telefono=(r.get('telefono') or '').strip(),
                          horario=(r.get('horario') or '').strip(), lat=lat, lon=lon, precision='sede_oficial' if lat else '',
                          fecha_dato=fecha_cz, url_fuente=URL['icbf_cz_datosgov'], licencia=lic, notas='; '.join(notas)))
    n_web = sum(len(r['centros_listados']) for r in regs)
    RES['icbf_comparacion'] = {'datosgov_centros_zonales': sum(1 for f in filas if f['tipo'] == 'Centro Zonal ICBF'),
                               'web_puntos_listados_pagina_0': n_web,
                               'nota': 'la web lista además casas de justicia, unidades locales y centros especializados sin coordenadas; cada ficha está en una página aparte'}
    escribir('dir_icbf.csv', filas)


# ----------------------------------------------------------------------------- 5. Colpensiones
def colpensiones():
    lm = descargar('colp_json', 'colpensiones_rpm.json')
    try:
        descargar('colp_pdf', 'colpensiones_puntos_atencion.pdf')
    except Exception as e:
        MANIF['colpensiones_puntos_atencion.pdf'] = {'url': URL['colp_pdf'], 'error': str(e)[:200]}
    d = json.loads(leer('colpensiones_rpm.json').lstrip(''))
    filas, n = [], 0
    for g in d['objetos']['subunits']['geometries']:
        dep = g['properties'].get('name', '')
        dp = cod_dep(dep)
        for p in g['properties'].get('pacs', []):
            n += 1
            nm = p.get('name', '').strip()
            notas = []
            deps = [dp] if dp else list(BYDEP)
            base = re.split(r'\s+-\s+', nm)[0]
            dane = '11001' if dp == '11' else (buscar(base, deps, exacto=True) or buscar(re.sub(r'\b(CENTRO|NORTE|SUR|CIS)\b', '', norm(base)), deps, exacto=True)
                                              or buscar(p.get('dir', ''), deps) or buscar(nm, deps))
            if not dane and dp:
                dane = CAPITAL.get(dp, '')
                notas.append('municipio = capital del departamento (la fuente no lo nombra)')
            if p.get('comentario'):
                notas.append(p['comentario'].strip())
            notas.append('tipo en la fuente: ' + p.get('tipo', '').strip())
            notas.append(f"regional {p.get('regional', '').strip()}")
            filas.append(fila(fuente_id=f'COLP-PAC-{n:03d}', fuente='Colpensiones - Puntos de Atención Colpensiones (mapa rpm.json)',
                              codigo_entidad='COLP', tipo='Dirección Regional Colpensiones' if nm.lower().startswith(('dirección', 'direccion')) or 'Dirección Regional' in nm else 'Punto de Atención Colpensiones',
                              nombre=f'Colpensiones {nm}', codigo_dane=dane, direccion=p.get('dir', '').replace('', '').strip(),
                              telefono=p.get('telefono', ''), horario=p.get('horario', ''),
                              fecha_dato=lm or HOY, url_fuente=URL['colp_pagina'],
                              notas='; '.join(notas + ([] if lm else ['fecha_dato = fecha de consulta']))))
    escribir('dir_colpensiones.csv', filas)


# ----------------------------------------------------------------------------- 6. MinTrabajo
MT_MUN = {'OE Barrancabermeja': '68081', 'OE Urabá Apartadó': '05045', 'OE Buenaventura': '76109',
          'Territorial Bogotá': '11001'}


def mintrabajo_extraer(t):
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', t, flags=re.S)
    x = html.unescape(re.sub(r'<[^>]+>', '\n', t))
    L = [l.strip() for l in x.split('\n') if l.strip()]
    i = L.index('Territorial Amazonas')
    L = L[i:]
    out, cur, campo = [], None, None
    for k, l in enumerate(L):
        if k + 1 < len(L) and L[k + 1].startswith('Nombre Director'):
            cur = {'nombre': l, 'direccion': '', 'horario': [], 'conmutador': '', 'extension': '', 'linea': '', 'correo': []}
            out.append(cur)
            campo = None
            continue
        if cur is None:
            continue
        if l.endswith(':'):
            campo = l[:-1]
            if campo in ('Mañana', 'Tarde'):
                cur['horario'].append(campo)
                campo = 'Horario de Atención'
            continue
        if campo == 'Nombre Director':
            continue     # no se guardan nombres de funcionarios
        if campo == 'Dirección Sede':
            cur['direccion'] = re.split(r'\s*Horario de Atenci', (cur['direccion'] + ' ' + l).strip())[0]
        elif campo == 'Horario de Atención':
            cur['horario'].append(l)
        elif campo == 'Conmutador':
            cur['conmutador'] = l
        elif campo == 'Extensión':
            cur['extension'] = l
        elif campo == 'Línea nacional gratuita':
            cur['linea'] = l
        elif campo == 'Correo Electrónico':
            if re.match(r'^(dt|oe|territorial)[a-z]*@mintrabajo\.gov\.co$', l, re.I):
                cur['correo'].append(l)
        if len(out) >= 36 and campo == 'Correo Electrónico' and '@' not in l:
            break
    return out


def mintrabajo():
    if not LOCAL:
        data, lm = get(URL['mt'])
        guardar('mintrabajo_direcciones_territoriales.json', json.dumps(mintrabajo_extraer(data.decode('utf-8', 'replace')), ensure_ascii=False, indent=1), 'w')
        MANIF['mintrabajo_direcciones_territoriales.json'] = {'url': URL['mt'], 'descargado': HOY,
                                                              'nota': 'extracto sin nombres de directores ni correos personales'}
    filas = []
    for i, r in enumerate(json.loads(leer('mintrabajo_direcciones_territoriales.json')), 1):
        nm = r['nombre']
        notas = []
        if nm in MT_MUN:
            dane = MT_MUN[nm]
            notas.append('municipio según el nombre de la oficina')
        else:
            dp = cod_dep(nm.replace('Territorial', ''))
            dane = buscar(r['direccion'], [dp]) if dp else ''
            if not dane and dp:
                dane = CAPITAL.get(dp, '')
                notas.append('municipio = capital del departamento (la dirección no lo nombra)')
        hor = ' '.join(r['horario']).replace('Mañana ', 'Mañana: ').replace(' Tarde ', ' / Tarde: ')
        tel = r['conmutador'] + (f" ext. {r['extension']}" if r['extension'] else '') + (f" / línea gratuita {r['linea']}" if r['linea'] else '')
        if r['correo']:
            notas.append('correo: ' + ', '.join(r['correo']))
        notas.append('las inspecciones de trabajo municipales no aparecen en un listado oficial público; no incluidas')
        tipo = 'Oficina Especial de Trabajo' if nm.startswith('OE ') else 'Dirección Territorial de Trabajo'
        filas.append(fila(fuente_id=f'MT-DT-{i:02d}', fuente='Ministerio del Trabajo - Directorio de direcciones territoriales',
                          codigo_entidad='MT', tipo=tipo, nombre=('Ministerio del Trabajo ' + nm.replace('OE ', 'Oficina Especial ')),
                          codigo_dane=dane, direccion=r['direccion'], telefono=tel, horario=hor, fecha_dato=HOY,
                          url_fuente=URL['mt'], notas='; '.join(notas + ['fecha_dato = fecha de consulta'])))
    escribir('dir_mintrabajo.csv', filas)


# ----------------------------------------------------------------------------- 7. Conciliación y casas de justicia (comparación)
def comparar_minjusticia():
    nota = {}
    try:
        if not LOCAL:
            descargar('cj_minjusticia', 'minjusticia_directorio_casas_justicia_dic2025.xlsx')
        import zipfile
        z = zipfile.ZipFile(os.path.join(CR, 'minjusticia_directorio_casas_justicia_dic2025.xlsx'))
        sh = z.read('xl/worksheets/sheet1.xml').decode('utf-8', 'replace')
        filas_x = len(re.findall(r'<row ', sh))
        nota['casas_justicia_minjusticia_xlsx'] = {'filas_hoja': filas_x, 'fecha_en_archivo': '02/12/2025',
                                                    'registros': '158 (116 casas + 42 centros de convivencia, según encabezado)'}
    except Exception as e:
        nota['casas_justicia_minjusticia_xlsx'] = {'error': str(e)[:200]}
    for k, ds in (('casas_justicia_datosgov', 'datosgov_casas_justicia'), ('centros_conciliacion_datosgov', 'datosgov_centros_conciliacion')):
        m = json.load(open(os.path.join(F, ds, 'metadata.json'), encoding='utf-8'))
        nota[k] = {'filas_local': len(json.load(open(os.path.join(F, ds, 'datos.json'), encoding='utf-8'))),
                   'rowsUpdatedAt': datetime.datetime.utcfromtimestamp(m.get('rowsUpdatedAt', 0)).date().isoformat()}
    nota['conclusion'] = ('Casas de justicia: el Excel de MinJusticia (dic-2025) tiene los mismos 158 modelos que datos.gov.co bmcc-69wd '
                          '(actualizado oct-2026, con horario); no es más completo ni más reciente: no se genera dir_casas_justicia.csv. '
                          'Conciliación: SICAAC (sicaac.gov.co / conciliacion.gov.co) no respondió; datos.gov.co 7p9a-zd9k ya local está vigente: '
                          'no se genera dir_conciliacion.csv.')
    RES['minjusticia'] = nota


# ----------------------------------------------------------------------------- main
if __name__ == '__main__':
    os.makedirs(CR, exist_ok=True)
    mp = os.path.join(CR, 'MANIFIESTO.json')
    if os.path.exists(mp):
        MANIF.update(json.load(open(mp, encoding='utf-8')).get('archivos', {}))
    for fn in (procuraduria, victimas, defensoria, icbf, colpensiones, mintrabajo, comparar_minjusticia):
        try:
            fn()
        except Exception as e:
            print('ERROR', fn.__name__, e)
            RES[fn.__name__ + '_error'] = str(e)[:300]
    json.dump({'generado': HOY, 'archivos': MANIF, 'resumen': RES}, open(mp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
