# Inventario de fuentes territoriales y capa de respaldo

Fecha de descarga: 12-dic-2026. Scripts (fuera de las carpetas de descarga, ejecutados con `python -I`):
- `geo/scripts/terr_divipola_limites.py`: centroides DIVIPOLA y límites MGN simplificados (necesita pyshp + shapely).
- `geo/scripts/terr_normalizar.py`: normaliza las fuentes de Bogotá, Medellín y Cali (necesita shapely).

Para reproducir: crea un venv con `pip install pyshp shapely` y corre los dos scripts desde `geo/`.

Validación aplicada a todos los puntos: rango de Colombia (lat -4.3 a 13.5, lon -82 a -66.8) y que el punto caiga dentro del polígono de su municipio (MGN DANE 2023 con tolerancia de unos 500 m). Los que no cumplen se descartan y se cuentan abajo. `precision` = `sede_oficial` en todas las filas: la coordenada viene de la capa oficial de la entidad. Cuando la capa es un polígono (predio o edificación del POT), se usa un punto interior (`representative_point`) en lugar del centroide. No se incluyen datos personales: se omitieron nombres de inspectores, alcaldes y titulares y sus correos personales.

## 1. Capa de respaldo

| Archivo | Fuente (URL) | Fecha del dato | Licencia | Filas | Calidad |
|---|---|---|---|---|---|
| `divipola_centroides.csv` | DANE, DIVIPOLA Códigos municipios, datos.gov.co `gdxc-w37w` https://www.datos.gov.co/d/gdxc-w37w | filas actualizadas el 24-ene-2025 | CC BY-SA 4.0 | 1.122 municipios (incluye islas y áreas no municipalizadas) | 100 % dentro de Colombia; 1.121 de 1.121 centroides caen dentro de su polígono MGN |
| `divipola_centros_poblados.csv` | DANE, DIVIPOLA cabeceras y centros poblados, `xaxy-8nri` https://www.datos.gov.co/d/xaxy-8nri | 24-ene-2025 | CC BY-SA 4.0 | 8.160 con coordenadas (1.103 cabeceras CM y 7.057 centros poblados CP); se descartó 1 sin coordenadas | 100 % dentro de Colombia |
| `limites_municipios/municipios_mgn2023_simplificado.geojson` | DANE, Marco Geoestadístico Nacional 2023, nivel municipio: https://geoportal.dane.gov.co/descargas/mgn_2023/MGN2023_MPIO_POLITICO.zip | versión MGN 2023 (archivos del 18-dic-2023) | Datos abiertos DANE (uso con cita de la fuente) | 1.121 polígonos, 6,9 MB | Simplificado a 0,001° (unos 110 m) conservando la topología, con 5 decimales. Falta 27493 Nuevo Belén de Bajirá (Chocó), que aún no está en el MGN 2023. Datum MAGNA-SIRGAS geográfico (equivale a WGS84 a escala de metros). El shapefile original sin simplificar queda en `mgn_dane_2023_raw/` |

Columnas de `divipola_centroides.csv`: codigo_dane, codigo_departamento, departamento, municipio, tipo_municipio, lat, lon, en_colombia.

Nota: los servicios ArcGIS del geoportal del DANE (`/query`) los bloquea un firewall (el "Attack ID" que devuelve); por eso se usó la descarga directa del MGN.

## 2. Bogotá D.C. (codigo_dane 11001)

Portal: Datos Abiertos Bogotá (CKAN) https://datosabiertos.bogota.gov.co

| Archivo | Entidad / dataset (URL) | Publica | Fecha del dato | Licencia | Filas | Calidad |
|---|---|---|---|---|---|---|
| `territorial_bogota_comisarias.csv` | COM: `acceso-a-la-justicia-comisarias-de-familia-bogota-d-c` | SDIS | 17-nov-2026 | CC BY-SA 4.0 | 37 | Muy buena: coordenada de sede, dirección, horario |
| `territorial_bogota_casas_justicia.csv` | CJ: `casa-justicia-bogota-d-c` | SDSCJ | 31-jul-2026 | CC BY-SA 4.0 | 17 | Muy buena |
| `territorial_bogota_inspecciones.csv` | INS: `inspeccion-de-policia-sdg-bogota-d-c` | SDG | 15-ene-2026 | CC BY-SA 4.0 | 81 (85 registros, 4 duplicados) | Buena. El nombre se arma con el código de inspección (p. ej. "Inspección de Policía 1A") |
| `territorial_bogota_policia.csv` | POL: estaciones (`estacion-de-policia-para-bogota-d-c`, 21) y CAI (`centro-de-atencion-accion-para-bogota-d-c`, 158) | SDSCJ | 31-jul-2026 | CC BY-SA 4.0 | 179 | Muy buena |
| `territorial_bogota_fiscalia.csv` | FIS: URI (6), Salas de Atención al Usuario (6), CAV/CAVIF/CAIVAS/CAPIV (4) | SDSCJ | 30-jul-2026 | CC BY-SA 4.0 | 16 | Muy buena |
| `territorial_bogota_alcaldias_locales.csv` | ALC: `alcaldia-local-bogota-d-c` | SDG | 15-ene-2026 | CC BY-SA 4.0 | 20 | Buena (se omitieron nombre y correo del alcalde) |
| `territorial_bogota_redcade.csv` | CADE (código nuevo): SuperCADE/CADE `red-de-centros-de-atencion-distrital-especializada-red-cade` | Secretaría General | 26-ago-2026 | CC BY-SA 4.0 | 32 | Buena. Se descartaron 2 puntos de Chía (fuera de Bogotá) |
| `territorial_bogota_ciom.csv` | CIOM (código nuevo): Casas de Igualdad de Oportunidades para las Mujeres `casa-de-igualdad-de-oportunidades-para-las-mujeres-para-bogota` (corte jul-2026) | Secretaría de la Mujer | 19-ago-2026 | CC BY-SA 4.0 | 21 | Buena (venía en EPSG:3857 y se convirtió a WGS84) |
| `territorial_bogota_personeria.csv` | PER (47), CC centros de conciliación de la Personería (10), UV puntos CLAV/Centro Dignificar (8): `sedes-personeria-de-bogota` | Personería de Bogotá | jul-2019 | No especificada | 65 | REGULAR: dato de 2019 y coordenadas dañadas en el CSV (separadores de miles). Se reconstruyeron con la regla lat = d.ddd y lon = -dd.ddd, y todas caen en Bogotá. Se descartó 1 coordenada copiada de otra fila (SuperCADE Engativá). Varias dependencias comparten la sede de la Cra 43 #25B-17. Conviene verificar contra la web de la Personería |

Otras capas disponibles en el mismo servicio de la SDSCJ (https://oaiee.scj.gov.co/agc/rest/services/Tematicos_NR/EquipamientoPMSDSCJ/MapServer) que no se usaron: cárceles, SRPA, centro de traslado por protección y C4.

## 3. Medellín (codigo_dane 05001)

MEData migró a Drupal (medata.app.medellin.gov.co) y su API CKAN responde 404. Se usó el geoportal ArcGIS de la Alcaldía: https://www.medellin.gov.co/servidormapas/rest/services (consultas `query`, salida GeoJSON en WGS84).

| Archivo | Capa | Fecha del dato | Licencia | Filas | Calidad |
|---|---|---|---|---|---|
| `territorial_medellin_comisarias.csv` | COM: `justicia_y_derecho/VC_comisariasfamilia/MapServer/0` | consulta 12-dic-2026 (capa vigente, todas "FUNCIONANDO") | No declarada en el servicio | 32 | Muy buena (la dirección sale del campo de texto) |
| `territorial_medellin_equipamientos.csv` | `ServiciosCiudad/CartografiaBase/MapServer/18` (equipamientos del POT, polígonos). Clasificación por nombre: POL 27, INS 14, ALC 10 (MasCerca y Casas de Gobierno), CJ 4, FIS 3, COM 1, MED 1, ITR 1 | fecha_actualizacion de la capa: 17-dic-2014 | No declarada | 61 (se descartaron 45 que no aplican: batallones, lotes, cementerios, otras oficinas) | REGULAR por antigüedad: es la ubicación del predio en 2014. No trae dirección |
| `territorial_medellin_sedes_paz_ddhh.csv` | `justicia_y_derecho/VM_sedes_paz_ddhh/MapServer/0` y `inclusion_soc_reconc/Sedes_DDHH_Paz/MapServer/0`: CJ (casas de justicia y UPJ) 6, ALC 6 | consulta 12-dic-2026 | No declarada | 12 (se quitaron 4 duplicados exactos, un cementerio y un albergue) | Buena |
| `territorial_medellin_sedes_atencion_ciudadano.csv` | ALC: `funcion_publica/VM_Sedes_Atencion_Ciudadano/MapServer/0` (Centros de Servicio a la Ciudadanía, MasCerca, Casas de Gobierno) | consulta 12-dic-2026 | No declarada | 22 | Buena |

No se encontró una capa propia de la Personería de Medellín ni una de CAI (los CAI salen solo de la capa POT de 2014).

## 4. Cali (codigo_dane 76001)

| Archivo | Fuente | Fecha del dato | Licencia | Filas | Calidad |
|---|---|---|---|---|---|
| `territorial_cali_equipamientos_pot.csv` | IDESC (WFS https://ws-idesc.cali.gov.co/geoserver/ows), capas POT 2014 `eqp_uba_administracion_justicia_convivencia`, `eqp_uba_seguridad_ciudadana` y `eqp_uba_sedes_administracion_publica`: POL 57 (34 CAI, 17 estaciones, 3 subestaciones, 2 distritos, 1 comando), ALC 22 (C.A.L.I.), INS 5, FIS 4, CJ 2, REG 2, DEF 1, PRO 1, PER 1, JPC 1 | POT 2014 | CC BY-SA (según la ficha de datos.cali.gov.co) | 96 (se descartaron 54: bomberos, Defensa Civil, institutos y otras oficinas) | REGULAR por antigüedad (predios del POT 2014). Polígonos convertidos a punto interior |
| `territorial_cali_centros_administracion_local.csv` | IDESC `desarrollo_territorial_pc:cali_serv_oficinas` (C.A.L.I., puntos) | consulta 12-dic-2026 | No declarada | 23 | Buena |
| `territorial_pendientes_geocodificar.csv` | datos.cali.gov.co (CKAN) `comisarias-ciudad` (11 COM), `casas-de-justicia-ciudad_cali` (3 CJ), inspecciones urbanas especiales (26 INS), `inspecciones-rurales` (15 INS), estaciones y grupos de policía 2018 (48 POL), subestaciones rurales (9 POL) | metadato 30-sep-2022 | CC BY 4.0 / CC BY-SA | 112 | SIN coordenadas en la fuente: solo dirección. Las columnas lat, lon y precision van vacías, a la espera del agente de geocodificación. No se inventó ningún punto |

## 5. Lo que no se pudo

- Barranquilla y Bucaramanga: no se alcanzaron en el tiempo disponible. En datos.gov.co no aparecieron capas con coordenadas de comisarías, inspecciones ni casas de justicia; solo estadísticas de atención.
- Polígonos desde el geoportal ArcGIS del DANE: bloqueados por firewall. Se resolvió con la descarga directa del MGN 2023.
- Personería de Medellín, Personería de Cali (fuera del predio del POT 2014) y centros de conciliación distintos a los de la Personería de Bogotá: no se encontró capa abierta con coordenadas.
- Códigos nuevos que no estaban en el brief: `CADE` (SuperCADE/CADE de Bogotá) y `CIOM` (Casas de Igualdad de Oportunidades para las Mujeres). Si se prefiere, se pueden mapear a `ALC`.

## 6. Resumen de puntos con coordenada por código (todas las ciudades)

POL 263 · ALC 103 · INS 100 · COM 70 · PER 48 · CADE 32 · CJ 29 · FIS 23 · CIOM 21 · CC 10 · UV 8 · REG 2 · DEF 1 · PRO 1 · JPC 1 · MED 1 · ITR 1. Total: 714 puntos (más 112 pendientes de geocodificar en Cali).
