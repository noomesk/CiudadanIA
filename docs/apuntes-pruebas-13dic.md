# Apuntes para desarrolladores · pruebas del 13-dic-2026

Se hicieron cuatro pruebas sobre la app desplegada (`enti-app.vercel.app` y `ciudadania-api.vercel.app`, contrato 1.8.0):

- 46 casos etiquetados;
- 57 casos difíciles;
- un recorrido completo del front en celular y escritorio;
- una revisión del código.

Lo que tocaba a datos, reglas, el motor de EntiApp y su puente ya quedó corregido en este cambio (ver "Ya corregido"). Lo que sigue es del desarrollo de la app: cada punto dice el archivo, el fallo y el arreglo sugerido.

## 0. Antes de grabar el video

1. **Volver a desplegar la API desde `main`.**
   - Hoy `/health` dice `rules_version = d2e6c2bfd1bc`, un hash que no está en ningún commit. Producción corre reglas que no son las del repo.
   - Después del despliegue, comprobar que `curl -s https://ciudadania-api.vercel.app/health | grep rules_version` da el hash nuevo y que `session.version` es `1.9.1`.
   - Sin este paso no llega nada de lo corregido: triage, regla de alcance, puente y textos.
2. **Pantalla para `FUERA_DE_ALCANCE` (front).**
   - Hoy la tarjeta "Tu primera puerta" sale vacía, con la frase rota "la ruta indicada es acudir a .". El chat dice "No encontré una ruta clara", que contradice a la API.
   - Si `card.alcance` existe, no hay que ir a Situación ni a Puertas. Se muestra `alcance.mensaje` y, si hay `alcance.tramite`, un botón grande "Ir al trámite oficial" (`tramite.url`, en pestaña nueva) con `tramite.entidad` y `tramite.nombre`. Se ocultan certeza, sede y municipio.
   - Desde 1.9.1, todo `FUERA_DE_ALCANCE` trae `alcance`.
   - Archivos: `chat/AsistenteScreen.tsx` (rama `FUERA_DE_ALCANCE`), `chat/SituacionScreen.tsx`, `chat/PuertasScreen.tsx` y `chat/ruta.tsx` (`PorQue`).
3. **Emergencia con su propia cara (front).**
   - Con `triggered: true` hoy sale la misma franja que sin peligro ("¿Estás en peligro ahora?"). Además el 155 aparece antes que el 123 y, en texto, no dice "llama ya".
   - Arreglo: título "Llama ya al 123", con el botón del 123 grande y primero si `reasons` incluye `riesgo_vida`, y debajo las demás líneas. Quitar "la ruta que más se parece a tu caso" en emergencia.
   - Archivos: `chat/ruta.tsx` (`UrgenciaBanner`), `chat/AsistenteScreen.tsx` (rama `isEmergencia`) y `chat/PuertasScreen.tsx`.
4. **Ocultar rutas internas (front).**
   - Hoy se ven "Validación: verificada (taxonomia.json)" y "Dato de: data/geo/salida/matriz_puntos (id …)".
   - Hay que cambiarlos por "Ruta revisada por el equipo de Derecho" y "Dato de LegalApp (MinJusticia). Confírmalo antes de ir".
   - Archivo: `chat/ruta.tsx` (líneas ~159 y ~260).
5. **Tiempo límite del turno completo (API).**
   - En las pruebas, dos conexiones quedaron abiertas de 19 a 20 minutos sin `done` ni `error`, y no se pudo reproducir.
   - Arreglo: envolver el `run()` en `asyncio.timeout(...)` dentro de `run_safe` (`pipeline/orchestrator.py:189`) y, al vencer, mandar `error` + `done`. Configurar `maxDuration` en Vercel.
   - En el front: abortar a los 45–60 s sin `done` y ofrecer el modo guiado.
6. **Casos seguros para el video** (aun sin el despliegue): despido sin pago, cuota de alimentos con el municipio elegido antes, y violencia en la familia sin peligro (aviso con las líneas y la ruta).
   - Marca, emergencia y divorcio sin acuerdo se ven bien solo después de los puntos 1 a 3.

## 1. API (prototipo final)

| # | Qué falla | Dónde | Arreglo |
|---|---|---|---|
| A1 | `verify_sentence` deja pasar teléfonos con puntos ("300.123.4567"), enlaces inventados, líneas cortas que no están en la tarjeta ("línea 122"), normas sin año ("Ley 2220 art. 69") y artículos de códigos. `SHORT_LINE_RE` está definido y nunca se usa | `pipeline/verify_log.py:17-27` | Aceptar puntos en `PHONE_RE`. Agregar `URL_RE` y comparar contra la tarjeta. Exigir que las líneas cortas estén en `emergencia.lineas`. Reconocer "ley N" sin año y "art. N" (en `D_codigo.md` C3 está el cambio exacto, probado en copia) |
| A2 | `FORBIDDEN_RE` es angosto: no bloquea "muy grave", "delito" suelto, "tiene razón", "le deben", "es culpable", "lo seguro es" | `pipeline/verify_log.py:20` | Agregar la lista de producto con límites de palabra y excepciones ("garantía legal", "Medicina Legal", "lugar seguro", "seguro de vida") |
| A3 | La redacción no recibe las respuestas a la pregunta de aclaración: el texto dice "su relato es corto…" aunque la persona ya contó la gotera o el depósito | `pipeline/orchestrator.py:362` (`compose.run(deps.llm, card, relato, …)`) | Pasar `relato + " Respuestas: " + "; ".join(inp.answers)`. El motor de EntiApp ya recibe las respuestas |
| A4 | El texto se corta en abreviaturas y queda un pedazo suelto ("69 nums. 7 y 8).") | `pipeline/orchestrator.py:38` (`_SENTENCE_END`) y `api/explicar.py` (`_FRASE`) | No cortar después de `art.`, `arts.`, `núm.`, `nums.`, `No.`, `inc.`, `par.`, `Cra.`; descartar trozos que empiezan en minúscula o con número cuando la frase anterior se descartó |
| A5 | Si Anthropic se cae, el turno termina en error aunque existe el clasificador local | `pipeline/orchestrator.py` (except de la extracción) | Usar `MockLLM` como respaldo con certeza máxima `media` (cambio exacto en `D_codigo.md` C4) y actualizar `tests/test_api.py` (`test_ws_llm_failure_offers_guided_mode`) |
| A6 | Una tarjeta EMERGENCIA borra el otro tema del relato ("me despidieron estando embarazada y mi pareja me pega") | `pipeline/triage.py` y `emergency_card` | Que la tarjeta EMERGENCIA liste los otros temas detectados ("Cuando estés a salvo, también podemos ver: despido") |
| A7 | La anonimización de los turnos guardados no quita direcciones ("Calle 45 Sur # 12-34") ni nombres en minúscula o de terceros ("mi exesposo Jorge Ramírez") | `observability/anonymize.py:13-23` | Agregar el patrón de dirección y el de "me llamo / mi nombre es" sin exigir mayúscula; en `scrub_keeping`, comparar contra el conjunto de números de la tarjeta, no contra la cadena pegada |
| A8 | `/v1/explicar` confía en la tarjeta que manda el navegador; `RouteCard` no limita el tamaño de sus textos; CORS `*` | `api/explicar.py:40,88,92` | Rechazar tarjetas de más de 30 KB; después de la demo, firmar la tarjeta (HMAC con `session_token`) o guardarla en Redis por sesión; cerrar `ALLOWED_ORIGINS` después de grabar |
| A9 | `conciliacion_previa` trae valores fuera del contrato ("no se concilia" y una frase entera de la regla `titulo_ejecutivo`) | `rules/*.yaml` (`set_conciliation`) y `engine.py` | Normalizar a los 4 valores del contrato |
| A10 | La certeza no es confiable: con "alta", tema y puerta aciertan juntos en 4 de 8 casos | `rules/engine.py` (`_certainty_from_confidence`) | Bajar a "media" cuando la puerta 1 de la tarjeta no coincide con `ruta_entiapp.puerta_1` |
| A11 | El clasificador marca `FUERA_DE_ALCANCE` casos que sí tienen ruta ("anular el matrimonio por la iglesia", situación FX06) y confunde desplazamiento con AGR01, cuidandero de finca, repartir la casa tras el divorcio | `data/prompt_clasificador.md` | Desempates: desplazamiento a VIC01; repartir bienes tras el divorcio a FAM04; anular el matrimonio religioso a FAM04 (el motor tiene FX06) |
| A12 | Las 25 reglas YAML están "pendiente validar con abogado" y se aplican en producción (11 cambian la puerta, 5 la conciliación, 4 remiten) | `rules/engine.py:228` | Decirlo en el README o el video; después, aplicar solo `validated: true` o validar las 12 que cambian puerta o conciliación |
| A13 | En cada arranque en frío se gasta una búsqueda real en Croma y una llamada a Jev | `main.py:35` (`checks.run_all`) | En el arranque, revisar solo Anthropic, Redis y Postgres |
| A14 | `answers` sin `max_length` por ítem | `schemas/models.py:40`, `schemas/ws.py:32` | `list[Annotated[str, Field(max_length=500)]]` |

## 2. Front (prototipo final)

| # | Qué falla | Dónde | Arreglo |
|---|---|---|---|
| F1 | `ruta_entiapp` llega en todas las tarjetas y no se pinta (pasos con "qué haces / por qué aquí / para qué", costo, checklist). `tipoRuta()` busca `card.tipo_ruta` en la raíz y deduce mal: en arriendo muestra "Tu puerta y otra opción" cuando la ruta es una secuencia | `chat/ruta.tsx` (`tipoRuta`, líneas 17-24), `chat/PuertasScreen.tsx` | `const tipo = card.tipo_ruta ?? card.ruta_entiapp?.tipo_ruta ?? deducir(card)`. Pintar `ruta_entiapp.pasos` numerados con el sello "Gratis" si `costo === "gratis"`. Desde 1.9.1 la puerta 1 de la tarjeta y la del motor coinciden cuando hay `puente_desde` |
| F2 | `remitir_a_persona` cambia el título a "Habla con una persona" y deja la Comisaría bajo el pliegue aunque la certeza sea alta | `chat/PuertasScreen.tsx` | Con certeza alta, mostrar la remisión como recuadro debajo de la primera puerta |
| F3 | El municipio que la persona escribe ("en Medellín") no se usa y se le vuelve a preguntar | `hooks/useOrientation.ts`, `components/LocationSheet.tsx` | Buscar en el relato los nombres de `mocks/municipios.json` y, si hay una sola coincidencia, ofrecer el chip "¿Estás en Medellín?" o mandar el `codigo_dane` |
| F4 | La pregunta de aclaración sale sin botones de opción: `options()` parte la frase en más de 4 trozos y devuelve `[]` | `chat/AsistenteScreen.tsx:28-33` | Partir por `, ` y ` o `, permitir hasta 6 opciones y quitar "por un/una" |
| F5 | Si la red se cae después de la `route_card`, se descarta una ruta lista | `api/sse.ts`, `hooks/useOrientation.ts` | Con la tarjeta ya recibida, tratar el corte como fin del turno y avisar que la explicación quedó incompleta |
| F6 | "Fundamento legal" muestra notas internas ("No está en Función Pública") con el sello "Resumen verificado por el equipo de Derecho" | `components/NormaDesplegable.tsx:36-50` | Mostrar el resumen solo si `vigente` es "sí" o "modificada" |
| F7 | Bajo "Sí, hay que conciliar" aparece un texto que empieza por "Depende…" | `chat/ruta.tsx` (bloque de conciliación) | Con `requisito`, plegar `requisito_previo` como "Excepciones" |
| F8 | "solicitar: solicitar…" repetido; nombres en minúscula en "¿Por qué esta puerta?" | `chat/ruta.tsx:137` | No anteponer la etiqueta y no usar `toLowerCase()` en `d.nombre` |
| F9 | Letra grande desborda el encabezado en celular; la barra inferior tapa la nota "Orienta, no reemplaza a un abogado" | `components/Header.tsx`, `screens/HomeScreen.tsx`, `components/BottomNav.tsx` | En a11y y menos de 420 px, solo el ícono de ubicación; `padding-bottom` igual a la barra |
| F10 | En modo guiado se vuelve a preguntar "¿Es eso?" y se manda un ejemplo como relato | `screens/GuidedScreen.tsx` (`onPick`) | Ejemplos como botones y saltar la confirmación |
| F11 | Enlaces de 20 px de alto (llamar a los centros, cómo llegar); "Escape" no cierra "Más opciones"; el chat sin `h1`; caja de municipio sin `label` | `chat/ruta.tsx`, `components/ui.tsx` (`Sheet`) | `min-h-11`; cerrar con Escape y devolver el foco; `h1` oculto y `aria-label` |
| F12 | Palabras vetadas en textos fijos del front: "estafa", "delitos informáticos", "es grave" en los temas de Penal; "No estoy del todo seguro de la ruta" | `mocks/taxonomia-guiada.json`, `screens/HomeScreen.tsx`, `chat/AsistenteScreen.tsx:151` | Usar los nombres nuevos de la taxonomía ("Robo o engaño para quitarte dinero", "Fraudes por internet y suplantación") y "Puede que la ruta sea otra: confírmala gratis en…" |
| F13 | Archivos de trabajo públicos: `public/entiapp_redise_o_est_tica_mastra_dark_web_m_vil_y_design_system.tsx` responde 200 | `apps/web/public/` | Sacarlos de `public/` |
| F14 | (Corregido en la API: tuteo y sin suponer género.) Revisar textos fijos del front que digan "usted" | front | Un solo trato: tú |

## 3. Decisiones para el equipo de Derecho

- **Violencia habitual sin peligro en curso.** "Me pega cuando toma" hoy corta como EMERGENCIA (regla del 13-dic, §12.1 B). El costo: en "me despidieron estando embarazada y mi pareja me pega cuando toma" el despido desaparece. Opciones:
  - pasar "me pega / me golpea / me maltrata" a líneas sin corte (ruta + 155);
  - mantenerlo y que la tarjeta EMERGENCIA liste el otro tema (A6).

  No se cambió.
- **Violación reciente con agresor desconocido.** Hoy la puerta es la Comisaría de familia. Lo pertinente sería Fiscalía/CAIVAS y urgencias de salud.
- **Las 25 reglas YAML sin validar** (A12) y las 46 submaterias con `verificar_con_abogada = sí`.
- **Textos reescritos sin palabras vetadas** en `taxonomia.json`: FAM04, FAM08, SSO03, COM05, PEN01, PEN02, PEN03, PEN05, PEN07, POL05, POL06, ADM05 y VIC04 (ver el diff). PEN02 cambió "lesiones graves" por "lesiones con más de 60 días de incapacidad o con secuelas". Hay que confirmar que el sentido jurídico quedó igual.

## Ya corregido en este cambio (contrato 1.9.1)

- **Puente con datos del caso.** Si los datos del caso disparan una regla de familia (`ruta_entiapp.puente_desde`):
  - la tarjeta toma las puertas, la conciliación y la remisión del motor (`pipeline/entiapp.py`, `aplicar_puente`);
  - ejemplo: divorcio sin acuerdo pasa de la Notaría al Centro de conciliación, con conciliación como requisito.

  Además, la redacción y `/v1/explicar` ya no reciben `ruta_entiapp` (`llm/client.py:73` y `:220`), así que lo que se ve y lo que se lee dicen lo mismo.
- **Más señales para datos de familia** (`data/entiapp/hechos_api.json`):
  - el otro vive en el exterior;
  - "no quiere el divorcio";
  - "cada quien coge por su lado";
  - frenar una venta;
  - y `quiere=desconocido` cuando se sabe el vínculo pero no lo que la persona quiere.

  En el banco, 21 entradas mejoran y ninguna empeora.
- **Regla de alcance** (`data/entiapp/alcance.json`, `motor_entiapp.py`):
  - compara desde el inicio de palabra;
  - ya no manda una herencia ("que quede a mi nombre la casa") a la DNDA;
  - con socio, "me robó", "a su nombre", "murió" o "rechazó" sigue en alcance;
  - "constituir una SAS" sale como trámite de la Cámara de Comercio;
  - "no me alcanza la plata" ya no cuenta como conflicto.

  Resultado: 19 de 19 casos de alcance bien separados, y ninguno de los 1.173 casos del banco queda fuera por error.
- **Todo `FUERA_DE_ALCANCE` trae `alcance`**, también cuando lo decide el clasificador (`motivo` = `sin_conflicto`).
- **Triage** (`rules/triage.yaml`):
  - corta la agresión en curso ("le está pegando al niño… sangrando", "rompiendo la puerta", "estoy escondida", "nos está sacando a la fuerza con mis tres niños");
  - ya no corta "tengo 15 años trabajando" ni "me pegó una infección";
  - nombrar a un grupo armado sin amenaza actual da ruta + línea 165 sin corte;
  - FAM09 (persona mayor) trae la 123.
- **El motor recibe también las respuestas a la pregunta de aclaración.**
- **Respuestas raras corregidas:**
  - el texto de la API ahora tutea, igual que la pantalla (usted solo si la persona lo usa);
  - no supone el género ("te despidieron", no "lo despidieron");
  - escribe bien los nombres de sedes (no "la Colegio Mayor");
  - "hola" o "prueba" ya no reciben una ruta inventada: la API responde con `clarifying_question` ("Cuéntame qué pasó…").

  Archivos: `utils/habla.py`, `llm/prompts/compose.md`, `pipeline/compose.py`, `pipeline/clarify.py`, `pipeline/orchestrator.py` (`_sin_relato`).
- **Textos sin palabras vetadas** en `taxonomia.json` y en la pregunta CP11 y los pasos del motor.
- **Pruebas:** 358 pasan (antes 308), con pruebas nuevas para cada punto.

Informes completos y datos crudos (fuera del repo, carpeta `investigacion/pruebas_13dic/`): `A_exactitud.md`, `B_casos_dificiles.md`, `C_experiencia.md` con 55 capturas, y `D_codigo.md`.

## Ronda 2 (13-dic, mañana)

Informes en `investigacion/pruebas_13dic/ronda2/`: `E_codigo_nuevo.md` (commits de fuentes oficiales, avance del caso, Detener), `F_app_en_vivo.md`, `G_estres_reglas.md` (341 relatos nuevos) y `H_cifras_pitch.md`.

### Ya corregido en la API (contrato 1.9.1, sin campos nuevos)

- **Calificar.** "¿Eso es legal?", "¿es delito?" o "¿voy a ganar?" en `/v1/explicar` reciben una respuesta fija, sin IA (`api/explicar.py`, `pide_calificar`). En producción, la IA contestaba "No… no como un delito" o "Sí, son los pasos que prevé la ley".
- **Filtro de frases** (`pipeline/verify_log.py`):
  - quita las palabras vetadas aunque vengan en una negativa ("no puedo decirte si vas a ganar") y las calificaciones ("eso no es legal");
  - quita sentencias que no vienen de la tarjeta (`T-999 de 2031`).

  En 1.034 frases reales de la ronda 1 solo bloquea 6, y las 6 debían caer.
- **Avance del caso** (`pipeline/etapa.py`):
  - ya no se dispara con tratos de palabra ("quedamos en que me pagaba"), con "no se presentó" a secas ni con preguntas ("¿qué dice la sentencia si no pago?");
  - después del avance se borra `requisito_previo`, que decía "antes de demandar debes conciliar".
- **Asesoría gratuita.** Ya no sale como "lo más parecido a tu caso" (`tipo` = `coincidencia`).
- **Tuteo.** Las preguntas de aclaración que escribe la IA van en "tú" (`llm/prompts/extract.md`), y el trato por defecto en `models.py` y en `/v1/explicar` es "tú".
- **Triage, alcance, datos del caso, saludo y trato**, con los cambios medidos en `G_estres_reglas.md` (todos menos H-5, que el mismo informe descarta):

  | Capa | Antes | Ahora |
  |---|---|---|
  | Peligro claro sin corte | 37/86 | 6/86 |
  | Cortes sin peligro | 51/244 | 9/244 |
  | Trámites que quedaban en alcance | 21/40 | 4/40 |
  | Saludos detectados | 6/21 | 21/21 |
  | Puente que cambia la puerta sin razón | 7/38 | 1/38 |
  | Trato mal detectado | 9/335 | 2/335 |

  El acierto del motor no cambia (91,7 % / 81,2 %) y pasan 393 pruebas.

### Observaciones del equipo de Derecho (13-dic, mediodía)

| Observación | Qué pasaba | Qué se cambió |
|---|---|---|
| Verificar si el asunto laboral es conciliable (derechos mínimos, ciertos e indiscutibles) | Ningún dato laboral lo decía; LAB01 solo hablaba de "conciliación voluntaria ante el inspector" | Nota en LAB01, LAB03, LAB04 y LAB05 (taxonomía, `nota`): solo se negocia lo que está en discusión; CST arts. 13, 14 y 15, verificados en Croma (Función Pública 199983). La IA la usa en el texto y en las preguntas de seguimiento |
| Desarrollar las puertas con competencia paralela, no solo nombrarlas | El texto de la IA no tenía sección para `otras_puertas`, y la pantalla solo muestra el nombre | `compose.md` y la plantilla explican hasta 3 otras puertas con su `que_atiende` y su norma (de la matriz), como opciones simultáneas. **Falta en el front:** mostrar `que_atiende` debajo del nombre en `OtrasPuertas` (R11) |
| Si la persona ya agotó la conciliación, desplegar la puerta siguiente y la remisión | El detector solo reconocía frases exactas: "ya agoté la conciliación", "no hubo arreglo", "tengo la constancia de no acuerdo, ¿y ahora?" o "no fue a la citación" no cambiaban la ruta (0 de 11 frases) | `etapa.py` reconoce 11 de 12 (falta "ya concilié" a secas, que no dice si hubo acuerdo); la puerta siguiente pasa a primera, con acta o constancia en "qué llevar". El texto lo dice primero |

### Para los desarrolladores (código del equipo; detalle en `E_codigo_nuevo.md` y `F_app_en_vivo.md`)

| # | Qué falla | Dónde | Arreglo |
|---|---|---|---|
| R1 | Tras "ya concilié y no cumplió", el chat dice "tu siguiente puerta es el juzgado", pero la tarjeta de abajo sigue con la primera puerta y el recuadro de conciliación mezcla el texto viejo con el nuevo | front (`useHilo.ts`, `PuertasScreen.tsx`) | Al recibir `rehacer_ruta`, reemplazar la tarjeta completa |
| R2 | Los enlaces de SIDN llevan al buscador genérico, y como todos tienen la misma URL solo se muestra la primera ley | `llm/fuentes_mcp.py` | Usar la URL de la norma o no mostrar el enlace |
| R3 | `_limpia` corta contenido: "La Ley 1098 de 2006 artículo 24 obliga a los padres…" queda en "La Ley 1098 de 2006." | `api/explicar.py` (`_ARTICULO`) | Quitar solo "art. N", no el resto de la frase |
| R4 | "Detener" no vacía la cola de audios | `hooks/useSpeech.ts` | Vaciar la cola y abortar las peticiones pendientes |
| R5 | "¿Cómo llegar a un acuerdo?" abre Google Maps | `chat/intenciones.ts` | La intención de "cómo llegar" debe exigir "cómo llego a la sede" o "dónde queda" |
| R6 | Las respuestas con fuentes se guardan 30 días en Redis aunque el contrato (§4.9 y §11) dice que no | `api/explicar.py` (`RESPUESTAS_TTL_S`) | Alinear el contrato o no guardar |
| R7 | Una pregunta con fuentes puede tardar unos 90 s y el front no tiene tiempo límite | front | Abortar a los 30 s y responder con la tarjeta |
| R8 | Al recargar se pierden la conversación y la ruta | front | Guardar el hilo en `sessionStorage` |
| R9 | Se ve el texto interno "no_verificado"; la sentencia T-409/26 se repite en cada bloque del chat | front | Ocultar estados internos; mostrar cada fuente una vez |
| R10 | Pantalla de "asesoría gratuita": "Te vamos a mostrar: Una persona te acompaña y tu ruta" | `chat/SituacionScreen.tsx` | Con `rama` = ASESORIA, decir "Aquí te orientan gratis" |
| R11 | Las otras puertas solo muestran el nombre | `chat/PuertasScreen.tsx` (`OtrasPuertas`, `SmallDoor`) | Mostrar `d.que_atiende` (y `d.norma`) debajo del nombre; en las píldoras de "Ver otras opciones", un texto al tocar |

