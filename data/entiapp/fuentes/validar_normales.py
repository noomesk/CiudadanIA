import json,csv,sys,re,os
g=sys.argv[1]; CX=g.startswith('complejas'); d=os.path.dirname(os.path.abspath(__file__)); err=[]
tax=json.load(open(os.path.join(d,'../../json/taxonomia.json') if os.path.exists(os.path.join(d,'../../json/taxonomia.json')) else os.path.join(d,'../../kit/justicia/json/taxonomia.json'),encoding='utf-8'))
COD=set(tax['entidades'])|set('ADRES ARL ASE BAN CONS CPV CRI DCF EMP ENT EPS GAU GRD INPC IPS JPAZ JRT LIN MED MIN MLG ORIP PHA PNN SAL TEC UGPP'.split())
SUB={r['id_submateria']:r for r in csv.DictReader(open(os.path.join(d,'../../csv/taxonomia_submaterias.csv') if os.path.exists(os.path.join(d,'../../csv/taxonomia_submaterias.csv')) else os.path.join(d,'../../kit/justicia/taxonomia_submaterias.csv'),encoding='utf-8'))}
PROH=re.compile(r'\b(delito|ilegal|legal|estafa|culpable|culpa|grave|gravísim\w*|abuso|víctima de un delito|te deben|tienes razón|vas a ganar)\b',re.I)
RUT={'una','alternativas','secuencia','paralelo','persona','varios_temas'}; CON={'si','no','no_aplica'}
VARS={'tipico','jerga_regional','confuso_o_mal_escrito','ambiguo_necesita_pregunta','urgente','varios_temas','no_es_esta_situacion','enfoque_diferencial','municipio_sin_la_entidad','fuera_de_alcance'}
def words(s): return len(str(s).split())
def chk_txt(where,s):
    if any(c in str(s) for c in '“”«»'): err.append(f'{where}: comillas curvas')
    if PROH.search(str(s)) and 'legal' not in where: err.append(f'{where}: palabra prohibida "{PROH.search(str(s)).group(0)}"')
S=json.load(open(os.path.join(d,f'situaciones_{g}.json'),encoding='utf-8'))
ids={}
for s in S:
    i=s.get('id'); ids[i]=s
    for k in ['id','tipo','rama','nombre','frase_ciudadana','senales','no_confundir_con','urgencia','explicacion','pregunta','variantes','remitir_si','enfoques','fuentes']:
        if k not in s: err.append(f'{i}: falta {k}')
    if not CX:
        if i not in SUB: err.append(f'{i}: no es una submateria'); continue
        if s.get('rama')!=SUB[i]['id_rama']: err.append(f'{i}: rama distinta a la taxonomía')
    elif s.get('tipo')!='compleja' or s.get('submateria_actual') is None: err.append(f'{i}: compleja sin tipo o submateria_actual')
    if words(s.get('frase_ciudadana',''))>15: err.append(f'{i}: frase_ciudadana larga')
    if not 4<=len(s.get('senales',[]))<=8: err.append(f'{i}: senales debe tener 4 a 8')
    e=s.get('explicacion',{})
    t=e.get('titulo','')
    if not re.match(r'^Lo que cuentas (se relaciona con|se puede enmarcar en|corresponde a)',t): err.append(f'{i}: titulo no sigue la fórmula')
    if words(t)>16: err.append(f'{i}: titulo largo')
    if words(e.get('texto',''))>45: err.append(f'{i}: texto largo')
    if words(e.get('lo_que_puedes_solicitar',''))>16: err.append(f'{i}: lo_que_puedes_solicitar largo')
    if not isinstance(e.get('norma_verificada'),bool): err.append(f'{i}: norma_verificada no booleano')
    for k in ['titulo','texto','lo_que_puedes_solicitar']: chk_txt(f'{i}.explicacion.{k}',e.get(k,''))
    vids=[v.get('id') for v in s.get('variantes',[])]
    if not vids: err.append(f'{i}: sin variantes')
    p=s.get('pregunta')
    if p:
        vals=[o.get('valor') for o in p.get('opciones',[])]
        if 'no_se' not in vals: err.append(f'{i}: la pregunta no tiene no_se')
        for o in p.get('opciones',[]):
            if o.get('variante') not in vids: err.append(f'{i}: opción {o.get("valor")} apunta a variante inexistente')
    elif len(vids)>1: err.append(f'{i}: varias variantes sin pregunta')
    for v in s.get('variantes',[]):
        w=f'{i}.{v.get("id")}'
        if v.get('tipo_ruta') not in RUT: err.append(f'{w}: tipo_ruta')
        if v.get('conciliar') not in CON: err.append(f'{w}: conciliar')
        if not isinstance(v.get('remitir_a_persona'),bool): err.append(f'{w}: remitir_a_persona no booleano')
        if not v.get('pasos'): err.append(f'{w}: sin pasos')
        for st in v.get('pasos',[]):
            ww=f'{w}.paso{st.get("orden")}'
            if st.get('puerta') not in COD: err.append(f'{ww}: código {st.get("puerta")} no válido')
            for k,m in [('que_haces',10),('por_que_aqui',18),('para_que',15)]:
                if not st.get(k): err.append(f'{ww}: falta {k}')
                elif words(st[k])>m: err.append(f'{ww}: {k} largo')
                chk_txt(f'{ww}.{k}',st.get(k,''))
            if not st.get('norma'): err.append(f'{ww}: sin norma')
            if not isinstance(st.get('norma_verificada'),bool): err.append(f'{ww}: norma_verificada no booleano')
        c=v.get('checklist',{})
        for k in ['lleva','ten_en_cuenta','si_no_te_resuelven']:
            if k not in c: err.append(f'{w}: checklist sin {k}')
C=list(csv.DictReader(open(os.path.join(d,f'casos_{g}.csv'),encoding='utf-8')))
cols='id_caso,id_situacion,variante,relato,municipio_mencionado,senales,respuesta,id_variante,tipo_ruta,puerta_1,puertas_siguientes,conciliar,remitir_a_persona,urgencia,regla_id,por_que'.split(',')
if C and list(C[0].keys())!=cols: err.append(f'casos: columnas distintas {list(C[0].keys())}')
R=list(csv.DictReader(open(os.path.join(d,f'reglas_{g}.csv'),encoding='utf-8')))
rid={r['regla_id']:r for r in R}
from collections import Counter,defaultdict
uso=Counter(); porsit=defaultdict(list); seen=set()
for c in C:
    k=c['id_caso']
    if k in seen: err.append(f'{k}: repetido')
    seen.add(k)
    chk_txt(f'{k}.relato',c['relato'])
    if c['variante'] not in VARS: err.append(f'{k}: variante {c["variante"]}')
    if c['tipo_ruta'] not in RUT: err.append(f'{k}: tipo_ruta')
    if c['conciliar'] not in CON: err.append(f'{k}: conciliar')
    for x in [c['puerta_1']]+c['puertas_siguientes'].split():
        if x not in COD: err.append(f'{k}: código {x}')
    for r in c['regla_id'].split():
        if r not in rid: err.append(f'{k}: regla {r} no existe')
        uso[r]+=1
    sit=k.split('-')[0] if not CX else re.match(r'[A-Z]+\d+',k).group(0); porsit[sit].append(c)
    s=ids.get(c['id_situacion'])
    if s and not c['regla_id'].strip():
        v=[v for v in s['variantes'] if v['id']==c['id_variante']]
        if not v: err.append(f'{k}: id_variante {c["id_variante"]} no existe'); continue
        v=v[0]; pas=sorted(v['pasos'],key=lambda x:x['orden'])
        if c['tipo_ruta']!=v['tipo_ruta']: err.append(f'{k}: tipo_ruta distinto a su variante sin regla')
        if c['puerta_1']!=pas[0]['puerta']: err.append(f'{k}: puerta_1 distinta a su variante sin regla')
        if c['conciliar']!=v['conciliar']: err.append(f'{k}: conciliar distinto a su variante sin regla')
        if (c['remitir_a_persona']=='si')!=v['remitir_a_persona']: err.append(f'{k}: remitir distinto a su variante sin regla')
        p=s.get('pregunta')
        if p and c['respuesta']:
            o=[o for o in p['opciones'] if o['valor']==c['respuesta']]
            if not o: err.append(f'{k}: respuesta {c["respuesta"]} no es opción')
            elif o[0]['variante']!=c['id_variante']: err.append(f'{k}: respuesta lleva a otra variante')
for i in ids:
    cs=porsit.get(i,[])
    if len(cs)<(6 if CX else 8): err.append(f'{i}: solo {len(cs)} casos')
    if len({c["variante"] for c in cs})<(4 if CX else 6): err.append(f'{i}: menos de 6 variantes distintas')
for r in R:
    try: json.loads(r['condicion_json']); json.loads(r['accion_json'])
    except Exception as e: err.append(f'{r["regla_id"]}: JSON inválido {e}')
    if str(uso[r['regla_id']])!=r['n_casos']: err.append(f'{r["regla_id"]}: n_casos {r["n_casos"]} pero se usa {uso[r["regla_id"]]}')
print('\n'.join(err[:80]) if err else f'OK · {len(S)} situaciones, {sum(len(s["variantes"]) for s in S)} variantes, {len(C)} casos, {len(R)} reglas')
sys.exit(1 if err else 0)
