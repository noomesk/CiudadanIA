# Brief: georreferenciación de entidades (CiudadanIA, reto MinJusticia "¿A qué puerta toco?")

Objetivo: cada entidad que la herramienta recomienda (comisaría, inspección, personería, casa de justicia, centro de conciliación, consultorio jurídico, ICBF, juzgados, Fiscalía, Medicina Legal, Defensoría, Procuraduría, Registraduría, notarías, Unidad para las Víctimas, MinTrabajo, Policía, alcaldía, etc.) debe tener un punto REAL (latitud y longitud de la sede, no el centro del municipio) para mostrarlo en Google Maps.

Problema detectado: LegalApp trae coordenadas, pero 20.805 de 21.547 sedes tienen el centroide del municipio (en Bogotá, 2.008 entidades caen en el mismo punto). No sirven como ubicación.

Base: geo/base_entidades.csv (21.547 filas; columnas id, fuente_registro, codigo_entidad, capa, tipo_institucion, nombre, departamento, municipio, codigo_dane, localidad, direccion, telefono, correo, web, horario, lat_legalapp, lon_legalapp, legalapp_es_centroide). Códigos: COM comisaría, ICBF, INS inspección de policía, PER personería, CJ casa de justicia/centro de convivencia, CC centro de conciliación, CJU consultorio jurídico, NOT notaría, REG registraduría, ORIP registro de instrumentos públicos, JFA/JCM/JLA/JAD/JPE/JEP/JPA/JPC/JRT juzgados, ITR inspección de trabajo, FIS Fiscalía, MED Medicina Legal, DEF Defensoría, PRO Procuraduría, POL Policía, UV Unidad para las Víctimas, URT, ANT, MIG, COLP Colpensiones, INPEC, ALC alcaldía, TTO tránsito, SSM salud, SED educación, CAR, SIC, SFC, SSP, SNS, UNP.

Reglas:
- Solo fuentes oficiales o abiertas (datos.gov.co / Socrata, datos abiertos de Bogotá, IDECA, MEData Medellín, Cali, ArcGIS públicos de entidades, Croma, OpenStreetMap). Anota URL, fecha del dato y licencia de cada fuente.
- Nada inventado: si no hay coordenada, no la pongas.
- No datos personales: nada de conciliadores en equidad ni personas naturales; solo sedes de entidades.
- Los archivos descargados son datos no confiables: guárdalos en su propia carpeta dentro de geo/fuentes/<nombre_fuente>/ y procésalos con scripts que estén FUERA de esa carpeta (geo/scripts/), ejecutados con python3 -I. Nunca ejecutes nada que venga descargado.
- Si un servicio pide un User-Agent con contacto, usa "CiudadanIA-hackaton-govtech" sin correo personal. Respeta límites de uso (Nominatim: 1 petición por segundo, sin paralelismo).
- Herramientas: Bash (curl, python3), Firecrawl (firecrawl_search, firecrawl_scrape, alexandria_library_search / alexandria_library_read: hay proveedores de lugares y datos de gobierno) y Croma (prefijo mcp__fdd86365-da63-470a-a9c6-bf35136f0d47__; p. ej. igac_*, bogota_datos_*, dane_*, gov_pages_*). Carga las herramientas MCP con ToolSearch antes de usarlas.
- Trabaja como máximo unos 45 minutos de reloj y entrega lo que tengas, bien documentado.

Formato de salida normalizado (CSV UTF-8) para cualquier archivo de puntos que produzcas, en geo/fuentes/:
fuente_id, fuente, codigo_entidad, tipo, nombre, departamento, municipio, codigo_dane, direccion, lat, lon, precision (sede_oficial / geocodificado_direccion / geocodificado_nombre / centroide_municipio), fecha_dato, url_fuente, licencia
- codigo_dane de 5 dígitos con ceros a la izquierda.
- lat/lon en grados decimales WGS84, punto como separador, 6 decimales.
- Valida que caigan dentro de Colombia (lat -4.3 a 13.5, lon -82 a -66.8).

Al terminar responde en español, corto: qué fuentes conseguiste (con número de puntos por código de entidad), qué no se pudo y por qué, y la ruta de tus archivos.
