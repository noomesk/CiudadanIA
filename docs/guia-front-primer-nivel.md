# Guía para el front: primer nivel de atención (contratos 1.10.0 y 1.11.0)

Para el equipo de front (`apps/web`). Todo lo nuevo es **opcional y retrocompatible**: el front actual sigue funcionando sin cambios, y cada punto de esta guía mejora la experiencia si se implementa. La fuente de verdad técnica es `contracts/openapi.json`; el detalle está en `docs/contrato-api.md` (§5, §6.1, §6.2, §6.3 y §7). Los ejemplos JSON salen de la API real (rama `feat/primer-nivel`, recortados).

## 1. Qué cambió

**1.10.0: capa de primer nivel.** La API decide qué hacer con cada mensaje antes de armar una ruta:
- Sin un problema claro (saludo, "necesito ayuda", pruebas) no hay ruta ni tarjeta: llega una `clarifying_question` con `motivo`.
- Si hay violencia contra la persona, la ruta sale sin preguntas y siempre con líneas de emergencia.
- Si la base no cubre el caso, la explicación sale de Croma con fuentes oficiales.

**1.11.0: fase 3 y reglas de Derecho.**
- **Conversación de primer nivel:**
  - saludos robustos;
  - temas ajenos;
  - información sobre mecanismos (tutela, derecho de petición…);
  - abogado gratis;
  - grupos armados;
  - amenazas sin contexto;
  - rol de la contraparte;
  - tipo de acuerdo.
- **Reglas de Derecho:**
  - laboral conciliable o no;
  - puertas desarrolladas;
  - acción en nombre propio con enlace de radicación;
  - redacción en afirmativo.
- **Mensajes de espera con audio ya generado.**
- **Acciones de pantalla:** el asistente pide navegar, resaltar, abrir el mapa, llamar…
- **Dos mensajes nuevos:** `info` y `fuentes`.

**Micrófono al entrar** (commit b0191e8, ya en `apps/web`): el micrófono ya no se activa solo. El saludo inicial dice "Hola. Escribe o da clic en el micrófono para empezar…" y, si se entró por voz, lo dice en voz alta. El micrófono solo se enciende cuando la persona lo toca. No hay que hacer nada más.

## 2. `clarifying_question.motivo`: no anteponer "Una pregunta más:"

Hoy `AsistenteScreen` muestra toda `clarifying_question` como "Una pregunta más: …". Con `motivo` la API indica que **no es una pregunta de aclaración de la ruta**, sino la conversación de primer nivel.

| `motivo` | Qué es | Cómo mostrarlo |
|---|---|---|
| `null` | Pregunta de aclaración de siempre | Igual que hoy ("Una pregunta más: …" con botones) |
| `saludo` | "Hola, ¿en qué te puedo ayudar?" (o "Hola, sigo aquí para ayudarte.") | Mensaje normal del asistente, sin prefijo ni botones |
| `vago`, `vago_llm`, `sin_sentido` | Pide que cuente qué pasó | Mensaje normal, sin prefijo |
| `ajeno`, `ajeno_llm` | Otro tema; se reconduce | Mensaje normal, sin prefijo |
| `mecanismo` | Información (qué es una tutela…) | Mostrar el mensaje `info` que llega antes (abajo) y **no** repetir la pregunta |
| `amenaza_sin_contexto` | "¿Quién te hace esto y qué pasó antes…?" | Mensaje normal **y** el aviso de líneas con `emergencia` (como el de "¿Estás en peligro ahora?") |
| `contraparte` | "¿Qué relación tiene esa persona contigo?" | Como pregunta (puede llevar prefijo) |
| `acuerdo` | "¿Fue de palabra, por escrito, en un acta de conciliación o ante un juzgado u otra entidad?" | Como pregunta: `options()` ya arma 4 botones con esas opciones |

En todos los casos se responde igual: se reenvía **el mismo relato** con la respuesta en `answers`. Eso ya lo hace el front.

```json
{"type":"clarifying_question","questions":["Hola, ¿en qué te puedo ayudar? Te oriento sobre a dónde ir; no soy un abogado ni doy asesoría jurídica."],"motivo":"saludo","acciones":[]}
```

```json
{"type":"clarifying_question","questions":["Si estás en peligro ahora, llama a la línea 123. Para orientarte bien: ¿quién te hace esto y qué pasó antes (una deuda, un lindero, una herencia, un despido u otra cosa)?"],"motivo":"amenaza_sin_contexto","emergencia":{"triggered":false,"reasons":["proteccion:me amenazan"],"lineas":[{"numero":"123","descripcion":"Línea 123: emergencias, riesgo inmediato para la vida","tel_url":"tel:123"}],"enfoques":[],"source":"app/rules/triage.yaml#proteccion"},"acciones":[{"tipo":"llamar","datos":{"numero":"123","tel_url":"tel:123"}}]}
```

```json
{"type":"clarifying_question","questions":["Para saber a dónde ir: ¿fue de palabra, por escrito, en un acta de conciliación o ante un juzgado u otra entidad?"],"motivo":"acuerdo","acciones":[]}
```

## 3. Mensaje nuevo `info` (información sin ruta)

Llega antes de la `clarifying_question` con `motivo: "mecanismo"` del mismo turno. Esa pregunta repite el texto para clientes viejos: con `info`, el front nuevo **muestra el `info` y no la pregunta**.

```json
{"type":"info","tema":"mecanismo:tutela","texto":"La acción de tutela sirve para pedirle a un juez que proteja de inmediato un derecho fundamental (como la salud, la vida, la dignidad o el debido proceso) cuando una autoridad, y en algunos casos un particular, lo vulnera o lo pone en riesgo. La puedes presentar tú mismo, sin abogado y gratis, ante cualquier juez, y el juez debe decidir en pocos días. En general procede cuando no tienes otro camino para defender ese derecho o para evitar un daño grave. Si quieres, cuéntame qué pasó y con quién, y te digo a dónde ir.","aviso":"Te oriento sobre a dónde ir; no soy un abogado ni doy asesoría jurídica.","fuentes":[{"titulo":"Constitución Política de 1991","url":"https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=4125","tipo":"norma"},{"titulo":"Decreto 2591 de 1991","url":"https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=5304","tipo":"norma"}],"acciones":[{"tipo":"abrir_enlace","datos":{"url":"https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=5304","titulo":"Decreto 2591 de 1991"}}]}
```

Qué hacer con cada campo:
- **`texto`:** la burbuja del asistente. En voz, leerlo.
- **`fuentes`:** enlaces debajo, como en `/v1/explicar`.
- **`aviso`:** en letra pequeña debajo. El aviso ya va **una vez por sesión** dentro del texto (en el primer saludo o en la primera información jurídica), así que no lo repitan en grande.

## 4. Mensaje nuevo `fuentes` (Croma)

Cuando la base no cubre el caso, la tarjeta y una primera frase llegan de inmediato:

> Lo más parecido que tengo en mi base es «…». Estoy buscando en normas y trámites oficiales una respuesta más precisa para tu caso.

Luego llegan los `status` de espera y, después, los `token` con la respuesta de Croma. Al final, antes de `done`, llegan las fuentes citadas:

```json
{"type":"fuentes","fuentes":[{"titulo":"Ley 1801 de 2016","url":"https://www.funcionpublica.gov.co/…","tipo":"norma"}]}
```

Mostrarlas como enlaces debajo de la explicación. La tarjeta ya se pintó, así que no hay que esperar a este mensaje.

## 5. Mensajes de espera con audio (`status`)

`status` trae, desde 1.11.0:
- **`audio_url`:** ruta relativa a la API con el audio ya generado de `text`, con la voz de la app.
- **`paso`:** número del mensaje de espera.
- **`progreso`:** de 0 a 1, para una barra; no es una promesa de tiempo.
- **Etapa nueva `procesando`:** mientras Croma arma una respuesta nueva.

```json
{"type":"status","stage":"recibido","text":"Hola. Soy un asistente que orienta: te digo a qué entidad ir, qué llevar y dónde queda. No soy un abogado.","audio_url":"/v1/voz/espera/e1","paso":1,"progreso":0.05}
```

Qué hacer:
- **En voz:** si viene `audio_url`, reproducir `API_URL + audio_url`, que suena al instante (medido: 2 ms desde la caché frente a 2,5–2,9 s generándolo). Si no viene, seguir como hoy: leer `text`.
- **Precarga:** al abrir el chat se puede llamar `GET /v1/voz/espera` (lista `id`, `etapa`, `texto`, `audio_url`) y precargar los audios. `GET /v1/voz/espera/{id}` devuelve mp3 con `Cache-Control: public, max-age=86400`, o 404 si aún no está listo.
- **En pantalla:** mostrar `text` como hoy y, si quieren, una barra con `progreso`.
- **Orden:** ninguna frase debe cortarse; al terminar cada audio, si ya llegó un `token` se lee; si no, la siguiente frase de espera. Es la misma regla de hoy (contrato §6, regla 7).

## 6. Acciones de pantalla (`acciones`)

Las acciones llegan en `route_card`, `clarifying_question`, `info` y en la respuesta de `POST /v1/explicar`. Forma: `{tipo, destino, datos}`. Si el front no conoce un `tipo`, lo ignora.

| `tipo` | `destino` / `datos` | Qué hacer |
|---|---|---|
| `ir` | `chat` \| `situacion` \| `puertas` | Navegar a esa pantalla. Si la persona está en el chat y la respuesta se muestra ahí, navegar solo si lo pidió ("llévame a…") |
| `resaltar` | `puertas` \| `sede` \| `checklist` \| `conciliacion` \| `explicacion` \| `lineas` \| `fuentes` \| `accion_propia` | Hacer scroll y resaltar esa parte (hoy `seccion` hace algo parecido en `/v1/explicar`) |
| `abrir_mapa` | `nombre`, `lat`, `lon` | Abrir la sede en el mapa. Hoy `abrirMapa(card)`; si el navegador bloquea la ventana, mostrar "Cómo llegar" |
| `llamar` | `numero`, `tel_url` | Mostrar el botón de llamar con ese número. **Nunca marcar solo**: siempre un toque de la persona |
| `abrir_enlace` | `url`, `titulo` | Mostrar el enlace oficial (radicación, norma) como botón |
| `mostrar_documento` | — | Abrir "Tu documento" |
| `leer` | — | Leer en voz alta la última respuesta |
| `detener` | — | Callar la voz y dejar de escuchar (como el botón Detener) |
| `rehacer_ruta` | — | Lo mismo que hoy hace `rehacer_ruta: true`: pedir la ruta con la pregunta en `answers` |
| `nuevo_caso` | — | Lo mismo que hoy `nuevo_caso: true` |

Regla de oro: la respuesta en texto siempre se muestra **donde está la persona** (chat, "Tu situación" o "Tus puertas"). Las acciones solo la llevan a donde está el dato o le ofrecen el botón.

Ejemplo de `POST /v1/explicar` con "¿qué documentos llevo?":

```json
{"respuesta":"Lleva tu cédula y el registro civil.","nuevo_caso":false,"emergencia":null,"fuentes":[],"rehacer_ruta":false,"acciones":[{"tipo":"ir","destino":"puertas","datos":{}},{"tipo":"resaltar","destino":"checklist","datos":{}}],"seccion":"checklist"}
```

Más ejemplos:
- "muéstrame en el mapa" → `ir` puertas, `resaltar` sede, `abrir_mapa` (con `lat` y `lon`);
- "llama a la 155" → `llamar` (`numero` "155");
- "léemelo" → `leer`;
- "para" → `detener`.

Una tarjeta de emergencia o con líneas trae `[{"tipo":"resaltar","destino":"lineas"},{"tipo":"llamar","datos":{"numero":"123","tel_url":"tel:123"}}]`.

## 7. Campos nuevos de la tarjeta (todos opcionales)

**`contraparte_rol`:** el rol de la otra persona (`expareja`, `empleador`, `arrendador`, `vecino`, `banco`, `cobrador`, `grupo_armado`, `entidad_publica`…). Nunca un nombre propio: la API los cambia por el rol antes de guardar o enviar nada. Úsenlo para el texto ("con tu arrendador"), nunca para pedir el nombre.

**`naturaleza_laboral`** (temas laborales):

```json
{"conciliable":"no","motivo":"El salario, las prestaciones ya causadas y los aportes a la seguridad social son derechos ciertos e indiscutibles: la ley no permite negociarlos ni rebajarlos en una conciliación (Constitución art. 53, Código Sustantivo del Trabajo art. 14).","alternativa":"Puedes pedir al Ministerio de Trabajo (inspección de trabajo) que requiera al empleador, y reclamar el pago completo ante el juez laboral.","normas":["Constitución Política art. 53","Código Sustantivo del Trabajo arts. 13, 14 y 15"],"fuentes":[{"titulo":"Código Sustantivo del Trabajo (arts. 13, 14 y 15)","ref":"Función Pública 199983 (verificado en Croma)","url":"https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=199983"}]}
```

- Con `"no"`, en "¿Conciliar antes?" mostrar `motivo` y `alternativa`, **sin** la lista de centros de conciliación (llega `conciliacion: null`).
- Con `"si"` o `"depende"`, mostrar `motivo` junto a la conciliación.

**`accion_propia`:** va **antes** de "Tu primera puerta", en una sección propia ("Lo primero que debes hacer").

```json
{"accion":"Impugnar el fallo de tutela","ante_quien":"El mismo juez que decidió la tutela; él la envía al juez superior","termino":"3 días","desde_cuando":"desde que te notificaron el fallo","norma":"Decreto 2591 de 1991 art. 31","norma_url":"https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=5304","verificado":true,"radicacion":{"nombre":"Ventanilla de Servicios de la Rama Judicial (portafolio)","url":"https://www.ramajudicial.gov.co/web/ventanilla","tipo":"radicar","verificado_en":"2026-12-12 (verificación oficial, riesgo bajo)"},"acompanamiento":["Personería","Defensoría del Pueblo","Consultorio jurídico"]}
```

Mostrar en este orden:
1. Acción y término. Si `verificado` es false, decir "confírmalo en la notificación o con el despacho".
2. Botón de radicación con su estado.
3. Acompañamiento gratis.

**`Door.detalle`** (en `primera_puerta` y `otras_puertas`): R11 del front (mostrar `que_atiende` debajo de cada puerta) queda cubierto con más datos.

```json
{"codigo":"SNS","nombre":"Superintendencia de Salud","detalle":{"puede":"Después de la petición a la EPS: queja o función de juez (20 días, sin abogado)","no_puede":"La Supersalud recibe la queja contra la EPS (vigilancia), pero no decide como juez el pago de incapacidades.","requisitos":"…","como_activar":"En línea: Supersalud - demanda por función jurisdiccional y de conciliación, o en persona en la sede."}}
```

En "Otras opciones", debajo de cada nombre, mostrar "Qué resuelve", "Qué no", "Qué pide" y "Cómo se activa". Cada uno solo si trae texto.

## 8. Otros comportamientos

- **Abogado gratis:** "necesito un abogado gratis" llega como una tarjeta `ASESORIA` normal (consultorios, Defensoría, personería, casa de justicia), con fuentes y la sede si hay municipio. Con `certeza: "media"`, el flujo de hoy ("Entiendo: tu caso es sobre asesoría gratuita. ¿Es eso?") sirve.
- **Grupos armados:** ya no llegan como `EMERGENCIA`. Llegan como ruta (p. ej. `PEN02`) con `emergencia.lineas` 123 y 165, `triggered: false`. El aviso "¿Estás en peligro ahora? Puedes llamar ya" que ya existe es el correcto.
- **Aviso:** "Te oriento sobre a dónde ir; no soy un abogado ni doy asesoría jurídica" va una vez por sesión, dentro del texto. El `RouteCard.aviso` de siempre sigue igual.

## 9. Probar contra la API local

1. Levantar la API (rama `feat/primer-nivel`) en `http://127.0.0.1:8020`.
2. En `apps/web`, con `VITE_API_URL=http://127.0.0.1:8020` y `VITE_USE_MOCK=false`, correr `npx vite --port 5180`. Sin `VITE_USE_MOCK=false` el front usa los datos de ejemplo.
3. Abrir `http://127.0.0.1:5180/chat` y probar:

| Escribir | Qué debe pasar |
|---|---|
| `hol1`, luego `Hola!` | Saludo con aviso, luego "Hola, sigo aquí para ayudarte." |
| `qué clima hace hoy` | Reconduce, sin tarjeta |
| `¿Qué es una tutela?` | `info` con fuentes, sin tarjeta |
| `necesito un abogado gratis` | Tarjeta ASESORIA |
| `me amenazan` | Pregunta quién y por qué, con la 123 |
| `La guerrilla me está cobrando vacunas` | Ruta con 123 y 165 |
| `Quedamos en que me pagaba la cuota y no ha pagado` | Pregunta el tipo de acuerdo, con 4 botones |
| `me negaron una tutela, ¿puedo apelar?` | `accion_propia` primero |
| `me deben el salario mínimo de 3 meses, ¿concilio?` | `naturaleza_laboral.conciliable: "no"` |
| En "Tus puertas": `muéstrame en el mapa`, `¿qué documentos llevo?`, `llama a la 155` | `acciones` |

4. Para ver los mensajes crudos: en las herramientas del navegador, pestaña Red → `chat/stream` (SSE) o WS.

Los tipos TypeScript se regeneran con `npm run gen:api` desde `contracts/openapi.json`.
