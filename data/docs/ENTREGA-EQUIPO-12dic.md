# ENTIAPP · Qué está listo para arrancar (12-dic-2026, actualizado en la tarde)

Reto: Justicia 2, "¿A qué puerta toco?" (MinJusticia). Entrega: video de máximo 2 minutos y link del producto antes de las 13:00 del domingo 13-dic.
Criterios de evaluación: Pertinencia 30 %, Viabilidad 25 %, Impacto 25 %, Ejecución 20 %.


## Criterio que manda sobre todo (Kevin, 12-dic)
La herramienta **no da asesoría legal y no califica**. No dice si algo es legal, ilegal, delito o estafa, ni quién tiene la razón. **Solo da la vía correcta**: qué autoridad lo revisa, si hay que conciliar antes, qué llevar y la siguiente puerta. Todo está en **`kit/justicia/guia_respuesta.md`**: tabla de frases que sí y frases que no, estructura fija de la respuesta, líneas de emergencia y cuándo remitir a una persona. Ya se revisaron con ese criterio las rutas, la matriz, los casos y el mapa de pertinencia.

## 0. Novedades de la tarde (verificación con agentes)
- **Rutas corregidas con el texto vigente de la ley** (`investigacion/verificacion_juridica_2_12dic.md`):
  - Violencia intrafamiliar: no es querellable desde la Ley 1542 de 2012; "nunca se concilia" ya tiene base legal.
  - Amenaza: se denuncia directo, sin conciliar.
  - Víctimas (R16): el plazo "hasta 2028" era falso. La ventana venció el 22-ago-2026 y hoy rigen 3 años desde el hecho, con excepción por fuerza mayor. Nunca decir "ya no puede".
  - Servicios públicos (R09): ruta completa.
  - Trabajo (R12): rige el nuevo Código Procesal del Trabajo (Ley 2452 de 2025).
  - Herencia (R20): Decreto 902 vigente.
- **Matriz actualizada:** 10 cruces cambiaron de rol; el juzgado municipal ya no aplica en lo laboral.
- **120 casos de prueba:** `kit/justicia/casos_prueba_ampliados.csv`. Son 90 nuevos inspirados en temas reales, con 15 trampas y 10 fuera de ruta. El informe `investigacion/casos_prueba_informe_12dic.md` señala 7 casos de los 30 originales con la respuesta esperada dudosa (C22, C24, C25, C26, C28, C29 y C30).
- **10 rutas propuestas** (R22 a R31): `kit/justicia/rutas_propuestas.csv`.
  - Con ellas la cobertura sube del 80,8 % al 92,6 % de los problemas que reporta el DANE.
  - Las más grandes: corte o mala calidad del servicio, huecos y espacio público, fraude bancario, comparendos, personas sin EPS.
  - Informe con cifras para el pitch: `investigacion/cobertura_rutas_12dic.md`.
- **Sedes por localidad:** `kit/justicia/sedes_por_localidad.csv`. Son 234 sedes en Bogotá, Medellín y Cali, con datos de 2026 para Bogotá y Medellín.
- **Muestra del directorio contra sitios oficiales:** 25 municipios. Coincide el 52 % de las direcciones de personería, el 50 % de las de comisaría y solo el 29 % de los correos de personería.
  - Las 35 diferencias de la muestra ya se corrigieron.
  - En todo el directorio quedaron marcadas en `personeria_validacion`: 346 personerías con correo no institucional, 220 con correo que parece de la alcaldía y 59 con la misma dirección de la alcaldía.

**Cifras del DANE para el video** (encuesta de convivencia y seguridad ciudadana 2024): 5,3 millones de adultos con al menos un problema jurídico; el 48,9 % no hizo nada; el 83,8 % sin ninguna asesoría.

**Regla nueva para Angie y Edwin:** el dato más confiable es la dirección. El correo de la personería se muestra con "confírmalo en la página de la alcaldía". Si `personeria_validacion` trae una alerta, primero se muestra el teléfono.

## La idea en una línea
La persona cuenta su problema como lo diría a un amigo. La IA lo entiende y hace 1 o 2 preguntas. Las reglas del equipo eligen la puerta, la norma y si hay que conciliar antes. El directorio oficial da la dirección en su municipio. Si el caso es dudoso o peligroso, la herramienta remite a una persona.
**Regla de oro:** la IA nunca inventa una dirección, un correo ni una norma; todo sale de los archivos de abajo.

## 1. Lo que está pulido (se puede usar ya)

| # | Archivo | Qué es | Estado |
|---|---|---|---|
| 1 | `kit/justicia/rutas.csv` | **21 rutas**: problema en palabras de la gente → primera puerta → otras puertas gratis → qué pasa si no hay acuerdo → si hay que conciliar antes → norma | Las 21 tienen la norma verificada en la biblioteca de la Rama (SIDN). Las dudas abiertas están en la columna `verificar_con_abogada`. |
| 2 | `kit/justicia/directorio_puertas.csv` | **1.102 municipios × 48 columnas**: personería, alcaldía, inspección de policía, comisaría, juzgado municipal y de familia, casas de justicia, centros de conciliación, consultorios, ICBF; con dirección, teléfono, correo, fuente y validación | Validado: correos con servidor real, sedes mal archivadas descartadas, fuente más vigente por puerta. 1.078 municipios tienen las 3 puertas básicas con dirección; los 1.102 tienen juzgado municipal. |
| 3 | `kit/justicia/matriz_materias_entidades.csv` / `.json` | **12 materias × 20 entidades**: primera puerta, aplica, solo orienta o no aplica, con condición y norma | Versión 1. Falta la revisión de Sharon (9 cruces marcados para discutir). |
| 4 | `kit/justicia/casos_prueba.csv` | **30 relatos de prueba** con la ruta esperada; 10 son "trampas" (violencia, urgencia, casos ambiguos) | Listo para medir el acierto y mostrarlo en el video. |
| 5 | `kit/justicia/juzgados_familia.csv` y `juzgados_municipales.csv` | 384 juzgados de familia y 1.621 civiles o promiscuos municipales, con correo oficial | Directorio de la Rama Judicial (corte 7-dic). |
| 6 | `kit/justicia/legalapp_rutas.csv` | Las 781 rutas oficiales de LegalApp (MinJusticia) | Contenido oficial para respaldar respuestas. Tiene errores propios: no mostrar sin revisar. |
| 7 | `kit/justicia/legalapp_glosario.csv` | 419 términos jurídicos explicados | Sirve para traducir a lenguaje simple. |
| 8 | `kit/justicia/demanda_conciliacion.csv`, `demanda_casas_justicia.csv` | Demanda real por municipio | Para la cifra de impacto. |

**Páginas para entender (links de Kevin):**
- Esquema del reto desde cero: https://claude.ai/artifact/QYzqkBco5DagvCriApjbDr
- Matriz materias × entidades: https://claude.ai/artifact/N9Wh1zRYvuAW9VQHyE8qsg

**Documento de fondo:** `investigacion/equipo-ciudadania.md`. Las secciones útiles para arrancar:
- 9: método de ideación;
- 10: por qué LegalApp no basta;
- 12: antecedentes en el mundo;
- 14 y 15: validación de los datos.

## 2. Qué toma cada quien

**Sharon (estrategia y derecho)**
- Las dudas grandes ya están resueltas en `investigacion/verificacion_juridica_2_12dic.md`: solo leer y validar. Quedan 2 dudas abiertas (sucesión y fuerza mayor en víctimas) en `verificar_con_abogada`. Antes estaban estas prioridades, ya resueltas:
  1. el art. 74 de la Ley 906 (si la violencia intrafamiliar y la amenaza son querellables);
  2. el Decreto 902 de 1988 (herencias en notaría);
  3. los arts. 154 a 159 de la Ley 142;
  4. el plazo de víctimas (Ley 2421, art. 77).
- Revisar la matriz: los 9 cruces de "Para discutir con Sharon" y la celda Trabajo × juzgado municipal.
- Definir las reglas de remisión a una persona: cuándo la herramienta no responde y deriva.

**Edwin (backend)**
- Un servicio que reciba `{ruta_id, codigo_dane}` y devuelva la puerta con su dirección. Lee `rutas.csv` (columna `columna_directorio`) y `directorio_puertas.csv` (llave `codigo_dane`, 5 dígitos).
- Una tabla municipio → código DANE para cuando la persona escriba su municipio.
- Un script que corra los 30 `casos_prueba.csv` y dé el % de acierto. Esa cifra va al video.

**Angie (frontend y agentes)**
- El agente que lee el relato y lo clasifica en una de las 21 rutas o en "remitir a una persona". Debe hacer máximo 2 preguntas; por ejemplo, en el arriendo: ¿quiere el inmueble o la plata?
- Mostrar siempre las líneas de seguridad cuando el relato hable de violencia o riesgo: 155, 123 y 141.
- Usar `legalapp_glosario.csv` para explicar en lenguaje simple las palabras jurídicas que aparezcan en la respuesta.

**Kevin (producto, datos y video)**
- Guion del video con los 4 ejemplos del reto: arriendo, deuda, cuota de alimentos y convivencia.
- Mensaje de viabilidad: "LegalApp tiene el contenido; nosotros ponemos la puerta de entrada que entiende cómo habla la gente". Ver sección 10.
- Cifra de impacto con la demanda real y la encuesta de necesidades jurídicas del DANE.

## 3. Límites que hay que conocer (no esconderlos, decirlos)
- Las inspecciones de policía vienen de LegalApp 2020; no existe una fuente nacional más nueva. La herramienta muestra "confirmar con la alcaldía".
- En Bogotá (23 inspecciones) y Medellín (47) hay que pedir la localidad o la comuna para dar la sede exacta. Hoy se muestra la sede principal con aviso.
- La matriz y las reglas de "no se concilia" en violencia son regla del producto mientras Sharon confirma.
- La herramienta orienta; no da asesoría legal ni reemplaza a un abogado. Debe decirlo en pantalla.

## 4. Datos sensibles
- No se guardan relatos con nombres ni cédulas.
- Los conciliadores en equidad van sin nombre ni contacto porque son personas naturales.
- Las llaves de API van en archivos locales, nunca en el chat ni en el repositorio.


## 5. Ajustes de la última revisión (12-dic, tarde)
- **Los 7 casos dudosos están corregidos** en `casos_prueba.csv`. Hay columnas nuevas:
  - `ruta_alternativa`, para no castigar un acierto (C24 y C29);
  - `medir_en_acierto` (C30 se mide aparte);
  - `nota_revision`.
  - C25 (niño en riesgo) y C28 (responsabilidad médica) pasan a "remitir".
- **Juzgado de familia en los 1.102 municipios:** columnas `puerta_familia_juzgado`, `puerta_familia_correo` y `puerta_familia_nota`. Son 174 con juzgado propio y 928 con el juzgado municipal (CGP art. 17 num. 6).
- **La cifra de 6.821 conciliaciones.** Son solicitudes de conciliación de 2018 a 2025, en el área Familia, con el asunto "Convivencia" y la clasificación "Prevención de violencia intrafamiliar". Las tramitan sobre todo entidades públicas (3.923) y alcaldías (2.047). No prueba que se concilie la violencia: es una categoría de convivencia.
  - **En el video no decir** "se concilia la violencia".
  - **Sí se puede decir:** "el propio sistema mezcla convivencia y violencia en una misma categoría; nuestra herramienta separa primero los casos de violencia y nunca los manda a conciliar".

## 6. Taxonomía por rama del derecho (noche del 12-dic)

Primer filtro por rama del derecho, alineado con las categorías de LegalApp (MinJusticia), luego submateria y luego entidades.

- 14 ramas: Familia, Laboral, Salud y seguridad social, Civil, Consumidor y comercial, Penal, Policivo, Administrativo, Servicios públicos, Constitucional, Víctimas, Agrario, Ambiental y Personas privadas de la libertad.
- 71 submaterias: 25 verificadas (rutas.csv), 12 propuestas (R22 a R31) y 34 nuevas, marcadas "verificar_con_abogada = sí".
- 39 entidades: las 20 del directorio + 19 con canal nacional o alcaldía (Policía, Registraduría, Unidad para las Víctimas, URT, ANT, UBPD, UNP, juntas de calificación, Migración, autoridad ambiental, autoridad étnica, juzgado administrativo, juez de ejecución de penas, secretarías de tránsito, salud, educación, Sisbén, comités de convivencia).
- 8 enfoques transversales (mujer, niñez, persona mayor, discapacidad, étnico, LGBTIQ+, migrante, víctima) que suman puertas.
- 11 reglas de desempate: la pregunta que hace el agente cuando el relato cabe en dos ramas ("¿del trabajo o de la casa?").
- Los 120 casos de prueba quedan con rama y submaterias válidas (casos_taxonomia.csv), para medir acierto en dos niveles.

Archivos: taxonomia_ramas.csv, taxonomia_submaterias.csv, enfoques_diferenciales.csv, reglas_desempate.csv, casos_taxonomia.csv y json/taxonomia.json (construir_taxonomia.py los regenera).

## 7. Prueba de acierto (120 casos)

`prueba_acierto.py` califica cualquier versión del agente en tres niveles: rama, submateria y puerta (primera puerta o paso previo; "aceptable" si la esperada está entre sus otras puertas).

- Línea base sin IA (palabras clave de la taxonomía): rama 72,5 %, submateria 52,5 %, puerta aceptable 90 %. Es el piso: el agente debe superarlo.
- Techo (si elige siempre la submateria correcta): puerta aceptable 100 %. Confirma que la taxonomía y los casos están alineados.
- Para medir al agente: correr `prompt_clasificador.md` sobre `predicciones_plantilla.csv`, llenar la columna `submateria` y ejecutar `python3 prueba_acierto.py --predicciones predicciones_plantilla.csv`.
- Salida: `resultados_acierto.csv` (caso por caso) y `json/resultados_acierto.json`.
- **Prueba a ciegas con un agente (Claude Sonnet, solo con el prompt y los relatos, sin ver las respuestas):** rama 97,5 %, submateria 89,2 %, puerta exacta 87,5 %, puerta aceptable 100 %. En ninguno de los 120 casos mandó a la persona a una puerta equivocada. Predicciones en `predicciones_agente_sonnet.csv`; `resultados_acierto.csv` muestra esta corrida.
- De los 13 fallos de submateria, 10 son casos donde el agente eligió una submateria nueva más precisa que la etiqueta original (C79, C80, C84, C88, C98, C105, C107, C108, y C16 y C72 en tierra rural). No se cambió la etiqueta: queda para que Sharon decida si se aceptan.

## 8. Cruce con Croma (normas, SUIT y tutelas)

- Normas: 92 citas revisadas, 62 confirmadas, 27 corregidas en la taxonomía, 3 sin vigencia confirmada.
- SUIT: 53 de 71 submaterias con trámite oficial y enlace a gov.co (17 exactas).
- Corte Constitucional: 599 sentencias T de 2025-2026; salud y pensión son el 28 %; 86 sentencias ancla.
- Detalle en `cruce-croma-12dic.md`; los datos quedaron dentro de `taxonomia.json` (bloque `croma`) y `taxonomia_submaterias.csv`.

## 9. Requisitos habilitantes ("Antes de ir")

Detalle en `investigacion/requisitos-habilitantes-12dic.md`.

- **Fichas:** las 71 submaterias tienen ficha de requisito previo, constancia, documentos, plazo, causas de devolución, abogado, excepciones y norma. También hay 8 requisitos transversales.
- **Base:** documento de Ariel. Se le corrigieron 82 citas o afirmaciones y se le agregó lo que le faltaba.
- **Validación en dos capas antes de publicar:**
  1. Un verificador independiente por grupo, con Croma: 9 fichas bien, 59 corregidas, 3 retiradas y 22 errores graves resueltos.
  2. Una revisión automática de lenguaje, coherencia y campos vacíos: 0 errores.
- **Taxonomía:** se corrigieron 19 submaterias (conciliación, paso previo y notas), por ejemplo restitución de inmueble sin conciliar y querellas con conciliación obligatoria. El acierto con los 120 casos no cambió.

## 10. Códigos que se repiten entre tablas (para el backend)

Hay tres siglas que significan cosas distintas según la tabla. Siempre cruza un código junto con el campo donde aparece, nunca suelto.

| Sigla | Como rama (`id_rama`) | Como entidad (`*_puertas_codigos`) | En la matriz vieja (`materia_id`) |
|---|---|---|---|
| COM | Consumidor | Comisaría de familia | — |
| POL | Policía y convivencia | Policía Nacional | — |
| CON | Constitucional | — | Consumo |
| FAM, SPD | Familia, Servicios públicos | — | Familia, Servicios públicos (con otro alcance) |

- La puerta se decide con `taxonomia_submaterias.csv`: `primera_puerta_codigos`, `otras_puertas_codigos` y `si_no_hay_acuerdo`. No con `ruta`: 35 submaterias tienen ruta "nueva".
- `matriz_materias_entidades.csv` es la matriz anterior de 12 materias. Sirve de referencia, no para decidir la puerta.
- En `geo/`, SSO es la Superintendencia de Sociedades. En la taxonomía, SSO es la rama Salud y seguridad social.
- Código nuevo: COLP = Colpensiones o fondo privado de pensiones (primera puerta de SSO03). Tiene 152 sedes en `geo/base_entidades.csv`.
- Respaldo nuevo (Ley 2220 de 2022 arts. 11 a 13): PER (personería) y JCM (juez civil o promiscuo municipal) quedan en `otras_puertas_codigos` de FAM01, FAM02, CIV01, CIV02, CIV04, CIV05, LAB01, LAB03, LAB04 y LAB05. La app debe mostrarlos cuando el municipio no tiene la primera puerta.
