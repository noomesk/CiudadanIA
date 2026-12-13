# ENTIAPP · Paquete de situaciones, casos y reglas (13-dic-2026)

Todo lo que la app decide y muestra, en datos. Los programadores no escriben derecho: leen estos archivos.
Datos de diseño y prueba. No es asesoría legal: la app explica la vía, nunca califica los hechos.

## Qué hay

| Archivo | Qué es | Cantidad |
|---|---|---|
| `situaciones.json` | Situaciones normales (una por submateria de la taxonomía) y complejas (FX familia, CP competencias paralelas, TR territorio) | 148 (71 + 77), 289 variantes, 1.044 pasos |
| `reglas.json` | Excepciones transversales con `condicion` y `accion` en vocabulario cerrado | 222 |
| `casos.jsonl` | Banco de pruebas: relatos como habla la gente, con la respuesta esperada | 1.164 (597 normales + 565 complejos) |
| `indice_clasificador.json` | Lo que necesita el clasificador (id, nombre, frase, señales, "no confundir con", pregunta) | 148 |
| `entidades.json` | Cada puerta con `naturaleza`, `funciones`, `atribuciones` (vocabulario cerrado: decide, protege, concilia, investiga, recibe_denuncia, sanciona, vigila, orienta, acompaña, registra, presta_servicio, responde_reclamo, repara), `no_hace`, `temas` (situaciones donde la ley le da competencia), `palabras_clave`, `norma` comprobada y `fuente`; `transversal` en las que actúan en cualquier tema | 67 |
| `competencia.json` | Índice situación → entidades competentes (temas de la ficha + puertas que la situación ya usa) | 148 |
| `entidades_trabajo/resultado_*.json` | Fichas investigadas en fuente oficial, de donde sale lo anterior | 67 |
| `enfoques.json` | Enfoques diferenciales (MUJ, NNA, MAY, DIS, ETN, MIG, LGB, VCA) con su línea | 8 |
| `motor_entiapp.py` | Motor de referencia determinista (solo librería estándar) | |
| `probar_casos.py` | Corre los 1.164 casos contra el motor | |
| `test_paquete.py` | Pruebas para pytest | |
| `por_revisar.csv` | Casos donde el motor y la etiqueta no coinciden, con la diferencia | 252 |
| `DECISIONES.md` | Decisiones de contenido ya aplicadas | |
| `verificacion/` | Resultado de la verificación de normas en fuente oficial (cita corregida y fuente) | 130 citas |
| `esquemas/` | JSON Schema de situación y de regla | |
| `fuentes/` | Los archivos de trabajo por grupo, sus esquemas y el validador | |

## El flujo que implementa (3 pantallas)

1. **Asistente de voz.** La IA SOLO clasifica el relato en un `id_situacion` (usa `indice_clasificador.json`: hasta 3 candidatas con confianza). La persona confirma ("¿Es eso?"). Si la situación tiene `pregunta`, se hace UNA pregunta cerrada; siempre existe la opción `no_se`, que lleva a la variante más protectora.
2. **Tu situación.** Se muestra `explicacion` tal cual: `titulo` ("Lo que cuentas se relaciona con / se puede enmarcar en ..."), `texto`, `lo_que_puedes_solicitar` y la `norma`. Nunca la redacta la IA en el momento.
3. **Tus puertas.** Se muestran los `pasos` de la variante: `que_haces`, `por_que_aqui`, `para_que`, `norma`, `costo`, `abogado`, y el `checklist` (lleva / ten en cuenta / si no te resuelven). `tipo_ruta` dice cómo pintarlo:
   - `una`: una tarjeta grande.
   - `alternativas`: tarjeta grande + "También puedes" (pasos con `alternativa: true`).
   - `secuencia`: pasos numerados, solo el 1 resaltado; `vigilancia` va aparte (vigilan, no deciden).
   - `paralelo`: máximo 2 tarjetas grandes, protección primero.
   - `persona`: tarjeta verde "Habla con una persona" arriba.
   - `varios_temas`: pestañas, máximo 3 (`tambien_situaciones`).
   Si `urgencia` es verdadera, las `lineas` (123, 155, 141, 165, 106...) van ANTES de todo.

**Regla de normas:** al ciudadano solo se le muestra una norma con `norma_verificada: true`. Las demás se ocultan mientras no se comprueben en fuente oficial. Hoy están verificados los 1.044 pasos y las 67 fichas de entidad, cada uno con su fuente.

## Usar el motor

```python
from motor_entiapp import Motor
m = Motor.desde_carpeta("data/entiapp")
r = m.decidir("CP12", respuesta="no_se", relato="llevo tres meses incapacitada y nadie me paga")
r["explicacion"]; r["tipo_ruta"]; r["pasos"]; r["urgencia"]; r["lineas"]; r["checklist"]; r["reglas_aplicadas"]
```

Parámetros opcionales: `enfoques=["MUJ"]`, `municipio_sin=["ICBF"]` (lo da el directorio de sedes de `data/geo`), `hechos=["si_es_banco"]` (respuestas a preguntas extra que piden algunas reglas en `condicionales`).

Orden de decisión: situación → variante (por la respuesta; sin respuesta, la de `no_se`) → reglas que se cumplen (urgencia primero) → resultado. Una regla con `accion.situacion` cambia de situación (máximo 2 saltos). En situaciones complejas, si la persona ya respondió la pregunta, las reglas no reescriben la ruta: solo la complementan (urgencia, líneas, conciliación, remisión, agregar o quitar puertas).

### Cruce de funciones de las entidades

- `m.entidades_para("LAB01")` da las entidades competentes para una situación: sirve para identificar la puerta rápido o para validar lo que propone el clasificador.
- `m.competente("EMP", "LAB01")` dice si una entidad tiene funciones para esa situación.
- Una regla no puede poner de primera una entidad sin competencia para la situación (queda en `r["descartadas_por_competencia"]`), salvo las transversales (PER, DEF, CJU, AUT, POL, CJ, CC, COM, JCM, ALC).
- Los pasos que agrega una regla salen con el nombre, la primera función y la norma de la ficha de la entidad.
- En las pruebas, si la puerta esperada y la del motor son ambas competentes y la esperada también está en la ruta, cuenta como coincidencia por competencia.

### Vocabulario cerrado de las reglas

- `condicion`: `situacion`, `bloque`, `respuesta`, `respuesta_pregunta`, `senal_alguna`, `senal_ninguna`, `enfoque`, `municipio_sin`, `ruta_incluye`, `hechos_requeridos`.
- `accion`: `urgencia`, `lineas`, `situacion`, `variante`, `tipo_ruta`, `puerta_1`, `puerta_1_una_de`, `puertas_siguientes`, `agregar`, `agregar_al_inicio`, `agregar_antes_de`, `agregar_despues_de`, `quitar`, `reemplazar`, `conciliar`, `remitir_a_persona`, `preguntar`, `segun_situacion`, `segun_respuesta`, `condicionales` (`{hecho, entonces}`), y los informativos `avisos`, `restricciones`, `tambien_situaciones`.
- El texto original de cada regla queda en `si`, `entonces`, `condicion_original` y `accion_original`.

## Cómo encaja con la API actual (`apps/api`)

- `Extraction.submateria_id` puede recibir también los ids complejos (FX01, CP12, TR03). Añadir `respuesta` (valor de la opción) al estado de la conversación.
- `pipeline/route.py`: llamar a `Motor.decidir(...)` y mapear a `RouteDecision` (`primera_puerta` = paso 1, `otras_puertas` = resto, `conciliacion_previa` = `conciliar`, `normas` = normas verificadas, `remitir_a_persona` = `remitir_a_persona` + `remitir_si`).
- `pipeline/compose.py`: usar `explicacion` y los textos de los pasos en lugar de redactar con el LLM.
- `pipeline/clarify.py`: usar `situacion["pregunta"]` (una sola, con "No sé").
- `eval/`: `casos.jsonl` trae `expected_submateria`, `expected_entity` y `requires_conciliation`, compatibles con `eval/cases.jsonl`.

## Acierto actual del motor (python3 probar_casos.py)

| | Con las reglas que cita cada caso | Con reglas disparadas por el relato |
|---|---|---|
| Normales, caso completo | 90,5 % (puerta 1: 98,3 %) | 85,8 % |
| Complejas, caso completo | 77,0 % (puerta 1: 91,5 %) | 48,0 % |

"Caso completo" exige acertar a la vez situación, tipo de ruta, puerta 1, conciliación, remisión y urgencia. Las fallas reales están en `por_revisar.csv` (189 casos; las coincidencias por competencia ya no entran y los descartes por competencia van marcados); la mayoría de las complejas son puertas de acompañamiento (PER, DEF, CJU) y reglas que dependen de un hecho que la app aún no pregunta. El modo "relato" mide qué tan bien se disparan las señales: ahí el clasificador de la API debe ayudar.

## Convenciones que se decidieron aquí

- **Urgencia** = se muestra una línea antes de la ruta. Si la situación tiene `urgencia.aplica`, el caso es urgente (273 etiquetas ajustadas, lista en `ajustes_urgencia.json`).
- **Explicación conceptual e imparcial:** nunca "es delito", "es ilegal", "es grave", "te deben". Siempre "Lo que cuentas se puede enmarcar en ...".
- **Conciliación:** `si` = requisito antes de demandar; `no` = no se exige (puede ser opcional: lo dice el checklist); `no_aplica` = no es un tema conciliable.

## Volver a armar el paquete

Desde la carpeta de trabajo: `python3 fuentes/validar_normales.py g1` (g1..g4, complejas) y `python3 construir_paquete.py`.
