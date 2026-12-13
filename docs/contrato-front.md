# Contrato del front (apps/web) con la API

Qué envía el front, qué espera recibir y qué hace con cada mensaje. Es la otra mitad de
`docs/contrato-api.md` (versión **1.9.1**). Los tipos están en `apps/web/src/api/protocol.ts` y siguen
a los modelos Pydantic de `apps/api/app/schemas`. Si el backend cambia un campo, se actualizan los dos.

Revisado el 13 de diciembre de 2026 contra `https://ciudadania-api.vercel.app` (primero con el contrato 1.4.0;
las secciones de foto, preguntas de seguimiento, leyes y avance del caso siguen a 1.9.x). La app se
publica como **EntiApp** en https://enti-app.vercel.app.

## Configuración

| Variable | Valor | Efecto |
|---|---|---|
| `VITE_USE_MOCK` | sin definir o distinto de `false` | Datos de ejemplo (`src/mocks/mockStream.ts`), sin red. Aparece la franja "Maqueta con datos de ejemplo". |
| `VITE_USE_MOCK` | `false` | Usa la API real. |
| `VITE_API_URL` | `https://ciudadania-api.vercel.app` (nube) o `http://localhost:8000` (local) | Base de la API. |

Las variables `VITE_*` quedan fijas al construir: si cambian, hay que volver a desplegar.

```bash
cd apps/web
VITE_USE_MOCK=false VITE_API_URL=https://ciudadania-api.vercel.app npx vite --port 5175
```

### Despliegue en Vercel

- Root Directory `apps/web`; framework Vite. `apps/web/vercel.json` define la instalación (`npm ci`),
  el build, las rutas de la SPA (`/chat` carga al recargar) y las cabeceras (`Referrer-Policy: no-referrer`).
- `apps/web/.npmrc` lleva `legacy-peer-deps=true`: `openapi-typescript` (solo para `npm run gen:api`)
  pide TypeScript 5 y el proyecto usa TypeScript 7; sin esto `npm ci` falla.
- `node_modules`, `dist` y `*.tsbuildinfo` no van al repo. El workflow `Sin archivos generados` lo revisa.

## Transporte: SSE, no WebSocket

El chat usa **solo** `POST /v1/chat/stream` (SSE), con `fetch` y `ReadableStream` (`src/api/sse.ts`).
El contrato lo permite: es el canal más simple y **no tiene el corte de 300 s del WebSocket**.

`src/api/ws.ts` existe pero **ninguna pantalla lo importa** y no entra en el build. Por eso no aplican las
reglas de §4.5 (reconexión, `start_session`, reconexión preventiva a los ~280 s). Si algún día se usa,
hay que implementarlas antes. La voz no necesita WebSocket: la transcribe el navegador y llega como texto.

## Lo que envía el front

### `GET /health`

Al abrir la app (`src/main.tsx`), sin esperar la respuesta, para despertar la API en frío (§3.3).

### `POST /v1/chat/stream`

```jsonc
{
  "text": "relato de la persona",          // siempre el relato completo, también al responder una pregunta
  "answers": ["Del trabajo"],               // respuestas a clarifying_question; [] en el primer turno
  "via": "texto",                           // "voz_tiempo_real" si el relato o la respuesta se dictó
  "session_token": "…",                     // desde el segundo turno de la misma conversación
  "codigo_dane": "05001",                   // o "lat" y "lon"; solo si la persona eligió ubicación
  "foto": {"mime": "image/jpeg", "base64": "…"}  // solo si subió la foto de un documento
}
```

| Campo | Cuándo | De dónde sale |
|---|---|---|
| `text` | Siempre | Lo que escribió o dictó la persona (máx. 4.000, la caja lo limita). No se guarda en el navegador. |
| `answers` | Al responder una pregunta | El botón que tocó o lo que dijo (una respuesta). "¿En qué municipio vive?" no se le pregunta: si es la única, el front responde `["No sé"]`. |
| `via` | Siempre | `texto` al escribir o tocar un botón; `voz_tiempo_real` al dictar. |
| `session_token` | Desde el segundo turno | El último `session` recibido (solo en memoria). |
| `codigo_dane` o `lat`/`lon` | Si hay ubicación | La hoja "¿Dónde vives?". Al cambiarla con una tarjeta en pantalla, se repite la consulta en segundo plano para traer la sede. |
| `foto` | Si sube la foto de un documento | `src/lib/foto.ts` la reduce en el teléfono (lado mayor ≤ 1600 px), la pasa a JPEG y manda el base64. La API lee qué documento es y la descarta. Al repetir la consulta por un cambio de ubicación no se reenvía. |

### `POST /v1/session/delete`

`{"session_token": "…"}` al cerrar el chat, al empezar de nuevo y al ir a "Elegir el tema". Si no hay
red, la sesión vence sola en 2 horas.

## Lo que hace con cada mensaje

| Mensaje | Qué hace el front |
|---|---|
| `session` | Guarda `session_token` en memoria. Si `version` no es 1.x, avisa en consola. |
| `status` | Muestra `text` bajo la esfera mientras espera. Sin `status`, rota textos propios. |
| `clarifying_question` | Muestra la primera pregunta con botones de opción y "No sé". El turno termina con `done`. |
| `route_card` | Guarda la tarjeta. Emergencia: líneas primero. `FUERA_DE_ALCANCE`: "No encontré una ruta clara…" y va a dónde orientan gratis, sin "¿Es eso?". `tipo: "mas_cercano"`: "Lo más parecido que encontré es X. ¿Es eso?". Si no: "Entiendo: tu caso es sobre X. ¿Es eso?". |
| `token` | Acumula el texto en "Te lo explicamos" (pantalla de opciones). |
| `error` | Muestra `message` tal cual con "Intentar de nuevo" y "Elegir el tema yo". Con `rate_limited` no ofrece reintentar enseguida. |
| `done` | Termina el turno. |
| `session_deleted` | Se ignora (el token ya se borró al pedir el borrado). |
| `transcript_*` | Solo WebSocket; no aplica. |

### Fallas (§8)

| Situación | Qué ve la persona |
|---|---|
| 422 | "No pudimos enviar tu consulta. Revisa el texto e intenta de nuevo." (el `detail` va a la consola) |
| Sin red o 5xx | "No pudimos conectarnos. Revisa tu conexión o usa el modo guiado." |
| Stream sin `done` | "Se cortó la conexión. Intenta de nuevo." |
| 60 s sin `done` | Se cancela: "La respuesta tardó demasiado. Intenta de nuevo o elige el tema." |

Siempre hay al menos una salida: reintentar o elegir el tema.

## Campos de la tarjeta que usa la interfaz

| Campo | Dónde se ve |
|---|---|
| `submateria`, `rama`, `certeza`, `tipo` | Confirmación en el chat y "Tu situación" (con cautela si es `mas_cercano`). |
| `emergencia.lineas[].tel_url`, `remitir_a_persona` | Franja roja fija con botón de llamar y "Habla con una persona". |
| `paso_previo`, `primera_puerta`, `otras_puertas`, `si_no_hay_acuerdo` | "Tus opciones". La forma (una, alternativas, paso a paso, al mismo tiempo, persona) se deduce de estos campos. |
| `primera_puerta[].en_linea` | "También en línea": botones a los canales oficiales (pestaña nueva). |
| `conciliacion_previa`, `requisito_previo` | "¿Hay que conciliar antes?" (el código nunca se muestra crudo). |
| `conciliacion` | "Dónde conciliar gratis": hasta 3 centros con llamar y correo, nota y enlace a SICAAC. |
| `abogado`, `plazo`, `que_llevar` | Checklist ("¿Necesitas abogado?", "Plazos", casillas). |
| `normas`, `notas`, `fuentes`, `estado_validacion` | "¿Por qué esta puerta?", normas desplegables y "¿De dónde sale esta ruta?". Las fuentes y el estado pasan por `src/lib/fuentes.ts` antes de mostrarse (ver abajo). |
| `sede.telefono` | Texto del teléfono, tal como llega. |
| `sede.telefonos[0].tel_url` | Botón "Llamar" (con la extensión tras la coma). Si `telefonos` viene vacía, no hay botón. En computador, abre una ventana con el número para copiarlo. |
| `sede.correo_url`, `sede.como_llegar` | Correo; "Cómo llegar" en transporte público y otras rutas (a pie, carro, bicicleta, Waze). La `nota` de precisión va antes de los botones. |
| `sede.nota`, `sede.fuente` | Debajo de la sede. |
| `aviso` | Pie de las pantallas de resultado. |
| `documento` | "Tu documento" en "Tu situación": tipo, entidad que lo envía y aviso si menciona un plazo. |
| `jurisprudencia` | "Lo que ha dicho la Corte" en "Tus puertas". |
| Sin usar todavía | `preguntas`, `sede.vcard`, `telefonos[].whatsapp_url`, `en_linea` de `otras_puertas`. |

Campos opcionales que el front acepta y la API no manda: `tipo_ruta` y `explicacion`. Si no llegan, el
front usa lo de arriba. Con datos de ejemplo (sin `telefonos`), el front normaliza el teléfono con
`src/lib/telefono.ts` (plan de la CRC).

### Fuentes legibles (`src/lib/fuentes.ts`)

La API manda las fuentes y el estado de validación con nombres internos (rutas de `data/`, ids, códigos).
El front nunca los muestra crudos:

- `fuenteSede()` deja el nombre de la fuente: quita la ruta del archivo y el id, cambia "modificado" por
  "actualizado" y muestra las fuentes de LegalApp como "LegalApp (MinJusticia)". Si solo queda una clave
  interna, no muestra nada.
- `validacionLegible()` traduce `estado_validacion`: `verificado_auto` → "Ruta armada con fuentes oficiales";
  `verificada` → "Ruta revisada por el equipo de Derecho"; `nueva` o `propuesta` → "Ruta pendiente de revisión
  jurídica"; `guia_respuesta` → "Líneas de atención definidas por el equipo de Derecho"; `asesoria_gratuita` y
  `alcance` → "Orientación definida por el equipo de Derecho". Un valor desconocido no se muestra.

## Pantalla de inicio y preferencias

- **Inicio** (`src/screens/HomeScreen.tsx`): "Ir al chat", "Elegir mi tema" (modo guiado,
  `src/screens/GuidedScreen.tsx`, con `src/mocks/taxonomia-guiada.json`) y la tarjeta roja de **líneas de
  emergencia** (`src/components/LineasEmergencia.tsx`, datos en `src/data/lineas-emergencia.ts`): líneas
  nacionales (123, 155, 141, 106, 122, 165) y de Bogotá, Medellín, Cali y Bucaramanga, cada una con su fuente
  gov.co. No llaman a la API: funcionan aunque la API esté caída. En el celular abren el marcador (`tel:`);
  en computador, la ventana con "Copiar número" (`src/chat/llamar.tsx`).
- **Letra grande** (`src/components/Header.tsx`, `src/hooks/usePrefs.ts`): agranda el texto en toda la app y
  se recuerda en `localStorage`. En el celular el botón queda como ícono con nombre accesible.
- **Diseño responsive:** móvil primero; en pantallas angostas la ilustración de la puerta va debajo del
  título (no encima), la barra de abajo no parte las palabras y la barra de seguimiento se compacta.

## Preguntas de seguimiento: un solo hilo (continuar la conversación)

Con la ruta ya mostrada, la persona sigue conversando, por voz o por texto, en el chat, en "Tu situación" y en "Tus puertas", y todo queda en **un solo hilo** (`src/chat/useHilo.ts`, en memoria; se reinicia con un caso nuevo).

- **En el chat** (`AsistenteScreen`): con la ruta lista, lo que escriba o diga es una pregunta sobre su ruta. Debajo hay accesos ("Tu puerta", "Dónde queda", "Qué llevar", "¿Conciliar antes?", "Tu caso") que abren **tarjetas pequeñas** en el chat (`src/chat/TarjetasChat.tsx`): sede con "Cómo llegar" y "Llamar", lista para marcar (la misma de "Tus puertas"), conciliación y caso. Cada respuesta con `seccion` trae su tarjeta y el enlace "Ver en mis opciones". Por voz: "ver mis opciones", "ver mi situación", "contar otro problema".
- **En "Tu situación" y "Tus puertas"** (`src/chat/Seguimiento.tsx`): barra fija con **Chat** (volver al chat), micrófono y caja de texto. El panel muestra el hilo completo. En "Tus puertas" la respuesta desplaza la pantalla a su parte (`id` = `puertas`, `sede`, `checklist`, `conciliacion`, `explicacion`); en "Tu situación" ofrece "Verlo en mis opciones". Por voz: "volver al chat", "ver mis opciones", "volver a mi situación".
- **Voz:** si la persona habla, la app responde con la voz del PC (`POST /v1/voz`, con la `habla` de la ruta) y vuelve a abrir el micrófono; al cambiar de pantalla dice lo esencial y sigue escuchando. Al volver al chat: "Aquí sigo con tu caso…".
- **Quién responde:** los datos exactos se responden al instante con la tarjeta (`src/chat/intenciones.ts`, sin IA). Lo que pide explicar, o trae palabras de miedo o agresión, va a `POST /v1/explicar` (contrato §4.9), que responde solo con la tarjeta, marca `nuevo_caso`, sugiere la `seccion` y responde con las líneas si hay peligro. Si falla, se responde con la tarjeta lo que se pueda.
- **Caso nuevo:** si la pregunta cuenta otro problema, el asistente lo dice en una frase y lo orienta como un caso nuevo.
- **Leyes y sentencias (1.9.0):** si la pregunta pide fuentes jurídicas (`PIDE_FUENTES` en `useHilo.ts`), la pantalla dice "Buscando en fuentes oficiales…" (en voz: "Déjame buscarlo en fuentes oficiales") y la respuesta trae enlaces oficiales (`FuentesCitadas` en `ruta.tsx`). "Tus puertas" muestra "Lo que ha dicho la Corte" (`card.jurisprudencia`) y las fuentes oficiales; LegalApp solo si no hay ninguna oficial (`fuentesVisibles`).
- **Avance del caso:** si la persona cuenta que ya pasó por la primera puerta ("ya concilié y no cumplió"), `/v1/explicar` responde `rehacer_ruta` y `ChatPage` pide la ruta otra vez con esa frase en `answers` (mismo relato, mismo hilo): la tarjeta cambia a la puerta siguiente en el chat y en "Tus puertas".
- **Detener:** mientras la app habla o espera una respuesta aparece "Detener" (y "Detener y hablar yo" en el chat); en la barra, el botón de enviar pasa a "Detener". Se calla, deja de esperar y no vuelve a escuchar sola.
- **Mapa:** "abre el mapa", "¿cómo llego?" (`chat/mapa.ts`) abre la ruta en Google Maps hacia la sede. Si el navegador bloquea la pestaña (comandos de voz), aparece la tarjeta con "Cómo llegar"; sin municipio, se pide elegirlo.
- **Voz sin cruces ni esperas:** al hablar la app se descarta cualquier micrófono abierto y al abrir el micrófono se calla la app (`hooks/useSpeech.ts`). El texto se lee por trozos (el primero corto) y se pide de a un audio por pestaña, con prioridad para lo que se está diciendo; la intro de "Tu situación" se precarga apenas llega la ruta.

## Privacidad (§10)

- No se guarda el relato, la voz ni la foto. El token de sesión vive solo en memoria.
- La **ubicación vive solo en memoria** mientras la página está abierta; no va a `localStorage` ni a
  cookies. En el navegador quedan solo "letra grande" y las casillas del checklist.
- Junto a la caja de texto: "Tu voz la transcribe tu navegador (en Chrome, el servicio de Google);
  nosotros solo recibimos el texto. Si prefieres, escribe." La caja de texto siempre está a la vista.
- Sin reconocimiento de voz (Firefox) se ocultan el micrófono del chat y los de la landing.
- La lectura en voz alta prefiere una voz local del teléfono (`localService`); la de Google solo si no hay otra.
- `Referrer-Policy: no-referrer` (en `vercel.json`). Sin cabeceras propias ni rastreo hacia la API.
- Compartir la ruta manda las puertas y la sede, nunca el relato.
