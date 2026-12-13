# Matriz extensa de casos para sacar reglas (ENTIAPP)

Objetivo: muchos relatos realistas, cada uno etiquetado con lo que la app debe hacer, para que el equipo derive y pruebe reglas deterministas. Son datos de prueba, no asesoría.

## casos_<bloque>.csv (UTF-8, comas), columnas en este orden

id_caso, id_situacion, variante, relato, municipio_mencionado, senales, pregunta_desempate, respuesta_supuesta, tipo_ruta, puerta_1, puertas_siguientes, conciliar, remitir_a_persona, urgencia, regla_id, por_que

- id_caso: id_situacion + letra: FX01a, FX01b...
- variante (una por fila; cubre varias por situación):
  tipico | jerga_regional | confuso_o_mal_escrito | ambiguo_necesita_pregunta | urgente | varios_temas | no_es_esta_situacion (parece pero cae en otra: decir cuál en por_que e id_situacion = la correcta) | enfoque_diferencial (mujer, niño, adulto mayor, discapacidad, indígena, afro, migrante, LGBTI, víctima) | municipio_sin_la_entidad | fuera_de_alcance (no es un problema que la app resuelva: remitir)
- relato: primera persona, como lo diría la gente por voz (se transcribe): coloquial, con errores, regionalismos de distintas regiones del país (costa, paisa, pastuso, llanero, santandereano, rolo, pacífico). 1 a 4 frases. Inventado, sin nombres reales ni datos personales reales.
- municipio_mencionado: el que dice el relato, o vacío.
- senales: 2 a 5 palabras o frases del relato que disparan la clasificación, separadas por " | ".
- pregunta_desempate / respuesta_supuesta: la pregunta cerrada que haría la app (vacío si no hace falta) y la respuesta que asumimos para etiquetar el resto de la fila.
- tipo_ruta: una | alternativas | secuencia | paralelo | persona | varios_temas.
- puerta_1: código de la entidad (catálogo de la taxonomía o los códigos nuevos de la tabla de situaciones complejas). puertas_siguientes: códigos separados por espacio, en orden.
- conciliar: si | no | no_aplica.
- remitir_a_persona: si | no. urgencia: si | no (si = mostrar 123/155/141 o la línea que toque antes de todo).
- regla_id: id de la regla de reglas_<bloque>.csv que decide esta fila (una o varias separadas por espacio).
- por_que: una frase con la razón.

Meta: 6 casos por situación como mínimo (8 en las de prioridad alta), con al menos 4 variantes distintas por situación.

## reglas_<bloque>.csv, columnas

regla_id, tipo, si, entonces, excepto, norma, situaciones, n_casos

- regla_id: prefijo del bloque + R + número: FX-R01.
- tipo: urgencia | desempate | orden_de_puertas | conciliacion | remitir | enfoque_diferencial | territorial | varios_temas
- si: condición verificable con lo que la app sabe (situación detectada, respuesta a la pregunta, señal del relato, municipio). Escrita para programar: "situacion in (FX02, FX03) y hijos_menores = si".
- entonces: la acción exacta (pregunta X, puerta_1 = Y, añadir Z, mostrar línea 155, remitir a CJU/DEF).
- excepto: cuándo no aplica.
- norma: la norma ya citada en la tabla de situaciones (no inventes artículos; si no hay, "criterio de diseño").
- situaciones: ids donde aplica. n_casos: cuántos casos del CSV la usan.

Reglas: español, comillas dobles rectas ("). Nunca calificar conductas (no "es ilegal", "es delito", "estafa"): solo la vía. No inventes normas; usa las de la tabla de situaciones y la taxonomía.
