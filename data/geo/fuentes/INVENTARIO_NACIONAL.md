# Inventario de fuentes NACIONALES con coordenadas de sedes

Fecha de descarga: 12-dic-2026. Trabajo: agente "fuentes nacionales" (CiudadanIA, reto MinJusticia).
No incluye el trabajo territorial de Bogotá, Medellín ni Cali, ni la geocodificación de direcciones.

## Cómo se reproduce

- Descarga: `python3 -I geo/scripts/nacional_descargar.py` (crudos en `geo/fuentes/<fuente>/`, sin ejecutar nada descargado).
- Normalización: `python3 -I geo/scripts/nacional_normalizar.py` → `geo/fuentes/nacional_<entidad>.csv` + `nacional_resumen.json` (conteos y lista de puntos descartados).
- Formato: el del BRIEF_GEO (15 columnas, WGS84, 6 decimales, DANE de 5 dígitos).

## Controles de calidad aplicados a todos los archivos

1. Lat/lon dentro de Colombia (lat -4.3 a 13.5, lon -82 a -66.8). Si vienen cruzadas (pasa en ICBF, CAF), se ordenan.
2. Formatos DMS ("6°18'27.0"N 75°33'06.0"W", "-072° 58' 10,13''") se convierten a decimal.
3. Referencia municipal: centroide geométrico (MinTIC `kqut-4h4r`, `latitud_municipio`) y cabecera municipal DANE (`xaxy-8nri`, centro poblado 000).
   - A menos de 150 m del centroide o de 30 m del punto de cabecera DANE → `precision = centroide_municipio` (sospechoso de no ser la sede).
   - A más de 50 km de la cabecera **y** del centroide → se descarta (antes se intenta corregir el DANE por nombre de municipio). Los descartes quedan en `nacional_resumen.json`.
4. Sin datos personales: no se exportan correos, teléfonos ni nombres de funcionarios (la capa de la Fiscalía trae correos de fiscales: se omiten).
5. Duplicados exactos (mismo código, nombre y punto) se eliminan.

## Archivos producidos

| Archivo | Código | Filas | Con coordenada | Puntos distintos | Marcados centroide | Sin DANE |
|---|---|---|---|---|---|---|
| nacional_fiscalia.csv | FIS | 1.715 | 1.715 | 1.311 | 22 | 26 |
| nacional_policia.csv | POL | 1.921 | 1.921 | 1.916 | 9 | 1.310 (OSM) |
| nacional_comisarias.csv | COM | 1.168 | 1.168 | 1.153 | 25 | 0 |
| nacional_alcaldias.csv | ALC | 1.111 | 1.111 | 1.111 | 38 | 0 |
| nacional_personerias.csv | PER | 1.091 | 1.091 | 1.089 | 40 | 0 |
| nacional_icbf.csv | ICBF | 216 | 216 | 212 | 0 | 7 |
| nacional_inpec.csv | INPEC | 125 | 125 | 125 | 0 | 0 |
| nacional_osm_carceles.csv | INPEC | 170 | 170 | 169 | 0 | 84 |
| nacional_osm_juzgados.csv | JUD (juzgados/palacios) | 228 | 228 | 228 | 0 | 168 |
| nacional_osm_notarias.csv | NOT | 145 | 145 | 145 | 0 | 121 |
| nacional_unp.csv | UNP | 30 | 30 | 27 | 0 | 3 |
| nacional_entidades_nacionales_sede_central.csv | varios (1 por entidad) | 25 | 25 | 23 | 0 | 0 |

Nota sobre códigos: `JUD` no está en la lista del brief; agrupa sedes judiciales de OSM (sin poder separar JFA/JCM/JPE, etc.) y las sedes centrales de la Rama. `MJD` y `JEP` solo aparecen en el archivo de sedes centrales.

## Fuentes, una por una

### 1. Fiscalía General de la Nación — ArcGIS Online de la FGN (fiscaliagn.maps.arcgis.com)
Licencia: capa pública sin licencia explícita; uso informativo con atribución a la FGN.

| Capa | URL | Fecha del dato | Filas | Uso |
|---|---|---|---|---|
| DirectorioFiscaliaCompleto | https://services.arcgis.com/lq8KepGWoqMa93pJ/arcgis/rest/services/DirectorioFiscaliaCompleto/FeatureServer/0 | última edición 04-dic-2026 | 5.104 despachos | agregados en 856 sedes (punto + dirección); `tipo` lista URI, CAVIF, CAIVAS, Unidad Local/Seccional, URPA, conciliación preprocesal, etc. |
| Directorio (sitios de denuncia Fiscalía y Policía) | https://services.arcgis.com/lq8KepGWoqMa93pJ/arcgis/rest/services/Directorio/FeatureServer/0 | 04-dic-2026 | 789 (364 FGN, 425 Policía) | FGN → fiscalia.csv (357); Policía → policia.csv (424: estaciones que reciben denuncias) |
| ServiciosFiscalia / RecepcionDenunciasFiscalia | https://services.arcgis.com/lq8KepGWoqMa93pJ/arcgis/rest/services/ServiciosFiscalia/FeatureServer/0 | 26-oct-2017 (vieja) | 405 | 403 (SAU, salas de denuncia, URI, CAIVAS, CAVIF, Casas de Justicia, CTI, GATED); verificar vigencia |
| CAF | https://services.arcgis.com/lq8KepGWoqMa93pJ/arcgis/rest/services/CAF/FeatureServer/0 | 13-feb-2026 | 100 | 99; los campos X/Y vienen cruzados (se corrigió) |

Calidad: sedes reales (767 puntos distintos para 5.104 despachos; solo 22 caen en el centroide o la cabecera). 17 puntos descartados por estar a más de 50 km de su municipio (errores de código DANE o de coordenada en la fuente). Aplicaciones de origen: visor 9e38e436e9e645b3a39a837fe42e2b5d ("Directorio de sedes y despachos de la FGN") y 5a01fb2c742f4e3395985fd96b0eff84 ("Salas de denuncia cerca de mí").

### 2. Policía Nacional
- Puntos de recepción de denuncias de la Policía (capa FGN de arriba): 424, sede real con DANE.
- OpenStreetMap (amenity=police, con nombre): 1.497 puntos (CAI, estaciones, subestaciones). Licencia ODbL 1.0. Sin código DANE en la mayoría (OSM rara vez trae addr:city): falta cruzarlos por punto en polígono con los límites municipales. Incluye puntos de Bogotá, Medellín y Cali: el agente territorial puede preferir sus fuentes oficiales.
- **No sirven**: datos.gov.co `wh4c-p92i` "Puntos y Grupos Atención al Ciudadano Policía Nacional" (95 filas, 14-sep-2021): la columna de geometría perdió el punto decimal y repite el mismo valor en lat y lon (ej. `[-4210036788994130, -4210036788994130]`). No se pudo recuperar la longitud: descartado.
- Sin coordenadas (solo dirección, para geocodificar): `cfw3-85b5` / `vqev-tc8j` (71 oficinas de atención al ciudadano), `p3qv-djzi` / `jysc-4jm5` (14-15 centros de conciliación de la Policía; el segundo trae nombres de funcionarios: no usar), `jwvi-unqh` (4.805 cuadrantes con unidad/CAI, sin coordenadas y con celulares de cuadrante).
- Servidor GIS de la Policía (https://gis.policia.gov.co:6443/arcgis/rest/services) es público pero solo tiene capas operativas (cuadrantes, eventos); no hay capa de estaciones/CAI.

### 3. Comisarías de familia — MinJusticia, datos.gov.co `7tuu-upb2`
URL: https://www.datos.gov.co/resource/7tuu-upb2.json · Fecha: 09-jul-2026 · Licencia CC BY-SA 4.0 · 1.249 filas.
Coordenadas tomadas de `coordenadas_de_ubicaci_n` (DMS o decimal); las columnas `latitud`/`longitud` están dañadas (separadores de miles, ej. "-75,551,670") y no se usan. 1.168 con coordenada; 70 sin coordenada ("No se logró ubicar en Google maps", "Null"); 9 descartadas por lejanía; 25 en la cabecera exacta (marcadas). Calidad: mayoritariamente sedes reales capturadas en Google Maps por cada municipio.

### 4. Alcaldías y personerías — MinTIC, datos.gov.co `kqut-4h4r` "Directorio Georreferenciado de Entidades Públicas"
URL: https://www.datos.gov.co/resource/kqut-4h4r.json · Fecha: 19-nov-2026 · Licencia CC BY-SA 4.0 · 7.333 entidades.
Trae dos puntos: `latitud_municipio` (centroide geométrico, usado solo como referencia) y `latitud_entidad` (sede). Se exportan alcaldías (1.111) y personerías (1.091). 38 y 40 coinciden con el punto de cabecera DANE a menos de 30 m (marcadas como centroide; pueden ser reales si la alcaldía está en la plaza, pero no se puede asegurar). 11 y 13 descartadas por lejanía. Las sedes centrales de entidades nacionales (25: FGN, Medicina Legal, INPEC, Registraduría, MinTrabajo, Colpensiones, Defensoría, Procuraduría, URT, ANT, Migración, ICBF, MinJusticia, Rama, JEP, superintendencias, UNP, DIPON) van aparte: son una sede por entidad, casi todas en Bogotá.

### 5. ICBF — datos.gov.co `tkbc-zme7` "Georreferenciación de Centros Zonales"
URL: https://www.datos.gov.co/resource/tkbc-zme7.json · Fecha: 23-jul-2026 · Licencia CC BY-SA 4.0 · 218 filas.
Lat/lon vienen cruzadas (`longitud_gd` es la latitud): corregido. 216 con coordenada, 212 puntos distintos, ninguno en centroide: sedes reales. 7 sin DANE por nombre de municipio ambiguo.

### 6. INPEC — datos.gov.co `24zf-4cfu` "Directorio de Establecimientos de Reclusión del Orden Nacional"
URL: https://www.datos.gov.co/resource/24zf-4cfu.json · Fecha: 31-jul-2025 · Licencia CC BY-SA 4.0 · 126 filas.
Coordenadas en DMS con formatos mezclados: convertidas. 125 válidas (1 descartada). Sedes reales. Complemento OSM (amenity=prison): 170, incluye cárceles municipales y de otro orden; con duplicados frente al INPEC oficial.

### 7. UNP — datos.gov.co `rjax-8qyz` "SEDES UNP"
URL: https://www.datos.gov.co/resource/rjax-8qyz.json · Fecha: 26-ago-2026 · CC BY-SA 4.0 · 33 filas (1 de encabezado repetido). 30 con coordenada; 3 sedes de Bogotá comparten punto.

### 8. OpenStreetMap — Overpass API
Consulta: `amenity=police | amenity=courthouse | office=notary | amenity=prison` dentro de Colombia, `out center tags`. Base OSM del 12-dic-2026 22:14 UTC; 2.346 elementos (solo se exportan los que tienen nombre). Licencia ODbL 1.0, atribución "© colaboradores de OpenStreetMap". URL por elemento en `url_fuente`. Calidad: puntos mapeados a mano, por lo general sobre el edificio; cobertura desigual (fuerte en capitales, débil en lo rural); los juzgados (228) y las notarías (145) cubren una fracción pequeña del universo.

## Lo que NO se consiguió (y por qué)

| Entidad | Qué se buscó | Resultado |
|---|---|---|
| Medicina Legal | datos.gov.co, ArcGIS, directorio https://siclico.medicinalegal.gov.co/directorioML/ | El directorio oficial lista regionales, seccionales y unidades básicas con dirección, **sin coordenadas**. En datos.gov.co solo hay estadística forense. → para geocodificar. |
| Registraduría | https://wapp.registraduria.gov.co/GTH/directorio/buscar.php | Directorio con dirección y correo, **sin coordenadas**. `mv2e-prx5` es Divipole (puestos de votación), no sedes. → geocodificar. |
| SNR (notarías, ORIP) | datos.gov.co, supernotariado.gov.co, ArcGIS | Sin dataset oficial con coordenadas. Hay un tablero ArcGIS "Registros y Notarías" (710c5a4e…) alimentado por una encuesta Survey123 de un tercero (173 registros), no oficial: no se usó. Solo OSM (145 notarías). |
| Rama Judicial | ramajudicial.gov.co/mapa-judicial, hub sigraj-1-ramajudicalcol.hub.arcgis.com | El hub no expone capas públicas de sedes; el "Directorio Nacional" es por despacho y sin coordenadas. Solo OSM (228) y 2 sedes centrales. |
| Defensoría, Procuraduría | datos.gov.co, ArcGIS | No hay datasets de regionales/provinciales con coordenadas (la Procuraduría tiene directorio de funcionarios: datos personales, no se usó). Solo sede central. |
| Unidad para las Víctimas | geoportal UARIV, datos.gov.co | El geoportal publica estadística por municipio, no puntos de atención. `y6ru-nqsj` mezcla datos municipales. Solo sede central. |
| Migración Colombia, URT, ANT, Colpensiones, MinTrabajo | datos.gov.co, ArcGIS | Solo estadística o activos de información; ningún dataset de oficinas con coordenadas. Solo sede central (MinTIC). |
| Casas de Justicia (MinJusticia) | `bmcc-69wd` | 158 casas con dirección, **sin coordenadas** (descargado para geocodificar). |
| Centros de conciliación (SICAAC) | `7p9a-zd9k` | 1.035 centros con dirección, **sin coordenadas** (descargado). |
| Consultorios jurídicos | `4cym-4b76` | 189 con dirección, **sin coordenadas**; trae nombres de directores en algunos casos (no usar). |

Los crudos de casas de justicia, centros de conciliación, consultorios y oficinas de Policía están en `geo/fuentes/datosgov_*/datos.json` para el agente de geocodificación.

## Advertencias para quien una todo

- Fiscalía tiene tres capas que se solapan (directorio 2026, sitios de denuncia 2026 y capa de 2017); conviene deduplicar por cercanía (menos de 50 m) y preferir las de 2026.
- OSM y las fuentes oficiales se solapan en Policía e INPEC; prefiera la oficial cuando estén a menos de 100 m.
- Los puntos `centroide_municipio` de este inventario no son centroides seguros: es una marca de sospecha (coinciden con el centroide o con la cabecera DANE).
