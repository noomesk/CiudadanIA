# Inconsistencias de los casos complejos (para que Sharon decida)

Entrega del 12-dic-2026. Archivos: situaciones_complejas.json, casos_complejas.csv, reglas_complejas.csv (validar_normales.py complejas: OK). Datos de diseño y prueba, no asesoría legal.

## Cómo se revisó

Para cada caso se toma su variante (id_variante) y, si la respuesta lleva a otra situación (ir_a_situacion), también las variantes de esa situación. Luego se aplican las reglas que el caso cita en regla_id, leídas desde accion_json: situaciones a las que redirige, puerta_1, puertas añadidas o reemplazadas, tipo_ruta, conciliar, remitir_a_persona y urgencia. Si una regla es de varios_temas (agregar_ruta_de_otro_tema), se aceptan las puertas del otro tema.

Una etiqueta queda "explicada" si cada campo sale de esa variante o de esas reglas. Resultado: 506 casos explicados, 40 no explicados (abajo) y 19 que no se pueden revisar aquí porque su id_situacion es una situación normal (PEN02, FAM08, CIV04...).

No se cambió ninguna etiqueta. Cada fila dice qué campo no cuadra; la decisión es corregir la etiqueta, citar otra regla o ampliar la regla.

## Casos no explicados (40)

| id_caso | id_situacion | variante del caso | id_variante | regla_id | etiqueta (tipo · puerta_1 · siguientes · conciliar · remitir) | qué no cuadra |
|---|---|---|---|---|---|---|
| FX01a | FX01 | tipico | FX01_V1 | FX-R05 | alternativas · CJU · DEF NOT JFA · no_aplica · si | remitir_a_persona si sin variante ni regla que lo pida |
| FX03g | FX03 | enfoque_diferencial | FX03_V1 | FX-R07 FX-R32 | secuencia · CJU · NOT ICBF PER · no · no | puertas_siguientes con PER que no salen de la variante ni de las reglas citadas |
| FX09f | FX09 | varios_temas | FX09_V2 | FX-R13 | alternativas · NOT · CJU ORIP · no · si | puertas_siguientes con CJU que no salen de la variante ni de las reglas citadas; remitir_a_persona si sin variante ni regla que lo pida |
| FX12d | FX12 | ambiguo_necesita_pregunta | FX12_V1 | FX-R17 | varios_temas · CJU · CC · no_aplica · si | puertas_siguientes con CC que no salen de la variante ni de las reglas citadas |
| FX13f | FX13 | enfoque_diferencial | FX13_V1 | FX-R18 | una · CJU · UBPD UV JFA · no · si | puertas_siguientes con UBPD UV que no salen de la variante ni de las reglas citadas |
| FX15g | FX15 | enfoque_diferencial | FX15_V1 | FX-R20 | persona · ICBF · CJU · no_aplica · si | tipo_ruta persona (variante: alternativas); puertas_siguientes con CJU que no salen de la variante ni de las reglas citadas; conciliar no_aplica (variante: no) |
| FX22c | FX22 | urgente | FX22_V1 | FX-R02 FX-R31 | paralelo · COM · FIS PER · no · si | puertas_siguientes con PER que no salen de la variante ni de las reglas citadas |
| FX22e | FX22 | varios_temas | FX22_V1 | FX-R31 FX-R32 | varios_temas · NOT · CC CJU JFA · si · si | tipo_ruta varios_temas (variante: secuencia) |
| FX22f | FX22 | confuso_o_mal_escrito | FX22_V1 | FX-R31 | secuencia · CC · CJU JFA · si · si | remitir_a_persona si sin variante ni regla que lo pida |
| FX23d | FX23 | confuso_o_mal_escrito | FX23_V2 | FX-R32 | secuencia · NOT · CJU PER · no · no | puertas_siguientes con PER que no salen de la variante ni de las reglas citadas |
| FX24d | FX24 | urgente | FX24_V1 | FX-R03 | paralelo · ICBF · FIS COM · no · si | tipo_ruta paralelo (variante: alternativas); puertas_siguientes con FIS que no salen de la variante ni de las reglas citadas; conciliar no (variante: si); urgencia si sin regla de urgencia citada |
| FX24f | FX24 | enfoque_diferencial | FX24_V2 | FX-R34 FX-R40 | secuencia · ICBF · DEF CJU JFA · si · no | tipo_ruta secuencia (variante: alternativas); puertas_siguientes con CJU que no salen de la variante ni de las reglas citadas |
| CP03d | CP03 | confuso_o_mal_escrito | CP03_V2 | CP-R02 CP-R50 CP-R60 | paralelo · LIN · SAL ICBF FIS MED · no · si | puerta_1 LIN (variante empieza en ICBF) |
| CP09c | CP09 | ambiguo_necesita_pregunta | CP09_V2 | CP-R16 CP-R51 | paralelo · ITR · UGPP COLP SFC JLA · no · no | puertas_siguientes con SFC que no salen de la variante ni de las reglas citadas |
| CP10f | CP10 | tipico | CP10_V1 | CP-R17 CP-R45 CP-R60 | secuencia · ARL · JCI JLA · no · si | puerta_1 ARL (variante empieza en EPS) |
| CP11h | CP11 | urgente | CP11_V2 | CP-R07 CP-R14 CP-R71 | alternativas · SAL · LIN SNS JCM · no · si | puertas_siguientes con LIN que no salen de la variante ni de las reglas citadas |
| CP13e | CP13 | ambiguo_necesita_pregunta | CP13_V3 | CP-R19 CP-R61 | persona · CJU · ASE DEF · no · si | tipo_ruta persona (variante: paralelo) |
| TR04g | TR04 | municipio_sin_la_entidad | TR04_V1 | TR-R32 TR-R09 TR-R30 TR-R37 | persona · DEF · PRO ALC UV · no_aplica · si | puertas_siguientes con PRO que no salen de la variante ni de las reglas citadas |
| TR08f | CP10 | no_es_esta_situacion | CP10_V1 | TR-R35 | secuencia · EPS · ARL JCI JLA ITR · no · no | remitir_a_persona no, pero la variante remite |
| TR09e | TR09 | urgente | TR09_V2 | TR-R14 TR-R30 TR-R37 | secuencia · URT · FIS UNP JRT · no_aplica · si | puertas_siguientes con UNP que no salen de la variante ni de las reglas citadas |
| TR09f | TR09 | enfoque_diferencial | TR09_V2 | TR-R14 TR-R37 | secuencia · URT · JRT PER UV · no_aplica · si | puertas_siguientes con UV que no salen de la variante ni de las reglas citadas |
| TR10g | TR10 | fuera_de_alcance | TR10_V2 | TR-R15 | persona · ANT · PNN PER · no_aplica · si | tipo_ruta persona (variante: alternativas) |
| TR11e | TR11 | urgente | TR11_V1 | TR-R16 TR-R33 | paralelo · INS · FIS JCM · no · si | tipo_ruta paralelo (variante: alternativas); puertas_siguientes con FIS que no salen de la variante ni de las reglas citadas; remitir_a_persona si sin variante ni regla que lo pida |
| TR12c | TR12 | tipico | TR12_V1 | TR-R17 | secuencia · CJU · PER JCM · si · si | puerta_1 CJU (variante empieza en CC/CEQ) |
| TR13f | TR13 | enfoque_diferencial | TR13_V1 | TR-R20 TR-R24 | secuencia · AUT · PER · no_aplica · si | conciliar no_aplica (variante: no) |
| TR14f | TR14 | enfoque_diferencial | TR14_V2 | TR-R19 TR-R24 | alternativas · PER · INS ANT · no · si | puerta_1 PER (variante empieza en INS) |
| TR16h | CP01 | no_es_esta_situacion | CP01_V2 | TR-R35 TR-R33 | paralelo · COM · FIS POL · no · si | remitir_a_persona si sin variante ni regla que lo pida |
| TR19d | TR19 | confuso_o_mal_escrito | TR19_V2 | TR-R25 | varios_temas · DEF · MIG PER · no_aplica · si | puerta_1 DEF (variante empieza en IPS) |
| TR19f | TR19 | enfoque_diferencial | TR19_V3 | TR-R25 | varios_temas · SED · MIG DEF · no_aplica · si | remitir_a_persona si sin variante ni regla que lo pida |
| TR21e | TR21 | enfoque_diferencial | TR21_V1 | TR-R27 TR-R33 TR-R37 | paralelo · MIN · FIS DEF MIG · no · si | puertas_siguientes con DEF que no salen de la variante ni de las reglas citadas |
| TR22e | TR22 | urgente | TR22_V2 | TR-R01 TR-R28 | secuencia · POL · ALC GRD · no_aplica · si | remitir_a_persona si sin variante ni regla que lo pida |
| TR22f | TR22 | varios_temas | TR22_V2 | TR-R28 TR-R34 | varios_temas · ALC · GRD PER UV · no_aplica · si | remitir_a_persona si sin variante ni regla que lo pida |
| TR22g | TR22 | enfoque_diferencial | TR22_V3 | TR-R28 | secuencia · ALC · PER DEF · no_aplica · no | puertas_siguientes con DEF que no salen de la variante ni de las reglas citadas |
| TR24c | TR24 | tipico | TR24_V1 | TR-R31 TR-R37 | secuencia · JEP · DEF · no_aplica · si | tipo_ruta secuencia (variante: varios_temas) |
| TR25b | TR25 | jerga_regional | TR25_V1 | TR-R32 TR-R37 | persona · DEF · FIS PRO CJ · no_aplica · si | puertas_siguientes con PRO que no salen de la variante ni de las reglas citadas |
| TR25c | TR25 | tipico | TR25_V1 | TR-R30 TR-R32 TR-R37 | persona · PER · JCM ICBF · si · si | puertas_siguientes con ICBF que no salen de la variante ni de las reglas citadas; conciliar si (variante: no_aplica) |
| TR25d | TR25 | urgente | TR25_V1 | TR-R32 TR-R16 TR-R37 | persona · PER · INS · no · si | conciliar no (variante: no_aplica) |
| TR25e | TR25 | confuso_o_mal_escrito | TR25_V1 | TR-R32 TR-R37 | persona · FIS · PER POL · no_aplica · si | puerta_1 FIS (variante empieza en PER); puertas_siguientes con POL que no salen de la variante ni de las reglas citadas |
| TR25f | TR25 | enfoque_diferencial | TR25_V1 | TR-R04 TR-R03 TR-R32 TR-R37 | persona · IPS · FIS COM PER · no · si | conciliar no (variante: no_aplica) |
| TR25g | TR25 | municipio_sin_la_entidad | TR25_V1 | TR-R32 TR-R37 | persona · PER · JCM ICBF · si · si | puertas_siguientes con ICBF que no salen de la variante ni de las reglas citadas; conciliar si (variante: no_aplica) |

Resumen por campo: puertas_siguientes 21, remitir_a_persona 9, tipo_ruta 8, conciliar 7, puerta_1 6, urgencia 1.

Patrones que se repiten:

- Puertas de acompañamiento (PER, DEF, CJU) añadidas sin citar la regla que las suma (FX-R33, FX-R43, FX-R44, CP-R61, TR-R07). Basta con añadir la regla a regla_id.
- remitir_a_persona = si sin regla que lo pida (FX01a, FX09f, FX22f, TR19f, TR22e, TR22f, TR16h, TR11e): falta citar una regla de remitir o la etiqueta debe ser "no".
- TR25: las puertas que reemplazan a la que falta (ICBF, PRO, FIS, POL) y conciliar = si/no no salen de TR-R32 tal como está escrita; o se amplía TR-R32 o se cita la regla del tema (FX-R34, CP-R53, TR-R03).
- Cambios de tipo_ruta (persona, paralelo, secuencia) que ninguna regla citada fija: CP13e, TR10g, TR24c, FX15g, FX22e, FX24d, FX24f, TR11e.
- FX24d: etiqueta de violencia (paralelo, conciliar no, urgencia si) que solo cita FX-R03; le falta FX-R02.

## Casos que no se pudieron revisar (19)

Son no_es_esta_situacion cuyo id_situacion es una situación normal; se revisan con los JSON normales. id_variante va vacío.

CP01e → PEN02, CP02e → FAM08, CP03e → PEN03, CP04g → PEN02, CP06e → FAM01, CP08c → CIV04, CP13d → CIV05, CP14d → CIV04, CP15d → COM01, CP16c → COM04, CP17e → CIV02, CP19d → SPD02, CP20c → CIV08, CP20d → CIV01, CP21b → POL01, CP22e → CIV05, CP23e → POL02, CP24f → COM03, CP26b → ADM02

## Cambios que sí se hicieron (para que se revisen)

- FX05: título ajustado a la fórmula del contrato (original: "Los hechos que describes se pueden enmarcar en la violencia intrafamiliar.")
- CP10c: relato con palabra prohibida por el validador: 'fue culpa mía' -> 'fue descuido mío'
- CP22d: relato con palabra prohibida por el validador: 'dice que no es culpa de él' -> 'dice que él no tiene nada que ver'
- Estos dos relatos tenían una palabra que el validador prohíbe ("culpa"). Para dejar el validador en OK sin tocarlo se cambió solo esa expresión; el resto del relato y todas las etiquetas quedan iguales.

## Respuestas que no corresponden a la pregunta elegida (48)

La tabla trae a veces dos preguntas; la situación usa una sola. Estos casos respondieron otra pregunta (o la de su situación de origen, en los no_es_esta_situacion), así que respuesta queda vacía e id_variante se eligió por la ruta etiquetada. No es un error de etiqueta, pero conviene que el banco de pruebas use respuestas de la pregunta final.

FX02b ("no, todos mayores"), FX03a ("sí, una niña"), FX03c ("sí, uno de diez años"), FX03g ("sí, con intérprete"), FX07b ("vivir aparte con efectos legales"), FX08c ("solo separar los bienes y él no acepta"), FX08g ("me cobra el banco"), FX08h ("solo repartir los bienes"), FX09d ("en notaría"), FX11d ("un juez"), FX12e ("menos de 1 año"), FX14a ("sí, en el exterior"), FX16i ("sí"), FX19a ("sí"), FX19b ("sí"), FX19c ("sí"), FX19e ("sí"), FX20d ("sí"), FX21f ("sí, con ayuda"), FX22e ("sí, con ayuda"), FX25a ("no"), FX25b ("no"), FX25c ("no"), FX25f ("no"), FX25g ("no"), FX25h ("sí"), CP01d ("Sí, llevamos dos años y vivimos juntos a ratos"), CP02a ("No"), CP04a ("No"), CP04d ("No"), CP06e ("Con mi pareja, no trabajo"), CP08e ("No"), CP08i ("Hace casi cuatro años"), CP11g ("Unos 60 días"), CP12e ("Sí"), CP13d ("Solo daños"), CP13e ("Yo iba manejando"), CP14a ("No, solo por WhatsApp"), CP14d ("Una persona particular"), CP15d ("Fue una compra que no llegó"), CP16c ("Sí, era mía"), CP19c ("El cobro, la empresa revisó y no hay fuga"), CP19d ("El servicio falla"), CP22e ("Un daño"), CP23e ("Por el lote"), TR19d ("Salud, no urgente"), TR19g ("Sí"), TR19h ("Protección por la violencia")

