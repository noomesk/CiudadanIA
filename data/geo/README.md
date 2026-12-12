# Mapa de puertas: sedes georreferenciadas

Puntos de atención de las entidades que recomienda la herramienta (reto 2 de Justicia, MinJusticia, "¿A qué puerta toco?"). Cada sede trae coordenadas, cómo se obtuvieron y un enlace que la abre en Google Maps.

Corte: 12 de diciembre de 2026.

## Cifras

| | Sedes |
|---|---|
| Total en la matriz | 22.857 |
| Sede según una fuente oficial | 7.497 |
| Cuadra de la dirección (cruce de sus vías) | 7.753 |
| Ubicada por el nombre en OpenStreetMap | 237 |
| Sede según LegalApp | 104 |
| Aproximada: centro del municipio | 7.161 |
| Sin coordenada | 105 |

El 68 % de las sedes tiene un punto mejor que el centro del municipio. Los puntos están en 1.121 municipios. En las puertas de primer nivel, la cobertura es del 94 % o más en comisarías, personerías, Fiscalía y alcaldías, y del 82 % en Policía. El detalle está en `salida/VALIDACION.md`.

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
| `salida/matriz_puntos_1.csv`, `_2.csv` | Matriz maestra, partida en dos para poder subirla a GitHub. Una fila por sede. |
| `salida/geojson/<capa>.geojson` | Puntos por capa en GeoJSON (WGS84) |
| `salida/kml/<capa>.kml` | Capas para Google My Maps y Google Earth, con colores según la calidad de la ubicación |
| `salida/mymaps/<capa>_<n>.csv` | CSV listos para importar en My Maps |
| `salida/VALIDACION.md` | Chequeos automáticos, error de la geocodificación y cobertura por entidad |
| `salida/muestra_revision.csv` | 40 puntos al azar para que una persona los revise en Google Maps |
| `salida/fusiones.csv` | Sedes que se juntaron porque estaban repetidas entre fuentes |
| `salida/resumen.json` | Conteos por calidad de la ubicación y por entidad |
| `fuentes/nacional_*.csv`, `fuentes/territorial_*.csv` | Puntos oficiales normalizados, uno por fuente |
| `fuentes/geocodificado.csv` | Direcciones convertidas en coordenadas |
| `fuentes/divipola_centroides.csv`, `fuentes/limites_municipios/` | Centros y polígonos de los municipios (DANE) |
| `fuentes/INVENTARIO_*.md`, `fuentes/GEOCODIFICACION.md` | URL, fecha, licencia y calidad de cada fuente, y el método de geocodificación |

### Columnas de la matriz

`id`, `codigo_entidad` (mismo código de la taxonomía), `entidad`, `capa`, `tipo_institucion`, `nombre`, `departamento`, `municipio`, `codigo_dane`, `localidad`, `direccion`, `telefono`, `correo`, `web`, `horario`, `lat`, `lon`, `precision`, `precision_texto`, `sede_compartida`, `validacion`, `alerta`, `fuente_coordenada`, `url_fuente_coordenada`, `fuente_registro`, `google_maps`, `google_maps_busqueda`.

La columna `precision` toma uno de estos valores, de mejor a peor:

- `sede_oficial`
- `geocodificado_direccion`
- `legalapp_sede`
- `geocodificado_nombre`
- `centroide_municipio`

## Método

1. **Base** (`construir_base.py`): las sedes de LegalApp y las sedes por localidad, cada una con su código de entidad y su código DANE. Se dejan por fuera los conciliadores en equidad, porque son personas naturales.
2. **Fuentes oficiales con coordenadas:**
   - datos.gov.co: comisarías de MinJusticia, centros zonales del ICBF, directorio de entidades de MinTIC, INPEC y UNP.
   - Servicios de mapas de la Fiscalía.
   - Datos Abiertos de Bogotá, geoportal de la Alcaldía de Medellín e IDESC de Cali.
   - OpenStreetMap, para juzgados, notarías y cárceles.
3. **Geocodificación:** cada dirección se ubica en el cruce de sus dos vías, calculado en local con el extracto de OpenStreetMap de Geofabrik. Se compararon 2.831 sedes que tienen a la vez punto oficial y punto geocodificado: la diferencia mediana es de 81 m, el 78 % queda a menos de 300 m y el 90 % a menos de 1 km.
4. **Consolidación** (`consolidar.py`): se toma la mejor coordenada de cada sede, en el orden de `precision`. Cada punto se valida contra el polígono de su municipio y se descarta si cae afuera; así se descartaron 405. Luego se fusionan las sedes repetidas (una sede con número distinto nunca se fusiona) y, si no queda ningún punto válido, se usa el centro del municipio.
5. **Validación** (`validar.py`).

Para regenerar todo: `python3 -I construir_base.py && python3 -I consolidar.py && python3 -I validar.py`.

El nombre del proyecto que aparece en las capas está en la constante `PROYECTO` de `consolidar.py`.

## Alertas

- **Ubicación aproximada:** los puntos por cruce de vías llevan a la cuadra, no a la puerta. Los del centro del municipio son solo una referencia. Antes de ir, conviene confirmar la dirección con la entidad.
- **942 sedes de LegalApp con municipio dudoso:** el nombre apunta a otro municipio; por ejemplo, una oficina de registro "de Duitama" está registrada en otro municipio. Están marcadas en la columna `alerta`.
- **Sedes compartidas:** 3.229 sedes comparten punto con otras cinco o más, por ejemplo en palacios de justicia o casas de justicia. Están marcadas en `sede_compartida`.
- **Datos para contrastar:**
  - Las sedes de la Personería de Bogotá son de 2019.
  - Las capas del plan de ordenamiento de Medellín y Cali son de 2014.
- **Sin coordenadas oficiales:** Medicina Legal, Registraduría, notarías, Rama Judicial, Defensoría, Procuraduría, Unidad para las Víctimas y MinTrabajo. Sus puntos salen de la geocodificación o del centro del municipio.

## Licencias de las fuentes

- datos.gov.co y portales de datos abiertos: CC BY-SA 4.0 o la licencia que indica cada conjunto (ver los inventarios).
- OpenStreetMap: ODbL 1.0, © colaboradores de OpenStreetMap.
- DANE: DIVIPOLA y Marco Geoestadístico Nacional 2023.
