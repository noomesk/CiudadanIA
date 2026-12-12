"""Descarga fuentes NACIONALES con coordenadas de sedes (datos.gov.co Socrata + ArcGIS FGN + OSM Overpass).
Guarda crudos en geo/fuentes/<fuente>/ . Ejecutar con: python3 -I nacional_descargar.py
"""
import json, os, sys, time, urllib.request, urllib.parse

GEO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = os.path.join(GEO, 'fuentes')
UA = {'User-Agent': 'CiudadanIA-hackaton-govtech'}

def get(url, data=None, timeout=120):
    req = urllib.request.Request(url, data=data, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def save(folder, name, payload):
    d = os.path.join(F, folder); os.makedirs(d, exist_ok=True)
    p = os.path.join(d, name)
    with open(p, 'wb') as fh: fh.write(payload)
    return p

SOCRATA = {
    'datosgov_inpec': '24zf-4cfu',
    'datosgov_icbf_cz': 'tkbc-zme7',
    'datosgov_comisarias': '7tuu-upb2',
    'datosgov_unp': 'rjax-8qyz',
    'datosgov_mintic_entidades': 'kqut-4h4r',
    'datosgov_policia_atencion': 'wh4c-p92i',
    'datosgov_casas_justicia': 'bmcc-69wd',
    'datosgov_centros_conciliacion': '7p9a-zd9k',
    'datosgov_consultorios': '4cym-4b76',
    'datosgov_policia_cecop': 'p3qv-djzi',
    'datosgov_dane_centros_poblados': 'xaxy-8nri',
}

ARCGIS = {
    'fgn_arcgis': {
        'directorio_completo': 'https://services.arcgis.com/lq8KepGWoqMa93pJ/arcgis/rest/services/DirectorioFiscaliaCompleto/FeatureServer/0',
        'denuncia_fiscalia_policia': 'https://services.arcgis.com/lq8KepGWoqMa93pJ/arcgis/rest/services/Directorio/FeatureServer/0',
        'recepcion_denuncias_2017': 'https://services.arcgis.com/lq8KepGWoqMa93pJ/arcgis/rest/services/ServiciosFiscalia/FeatureServer/0',
        'caf': 'https://services.arcgis.com/lq8KepGWoqMa93pJ/arcgis/rest/services/CAF/FeatureServer/0',
    }
}

def socrata(folder, ident):
    meta = get(f'https://www.datos.gov.co/api/views/{ident}.json')
    save(folder, 'metadata.json', meta)
    rows = get(f'https://www.datos.gov.co/resource/{ident}.json?$limit=50000')
    p = save(folder, 'datos.json', rows)
    print(folder, len(json.loads(rows)), p)

def arcgis(folder, name, url):
    save(folder, name + '_layer.json', get(url + '?f=json'))
    feats, off = [], 0
    while True:
        q = urllib.parse.urlencode({'where': '1=1', 'outFields': '*', 'outSR': 4326, 'f': 'json',
                                    'resultOffset': off, 'resultRecordCount': 1000, 'orderByFields': 'OBJECTID'})
        d = json.loads(get(url + '/query?' + q))
        fs = d.get('features', [])
        feats += fs
        if not d.get('exceededTransferLimit') or not fs: break
        off += len(fs)
    save(folder, name + '.json', json.dumps({'source': url, 'features': feats}, ensure_ascii=False).encode())
    print(folder, name, len(feats))

OVERPASS_Q = """[out:json][timeout:300];
area["ISO3166-1"="CO"][admin_level=2]->.co;
(
  nwr["amenity"="police"](area.co);
  nwr["amenity"="courthouse"](area.co);
  nwr["office"="notary"](area.co);
  nwr["amenity"="prison"](area.co);
);
out center tags;"""

def overpass():
    data = urllib.parse.urlencode({'data': OVERPASS_Q}).encode()
    raw = get('https://overpass-api.de/api/interpreter', data=data, timeout=400)
    p = save('osm_overpass', 'colombia_police_courthouse_notary_prison.json', raw)
    print('osm', len(json.loads(raw).get('elements', [])), p)

if __name__ == '__main__':
    what = sys.argv[1:] or ['socrata', 'arcgis', 'osm']
    if 'socrata' in what:
        for k, v in SOCRATA.items():
            try: socrata(k, v)
            except Exception as e: print('ERR', k, e)
    if 'arcgis' in what:
        for folder, layers in ARCGIS.items():
            for n, u in layers.items():
                try: arcgis(folder, n, u)
                except Exception as e: print('ERR', n, e)
    if 'osm' in what:
        try: overpass()
        except Exception as e: print('ERR osm', e)
