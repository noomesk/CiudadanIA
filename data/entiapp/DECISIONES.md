# Decisiones de contenido tomadas en el paquete (13-dic-2026)

El paquete está cerrado: estas decisiones ya están aplicadas en los datos. Si alguien del equipo quiere cambiar una, se edita la fuente en `fuentes/` y se vuelve a correr `construir_paquete.py`.

## Rutas
1. Remitir a una persona siempre que la ruta termine en demanda ante un juez.
2. Prioridad a las personas mayores en todos los temas de familia.
3. Niñas, niños y adolescentes heridos, en violencia o con documentos retenidos: ICBF y Línea 141.
4. Urgencia = la app muestra una línea (155, 123, 141, 165, 106) antes de la ruta. En violencia intrafamiliar se muestra la 155 aunque no haya peligro en ese momento.
5. Conciliación "no" en laboral significa "no es requisito"; si es opcional, lo dice el checklist.
6. Incapacidades (SSO04): primera puerta el empleador o la EPS; la Supersalud queda como vigilancia, porque no decide el pago.
7. Servicios públicos (SPD01 a SPD03): primero el reclamo a la empresa (Ley 142 de 1994 art. 152 y siguientes); la Superservicios después.
8. Garantía (COM01): primero el reclamo directo al vendedor, luego la SIC.
9. Agresión física en el trabajo (LAB02): ruta penal de lesiones (PEN02), no la de violencia sexual.
10. Desaparición (VIC03): una pregunta separa la desaparición en el conflicto armado (Unidad de Búsqueda) de las demás (Fiscalía).
11. Renta Ciudadana y Colombia Mayor (ADM07): Prosperidad Social, no la alcaldía.
12. Violencia intrafamiliar en territorio indígena (TR16): primero la autoridad indígena (Ley 1257 de 2008 art. 16; Constitución art. 246); la comisaría queda como alternativa.
13. Cuota de alimentos ya fijada (FAM01): se cobra sin volver a conciliar.
14. Divorcio sin acuerdo: se intenta la conciliación antes del juez, salvo violencia, domicilio desconocido o medidas cautelares (Ley 2220 de 2022 arts. 67 y 69).

## Códigos de entidad
- Sin código propio, se usan los más cercanos: Supersociedades (EMP, BAN o CRI según el caso), comité escolar de convivencia (CCV).
- En complejas, "JPAZ" es la Jurisdicción Especial para la Paz; "JEP" en la taxonomía es el Juzgado de ejecución de penas.

## Textos
- La app nunca califica los hechos: PEN01 describe la conducta ("provecho por medio de engaño") sin nombrarla como delito.
- Dos relatos de prueba cambiaron "culpa" por otra palabra (CP10c, CP22d).

## Normas
Solo se muestran al ciudadano las normas con `norma_verificada: true`, comprobadas en fuente oficial (Función Pública, SUIN-Juriscol, SUIT). La fuente queda en `norma_fuente`. Resultado del 13-dic: los 1.044 pasos quedan verificados; 31 citas se corrigieron (por ejemplo, consultorios jurídicos pasan a la Ley 2113 de 2021).

- Baldíos (TR10_V1 y V2): se quita el paso de la alcaldía que "reunía certificados de la explotación", porque ninguna norma le asigna esa función (los baldíos los titula la Agencia Nacional de Tierras). La personería queda como paso de orientación: Ley 136 de 1994 art. 178 num. 15 (sustituido por la Ley 1551 de 2012 art. 38). Los casos TR10 dejan de esperar la alcaldía.
- División por escritura pública (CIV06_V2): Decreto 960 de 1970 arts. 3 num. 1 y 12.
- CP03 se llama "Violencia sexual contra niñas y niños" (antes "Violencia en la familia"), porque la Ley 1719 de 2014 solo aplica a violencia sexual; los pasos de salud citan su art. 23.
- Trata (TR21): Migración Colombia cita la Ley 985 de 2005 arts. 7 y 14 y la Ley 2136 de 2021.
- Acoso sexual laboral (CP05): la Ley 2365 de 2024 es la norma correcta.

## Funciones de las entidades

Las 67 entidades tienen ficha con funciones, atribuciones, lo que no hacen, temas de competencia, palabras clave y norma, todo comprobado en fuente oficial (Función Pública, SIDN, Secretaría del Senado). Decisiones:
- Cuando la ficha general no le encuentra competencia a una entidad en una situación, pero el paso de la ruta cita un artículo comprobado que se la da, prevalece el paso (`competencia_por_paso`). Ejemplos: centros de conciliación en lo laboral (Ley 2220 de 2022 art. 67 par. 1), centros y notarías en insolvencia (CGP arts. 531 a 533), comisaría en matoneo con violencia en la familia (Ley 1620 de 2013 art. 31).
- Diez entidades son transversales (personería, Defensoría, consultorio jurídico, autoridad étnica, Policía, conciliadores en equidad y en derecho, comisaría, juez municipal y alcaldía): las reglas de urgencia, enfoque o falta de recursos las ponen en cualquier tema.
- Pendientes de código: MED y MLG son la misma entidad (Medicina Legal); EMP junta empresa de servicios, vendedor y empleador; JEP es el juzgado de ejecución de penas (no la Jurisdicción Especial para la Paz, que es JPAZ); CCV junta tres comités distintos.

## Regla de alcance (13-dic, Kevin)

Las preguntas, casos u opciones que no tienen un conflicto ni un derecho en juego no hacen parte del reto y no reciben ruta (`alcance.json`, `Motor.alcance`).
- Revisión de las 149 situaciones y los 1.173 casos con este criterio: todas tienen un conflicto o un derecho en juego. El único caso que no cumplía (COM06-08, "¿cómo registro mi marca?") pasó a `casos_fuera_de_alcance`, y en su lugar quedó un cobro a un cliente en el exterior.
- Registrar una marca o una patente (SIC, SUIT T574 y T591), inscribir una obra o un software (Derecho de Autor, SUIT T88) y crear una empresa (cámara de comercio) son trámites: la app lo dice y da el enlace oficial, sin conciliación ni pasos de cobro.
- Nueva situación COM07 "Uso de tu marca, invento u obra sin permiso" (conflicto): SIC (Ley 1564 de 2012 art. 24 num. 3 lit. a) o Derecho de Autor (lit. b) como juez, consultorio jurídico como alternativa, conciliación previa salvo medidas cautelares (Ley 2220 de 2022 arts. 67 par. 3 y 68). Regla N-COM-R08 lleva de Negocio propio a COM07 cuando alguien usa la marca sin permiso; N-COM-R09 devuelve a Negocio propio si la disputa es entre socios.
- Nueva entidad DNDA (Dirección Nacional de Derecho de Autor), con ficha de funciones (Decreto 4835 de 2008 art. 1 num. 10).
- La fila propuesta para la taxonomía de `apps/api` está en `PROPUESTA_TAXONOMIA_COM07.md`.

## Reducción de casos por revisar (13-dic): 189 → 158

Análisis por tipo de falla de los 189 casos. Tres causas y lo que se hizo:
1. **Reglas que se disparaban sin el dato.** Las condiciones sobre datos del caso (estado_vinculo, hijos_menores, plazo_vencido...) se cumplían con cualquier respuesta "sí". Ahora solo se cumplen si el dato llega en `hechos` como "clave=valor". Complejas en modo relato: 48,0 % → 58,4 %, sin cambio en el modo oráculo.
2. **Remisión, conciliación y tipo de ruta desalineados con la etiqueta.** Se probó cada regla y cada variante por separado y solo se aceptó el ajuste cuando todos los casos que la citan esperan el mismo valor, sube el número de casos completos y no empeora ningún campo de ningún caso (`ajustes_alineacion.json`, 22 reglas y 5 variantes). Ejemplos: los reclamos ante superintendencias y servicios públicos no exigen acompañamiento de una persona (CP-R52, CP19_V2); peligro inmediato, violencia, trata o reclutamiento sí (TR-R01, TR-R33); reportes en centrales de riesgo, derechos de petición y cobro coactivo no van a conciliación (CP-R24, CP-R32, CP-R34). En violencia en la familia (CP01_V1) se mantiene la remisión aunque algunas etiquetas digan lo contrario.
3. **Reconocer otras formas de las palabras** ("me amenazó" por "amenaza"): se probó y no mejoró, así que no se integró.

Lo que queda en `por_revisar.csv` (158) son desacuerdos de puerta 1 entre entidades igual de competentes, casos que dependen de un dato que la app aún no pregunta y etiquetas que el equipo de Derecho debe decidir.
