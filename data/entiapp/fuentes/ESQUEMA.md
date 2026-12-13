# Esquema común de la tabla de situaciones complejas (ENTIAPP)

Un CSV por investigador, UTF-8, separado por comas, con estas columnas en este orden:

id_situacion, grupo, frase_ciudadana, relato_ejemplo, por_que_es_compleja, tipo_ruta, pregunta_desempate, pasos, conciliar, conciliar_por_que, plazos, quien_no_es_competente, remitir_a_persona_si, norma, norma_fuente, evidencia, evidencia_fuente, submateria_actual, falta_en_taxonomia, prioridad

- id_situacion: prefijo del investigador (FX = familia, CP = competencias paralelas, TR = territorio) + número: FX01, CP01, TR01.
- frase_ciudadana: primera persona, como habla la gente, máximo 15 palabras. Ej.: "Vivimos juntos 8 años sin casarnos y nos vamos a separar".
- relato_ejemplo: 2 o 3 frases realistas, inventadas pero basadas en patrones de los reportes. Sin nombres reales.
- tipo_ruta: una | alternativas | secuencia | paralelo | persona | varios_temas.
- pregunta_desempate: la pregunta cerrada (sí/no o 2-3 opciones) que define la ruta, con a qué rama lleva cada respuesta. Ej.: "¿Están casados por notaría o iglesia? Sí → FX01; No → FX03".
- pasos: lista ordenada separada por " | ", cada paso "orden. Entidad (CÓDIGO) — qué hace allí — cuándo". Códigos del catálogo de la taxonomía: COM, ICBF, INS, PER, CJ, CC, CEQ, CJU, NOT, JFA, JCM, JLA, ITR, FIS, DEF, PRO, SIC, SFC, SSP, SNS, POL, ALC, TTO, SIS, SSM, REG, UV, URT, ANT, UBPD, UNP, JCI, MIG, CAR, AUT, JAD, JEP, CCV, SED, COLP. Si hace falta una entidad que no está, usa un código nuevo de 3-4 letras y explícalo en falta_en_taxonomia.
- conciliar: si | no | no_aplica (nunca "depende": si depende, pártelo en dos situaciones o resuélvelo con la pregunta_desempate).
- norma: artículos concretos. norma_fuente: id de Croma (SIDN Nxxxx o Función Pública id) o "verificar" si no la leíste.
- evidencia: cifra o hallazgo del reporte de una entidad que muestra que la situación es frecuente o grave. evidencia_fuente: entidad, nombre del reporte, año y URL.
- submateria_actual: id de taxonomia_submaterias.csv donde cae hoy (o "ninguna").
- prioridad: alta | media | baja (por frecuencia y por riesgo de mandar a la persona a la puerta equivocada).

Reglas: español, comillas dobles rectas ("). Nunca calificar conductas (no "es ilegal", "es delito", "estafa"): solo la vía y la autoridad que lo revisa. No datos de personas reales.
