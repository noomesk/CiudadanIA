# Datos · ENTIAPP "¿A qué puerta toco?"

Datos de ENTIAPP, la herramienta del equipo CiudadanIA para el reto de MinJusticia de la Hackatón GovTech 2026 (12-13 dic). La persona cuenta su problema y la herramienta le dice a qué autoridad acudir, con la norma y si debe conciliar antes.

**Criterio:** la herramienta orienta. No da asesoría legal ni califica conductas como legales o ilegales: solo da la vía correcta. Ver `guia_respuesta.md`.

## Estructura
- `json/rutas_puertas.json`: archivo principal para el agente. Trae 21 rutas verificadas, más 10 propuestas en la llave `propuestos`, sin aprobar todavía. Por cada ruta: autoridades, normas, conciliación previa, criterio de remisión y columna del directorio.
- `json/` y `csv/`: las mismas tablas en los dos formatos.
  - `directorio_puertas`: 1.102 municipios con personería, alcaldía, inspección, comisaría, juzgado municipal y puerta de familia. Llave: `codigo_dane`, de 5 dígitos.
  - `sedes_por_localidad`: sedes por localidad o comuna en Bogotá, Medellín y Cali.
  - `matriz_materias_entidades`: 12 materias del DANE por 20 entidades.
  - `casos_prueba`, `casos_prueba_ampliados` y `casos_limite`: 160 relatos con la respuesta esperada.
  - `juzgados_familia` y `juzgados_municipales`: directorio de la Rama Judicial, con corte al 7-dic-2026.
  - `legalapp_rutas`, `legalapp_glosario`, `legalapp_faq`, `legalapp_lo_que_debe_saber` y `legalapp_minutas`: contenido oficial de LegalApp (MinJusticia).
  - `legalapp_instituciones`: 30.524 sedes de LegalApp en todo el país (juzgados, comisarías, inspecciones, personerías, notarías, etc.). En JSON va partido en `legalapp_instituciones_1.json` y `_2.json`.
- `json/taxonomia.json`: primer filtro por rama del derecho (14 ramas) y segundo por submateria (71), con paso previo, primera puerta, otras puertas, juez, conciliación, norma y cuándo remitir a una persona; además, los requisitos habilitantes (`req_*`) y la lista `requisitos_transversales`. El bloque `croma` trae por submateria el trámite oficial del SUIT, las tutelas de la Corte 2025-2026 y las sentencias ancla. Las mismas tablas en `csv/taxonomia_*`, `enfoques_diferenciales` y `reglas_desempate`.
- Prueba de acierto: `prueba_acierto.py` califica un archivo de predicciones contra `casos_taxonomia` (120 relatos); `prompt_clasificador.md` es el prompt del clasificador; `csv/predicciones_plantilla.csv` es el formato. Resultado del agente a ciegas en `resultados_acierto` (rama 97,5 %, submateria 89,2 %, puerta aceptable 100 %).
- `requisitos/`: requisitos habilitantes ("Antes de ir") para las 71 submaterias, para que no inadmitan o devuelvan el trámite: requisito previo, constancia, documentos, plazo, causas de devolución, abogado, excepciones y norma. `requisitos_{A,B,C}_validado.csv` son las fichas finales (las que usa la taxonomía como `req_*`), después de dos capas de validación: un verificador independiente con Croma (`validacion_*.csv`) y una revisión automática de lenguaje y coherencia (`revisar_requisitos.py`, `revision_automatica.csv`). `correcciones_ariel_*.csv` corrige el documento base de requisitos de procedibilidad. Detalle en `docs/requisitos-habilitantes-12dic.md`.
- `croma/`: cruce con Croma del 12-dic: verificación de 92 normas, trámites del SUIT por submateria y 599 sentencias T de la Corte Constitucional.
- `construir_taxonomia.py`: regenera la taxonomía y sus JSON.
- `guia_respuesta.md`: cómo responde el agente, con las frases que sí y las que no.
- `docs/`: informes de verificación jurídica y de datos, cobertura frente a la encuesta del DANE, estado de verificación y documento de entrega.

## Fuentes
- SIGEP II (Función Pública), copia diaria del 12-dic-2026.
- Directorio de correos de la Rama Judicial, con corte al 7-dic-2026.
- Comisarías de familia de MinJusticia en datos.gov.co, actualizadas en jul-2026.
- LegalApp (MinJusticia); las sedes son de dic-2020.
- Datos abiertos de Bogotá y Medellín de 2026.
- Biblioteca de normas de la Rama Judicial (SIDN) y Gestor Normativo de Función Pública.
- Encuesta de Convivencia y Seguridad Ciudadana del DANE, 2024.
- Croma (API de datos de gobierno): SUIT de Función Pública, relatoría de la Corte Constitucional, SIDN y Función Pública, consultados el 12-dic-2026.

Todos los contactos son institucionales y publicados por las entidades. Los conciliadores en equidad van sin nombre ni contacto.
