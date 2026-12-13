# Mapa de puertas: sedes georreferenciadas

Puntos de atención de las entidades que recomienda ENTIAPP, la herramienta del equipo CiudadanIA (reto 2 de Justicia, MinJusticia, "¿A qué puerta toco?"). Cada sede trae coordenadas, cómo se obtuvieron y un enlace que la abre en Google Maps.

Corte: 12 de diciembre de 2026.

## Cifras

| Ubicación | Sedes |
|---|---|
| **Total en la matriz** | **25.511** |
| Sede según una fuente oficial | 13.811 |
| Cuadra de la dirección (cruce de sus vías) | 5.941 |
| Misma dirección que otra sede ya ubicada | 1.152 |
| Ubicada por el nombre en OpenStreetMap | 219 |
| En el palacio municipal (punto de la alcaldía) | 236 |
| Sede según LegalApp | 79 |
| Edificio de OpenStreetMap (por nombre, o único de esa entidad en el municipio) | 33 |
| Aproximada: centro poblado (corregimiento) de la sede | 195 |
| Aproximada: casco urbano del municipio | 3.837 |
| Aproximada: centro del municipio | 1 |
| Sin coordenada | 7 |

El 84 % de las sedes (21.471) tiene un punto que lleva a la sede o a su edificio. Las demás quedan en el casco urbano o en el corregimiento, nunca en el centro geométrico del municipio, que puede caer en zona rural. Las 7 sin coordenada no traen municipio en la fuente.

En las puertas de primer nivel, el punto lleva a la sede en el 99 % de personerías y alcaldías, el 95 % de las comisarías, el 96 % de la Fiscalía, el 95 % de los juzgados civiles o promiscuos municipales, el 92 % de las notarías, el 93 % de los juzgados de familia, el 90 % de Medicina Legal, el 85 % de las inspecciones de policía, el 78 % de la Policía, el 67 % de las oficinas de registro y el 66 % de la Registraduría. El detalle está en `salida/VALIDACION.md`.

## Cobertura por municipio

Cada uno de los 1.122 municipios y áreas no municipalizadas del DANE se revisa contra las 7 puertas que todo municipio debe tener: alcaldía, personería, comisaría de familia, inspección de policía, Policía Nacional, juzgado civil o promiscuo municipal y Registraduría.

| Estado | Municipios |
|---|---|
| Completo: las 7 puertas con su sede ubicada | 688 |
| Completo, con alguna puerta en ubicación aproximada | 411 |
| Con alguna puerta sin sede en ninguna fuente | 5 |
| Área no municipalizada (la atiende el departamento) | 18 |

| Puerta | Municipios sin sede en las fuentes | Municipios con sede solo aproximada |
|---|---|---|
| Alcaldía | 0 | 8 |
| Personería | 1 | 9 |
| Comisaría de familia | 1 | 35 |
| Inspección de policía | 2 | 49 |
| Policía Nacional | 2 | 175 |
| Juzgado civil o promiscuo municipal | 0 | 32 |
| Registraduría | 0 | 333 |

- `salida/cobertura_municipios.csv`: una fila por municipio, con cuántas sedes tiene de cada puerta y si están ubicadas, aproximadas o faltan.
- `salida/alertas_cobertura.csv`: una fila por puerta que falta o que solo tiene ubicación aproximada.

El 12 de diciembre se buscaron una por una las puertas que faltaban, en los sitios de las alcaldías y las gobernaciones, en datos.gov.co y en la lista pública de instituciones de LegalApp (`fuentes/busqueda_*.csv`, 232 sedes con dirección), y se sumó el directorio nacional de comisarías e inspecciones de MinJusticia (`fuentes/egce_ins_com.csv`, 2.185 sedes en 968 municipios). Siguen sin sede en ninguna fuente 6 puertas en 5 municipios:

- **Inspección de policía:** Toledo (Norte de Santander) y Barrancominas (Guainía).
- **Comisaría de familia:** Riosucio (Chocó).
- **Policía:** Nuevo Belén de Bajirá (Chocó) y Barrancominas (Guainía); policia.gov.co no publica esas subestaciones.
- **Personería:** San Andrés no tiene personería; la Defensoría del Pueblo regional queda en el mapa como referencia, sin reemplazarla.

La lista completa está en `salida/alertas_cobertura.csv`.

Que un municipio salga "sin sede" no quiere decir que la entidad no exista allí. Quiere decir que ni LegalApp, ni las fuentes oficiales, ni OpenStreetMap la traen. Antes de recomendar esa puerta, se confirma con la entidad.

## Cómo verlo en Google Maps

1. **Un punto:** la columna `google_maps` de la matriz abre la coordenada, y `google_maps_busqueda` busca el nombre y la dirección en Google Maps.
2. **Todas las sedes en un mapa propio (Google My Maps):** entra a mymaps.google.com, crea un mapa y en cada capa usa "Importar". Hay dos opciones:
   - Sube un KML de `salida/kml/`. Hay uno por capa, ordenado por departamento.
   - Sube un CSV de `salida/mymaps/`. Hay bloques de 2.000 filas, que es el máximo que My Maps acepta por capa. Al importar, marca Latitud y Longitud como posición y Nombre como título.
3. **Google Earth:** abre directamente cualquier KML de `salida/kml/`.
4. **Visor web:** `visor/` es una página que muestra todas las sedes con filtros por capa, buscador y botón "Abrir en Google Maps". Para correrla en local: `python3 -m http.server --directory visor`.

## Archivos

| Ruta | Qué es |
|---|---|
| `salida/matriz_puntos_1.csv`, `_2.csv`, `_3.csv` | Matriz maestra, partida en bloques de menos de 10 MB para poder subirla a GitHub. Una fila por sede. |
| `salida/geojson/<capa>.geojson` | Puntos por capa en GeoJSON (WGS84) |
| `salida/kml/<capa>.kml` | Capas para Google My Maps y Google Earth, con colores según la calidad de la ubicación |
| `salida/mymaps/<capa>_<n>.csv` | CSV listos para importar en My Maps |
| `salida/VALIDACION.md` | Chequeos automáticos, error de la geocodificación, cobertura por entidad y por municipio |
| `salida/cobertura_municipios.csv` | Una fila por municipio: sedes de cada puerta y su estado |
| `salida/alertas_cobertura.csv` | Puertas que faltan o que solo tienen ubicación aproximada, por municipio |
| `salida/muestra_revision.csv` | 40 puntos al azar para que una persona los revise en Google Maps |
| `salida/fusiones.csv` | Sedes que se juntaron porque estaban repetidas entre fuentes |
| `salida/resumen.json` | Conteos por calidad de la ubicación y por entidad |
| `fuentes/nacional_*.csv`, `fuentes/territorial_*.csv` | Puntos oficiales normalizados, uno por fuente |
| `fuentes/geocodificado.csv` | Direcciones convertidas en coordenadas |
| `fuentes/registraduria_sedes.csv`, `fuentes/nacional_registraduria.csv` | Directorio oficial de sedes de la Registraduría (1.244) y su versión ubicada en el mapa |
| `fuentes/rama_despachos.csv`, `fuentes/nacional_rama.csv` | Directorio oficial de despachos de la Rama Judicial (6.945; 5.890 con coordenada) y su versión ubicada en el mapa |
| `fuentes/medicina_sedes.csv`, `fuentes/nacional_medicina.csv` | Directorio oficial de Medicina Legal (283 dependencias, todas con coordenada) y las 205 sedes que atienden público |
| `fuentes/policia_estaciones.csv`, `fuentes/nacional_policia_directorio.csv` | Directorio de unidades de policia.gov.co y de cuadrantes de datos.gov.co (4.363 filas, sin coordenadas) y las 2.260 unidades ubicadas en el mapa |
| `fuentes/snr_sedes.csv`, `fuentes/nacional_snr.csv` | Directorio oficial de la Superintendencia de Notariado y Registro: 923 notarías (854 con coordenada) y 197 oficinas de registro, y su versión ubicada en el mapa |
| `fuentes/busqueda_*.csv`, `fuentes/nacional_busqueda.csv` | Búsqueda puntual en sitios oficiales de las puertas que faltaban (inspecciones, comisarías, personerías, alcaldías, Policía) y las 232 sedes con dirección, ubicadas en el mapa |
| `fuentes/egce_ins_com.csv`, `fuentes/nacional_egce_ins_com.csv` | Comisarías e inspecciones del directorio de funcionarios habilitados para conciliar de MinJusticia (datos.gov.co egce-jd6s, CC BY-SA 4.0, 3-nov-2026), sin nombres; se dejan por fuera 18 filas cuyo nombre apunta a otro municipio |
| `fuentes/dir_*.csv`, `fuentes/nacional_dir_*.csv` | Directorios oficiales de Procuraduría (82 regionales y provinciales), Unidad para las Víctimas (291), Defensoría (67), ICBF (251: 33 regionales y 218 centros zonales), Colpensiones (81) y MinTrabajo (36 direcciones territoriales), y su versión ubicada en el mapa (`scripts/directorios2_descargar.py`) |
| `fuentes/pendientes_*.csv` | Las listas de puertas faltantes que se buscaron |
| `fuentes/osm_puntos_entidades.csv` | Alcaldías, estaciones de policía, palacios de justicia y otras sedes tomadas de OpenStreetMap |
| `fuentes/divipola_centroides.csv`, `fuentes/limites_municipios/` | Centros y polígonos de los municipios (DANE) |
| `fuentes/INVENTARIO_*.md`, `fuentes/GEOCODIFICACION.md` | URL, fecha, licencia y calidad de cada fuente, y el método de geocodificación |

### Columnas de la matriz

`id`, `codigo_entidad` (mismo código de la taxonomía), `entidad`, `capa`, `tipo_institucion`, `nombre`, `departamento`, `municipio`, `codigo_dane`, `localidad`, `direccion`, `telefono`, `correo`, `web`, `horario`, `lat`, `lon`, `precision`, `precision_texto`, `sede_compartida`, `validacion`, `alerta`, `fuente_coordenada`, `url_fuente_coordenada`, `fuente_registro`, `google_maps`, `google_maps_busqueda`.

La columna `precision` toma uno de estos valores, de mejor a peor:

1. `sede_oficial`: coordenada publicada por la entidad o un portal oficial.
2. `geocodificado_direccion`: cruce de las dos vías de la dirección.
3. `legalapp_sede`: coordenada propia de LegalApp.
4. `osm_nombre`: edificio de OpenStreetMap con el nombre de la sede.
5. `misma_direccion`: otra sede ya ubicada tiene la misma dirección en el mismo municipio.
6. `geocodificado_nombre`: lugar de OpenStreetMap encontrado por el nombre.
7. `osm_unico_municipio`: el único edificio de esa entidad en OpenStreetMap dentro del municipio, por ejemplo el único palacio de justicia.
8. `palacio_municipal`: la dirección dice palacio municipal o alcaldía, y se usa el punto de la alcaldía.
9. `centro_poblado`: aproximada; el corregimiento que nombra la sede, según el DANE.
10. `cabecera_municipal`: aproximada; casco urbano del municipio.
11. `centroide_municipio`: aproximada; centro geométrico del municipio. Solo queda en Tarapacá, que no tiene casco urbano en el DANE.

## Método

1. **Base** (`construir_base.py`): las sedes de LegalApp y las sedes por localidad, cada una con su código de entidad y su código DANE. Se dejan por fuera los conciliadores en equidad, porque son personas naturales. Se corrigen errores de municipio de LegalApp con señal clara: sedes de Armenia (Quindío) registradas en Armenia (Antioquia), sedes "de Buga" registradas en Bugalagrande, notarías y oficinas de registro cuyo nombre dice en qué municipio están (585 corregidas; las oficinas de registro se cotejan con la lista completa de la Superintendencia) y sedes sin municipio en los departamentos Arauca, Boyacá y Bolívar.
2. **Fuentes oficiales con coordenadas:**
   - datos.gov.co: comisarías de MinJusticia, centros zonales del ICBF, directorio de entidades de MinTIC, INPEC y UNP.
   - Servicios de mapas de la Fiscalía.
   - Datos Abiertos de Bogotá, geoportal de la Alcaldía de Medellín e IDESC de Cali.
   - Directorio Nacional de Despachos de la Rama Judicial (directoriojudicial.ramajudicial.gov.co): trae coordenadas de 5.890 despachos; se descartaron 214 que la propia fuente pone fuera del municipio del despacho.
   - Directorio Institucional de Medicina Legal (siclico.medicinalegal.gov.co): coordenadas de todas sus sedes.
   - Directorio de notarías de la Superintendencia de Notariado y Registro (supernotariado.gov.co): coordenadas de 854 notarías; se borraron 55 que caían a más de 15 km de su municipio. Sus 197 oficinas de registro no traen coordenadas y se geocodifican.
   - Directorios sin coordenadas, cuyas direcciones se geocodifican (`scripts/directorio_geocodificar.py`): sedes de la Registraduría (wapp.registraduria.gov.co) y unidades de Policía (policia.gov.co, completado con el directorio de cuadrantes de datos.gov.co jwvi-unqh, de 2020, solo en los municipios que policia.gov.co no cubre). Lo que no se logra ubicar por dirección queda en el casco urbano de su municipio.
   - OpenStreetMap, para juzgados, notarías, cárceles, alcaldías y estaciones de policía.
3. **Geocodificación:** cada dirección se ubica en el cruce de sus dos vías, calculado en local con el extracto de OpenStreetMap de Geofabrik. Se compararon 5.688 sedes que tienen a la vez punto oficial y punto geocodificado: la diferencia mediana es de 76 m, el 76 % queda a menos de 300 m y el 88 % a menos de 1 km.
4. **Consolidación** (`consolidar.py`): cada punto oficial se empareja con su sede de la base (misma entidad, mismo municipio, nombre o dirección parecidos). Primero se emparejan los puntos exactos, para que una fila de directorio ubicada por dirección no le quite la sede a un punto exacto; una fila de directorio que coincide con una sede ya ubicada no se repite, y dos despachos con número distinto nunca se toman por el mismo. Luego se toma la mejor coordenada de cada sede, en el orden de `precision`. Cada punto se valida contra el polígono de su municipio y se descarta si cae afuera; así se descartaron 456. Un punto que la fuente ya declara aproximado (casco urbano) se conserva aunque varias sedes compartan ese mismo punto. Luego se fusionan las sedes repetidas (una sede con número distinto nunca se fusiona) y, si no queda ningún punto válido, se usa el centro del municipio.
5. **Afinado de las sedes sin punto propio** (en `consolidar.py`), de la señal más fuerte a la más débil: edificio de OpenStreetMap, misma dirección que otra sede ya ubicada, palacio municipal, corregimiento nombrado y, al final, casco urbano. El único edificio de una entidad en el municipio solo se usa si su nombre corresponde a la entidad y si en el municipio hay pocas sedes de ese tipo.
6. **Cobertura por municipio y alertas** (en `consolidar.py`).
7. **Validación** (`validar.py`).

Para regenerar todo: `python3 -I construir_base.py && python3 -I consolidar.py && python3 -I validar.py`. Las fuentes que se descargan o se calculan aparte tienen su propio script en `scripts/`: `osm_puntos_entidades.py`, `registraduria_descargar.py`, `registraduria_geocodificar.py`, `rama_descargar.py`, `medicina_descargar.py` y `medicina_normalizar.py`, `policia_descargar.py` y `policia_normalizar.py`, `snr_descargar.py`, `busqueda_normalizar.py` (junta las búsquedas puntuales), `directorios2_descargar.py`, `fiscalia_contacto.py` (teléfono y horario de la Fiscalía), y `directorio_geocodificar.py`, que ubica cualquier directorio sin coordenadas (por ejemplo `python3 -I scripts/directorio_geocodificar.py fuentes/rama_despachos.csv fuentes/nacional_rama.csv`).

El nombre del producto (ENTIAPP) que aparece en las capas está en la constante `PROYECTO` de `consolidar.py`.

## Alertas

La columna `alerta` marca 640 sedes:

- **367 con municipio dudoso, según la geocodificación:** el nombre apunta a otro municipio; por ejemplo, una oficina de registro "de Duitama" registrada en otro municipio.
- **260 cuyo nombre menciona otro municipio** y no se pudieron corregir solas (el nombre coincide con varios municipios o con un corregimiento). Son probables errores de LegalApp y quedan en ubicación aproximada.
- **5 tomadas de OpenStreetMap:** no aparecen en LegalApp; hay que confirmar que siguen abiertas.
- **8 sin municipio en la fuente.**

Otras cosas que conviene saber:

- **Ubicación aproximada:** los puntos por cruce de vías llevan a la cuadra, no a la puerta. Los del casco urbano o el corregimiento son solo una referencia. Antes de ir, conviene confirmar la dirección con la entidad.
- **Sedes compartidas:** 4.533 sedes comparten punto con otras cinco o más, por ejemplo en palacios de justicia o casas de justicia. Están marcadas en `sede_compartida`.
- **Datos para contrastar:**
  - Las sedes de la Personería de Bogotá son de 2019.
  - Las capas del plan de ordenamiento de Medellín y Cali son de 2014.
- **Sin coordenadas oficiales:** Registraduría, Policía (fuera de Bogotá y Cali), oficinas de registro, Defensoría, Procuraduría, Unidad para las Víctimas y MinTrabajo. Sus puntos salen de la geocodificación de sus directorios, de OpenStreetMap o del afinado.
- **Policía:** el directorio de cuadrantes de datos.gov.co es de junio de 2020. 138 unidades de policia.gov.co quedaron por fuera porque no dicen en qué municipio están (subestaciones de corregimiento sin estación madre).
- **Teléfono y horario:** cuando LegalApp no los trae se toman de la fuente oficial (Fiscalía, Policía, Rama, Registraduría, notarías). Aún faltan teléfono en 3.781 sedes y horario en 5.158; la Unidad para las Víctimas solo publica teléfono por dirección territorial.
- **Municipio corregido por el nombre:** unas 1.000 sedes de LegalApp (centros zonales del ICBF, estaciones de Policía, casas de justicia, inspecciones, puntos de Colpensiones) estaban en otro municipio aunque el nombre dice cuál es; se pasan al municipio que nombran solo si es uno solo en el departamento, o en el país. No se corrigen las localidades de Bogotá, los corregimientos con nombre de otro municipio ni los barrios.
- **Sin directorio:** no hay un directorio vigente de procuradurías judiciales (el de la Resolución 218 de 2022 está derogado) ni de inspecciones de trabajo municipales.
- **Inspecciones y comisarías buscadas a mano:** ninguna alcaldía publica coordenadas; unas 12 direcciones son solo un barrio o "cabecera municipal". Cuando dos fuentes oficiales dan direcciones distintas, quedan las dos y la diferencia está en la columna `notas` de `fuentes/busqueda_*.csv`.
- **Medicina Legal:** la Unidad Básica García Rovira (Málaga, Santander) trae una coordenada a unos 130 km del municipio; se descarta y queda en su dirección o en el casco urbano.

## Licencias de las fuentes

- datos.gov.co y portales de datos abiertos: CC BY-SA 4.0 o la licencia que indica cada conjunto (ver los inventarios).
- OpenStreetMap: ODbL 1.0, © colaboradores de OpenStreetMap.
- DANE: DIVIPOLA y Marco Geoestadístico Nacional 2023.
- Registraduría, Rama Judicial, Medicina Legal, Superintendencia de Notariado y Registro, policia.gov.co, Procuraduría, Unidad para las Víctimas, Defensoría, ICBF, Colpensiones, MinTrabajo, la lista pública de instituciones de LegalApp y los sitios de alcaldías y gobernaciones: directorios públicos de sus sitios oficiales (información pública, Ley 1712 de 2014); no declaran licencia abierta, se usan con fines informativos y con atribución.
- Directorio de cuadrantes de la Policía (datos.gov.co jwvi-unqh): CC BY-SA 4.0.
