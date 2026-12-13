# Contrato del front (apps/web) con la API

Qué envía el front, qué espera recibir y qué hace con cada mensaje. Es la otra mitad de
`docs/contrato-api.md` (versión **1.4.0**). Los tipos están en `apps/web/src/api/protocol.ts` y siguen
a los modelos Pydantic de `apps/api/app/schemas`. Si el backend cambia un campo, se actualizan los dos.

Revisado el 13 de diciembre de 2026 contra `https://ciudadania-api.vercel.app` (contrato 1.4.0, todos
los servicios en la nube).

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
  "codigo_dane": "05001"                    // o "lat" y "lon"; solo si la persona eligió ubicación
}
```

| Campo | Cuándo | De dónde sale |
|---|---|---|
| `text` | Siempre | Lo que escribió o dictó la persona (máx. 4.000, la caja lo limita). No se guarda en el navegador. |
| `answers` | Al responder una pregunta | El botón que tocó o lo que dijo (una respuesta). "¿En qué municipio vive?" no se le pregunta: si es la única, el front responde `["No sé"]`. |
| `via` | Siempre | `texto` al escribir o tocar un botón; `voz_tiempo_real` al dictar. |
| `session_token` | Desde el segundo turno | El último `session` recibido (solo en memoria). |
| `codigo_dane` o `lat`/`lon` | Si hay ubicación | La hoja "¿Dónde vives?". Al cambiarla con una tarjeta en pantalla, se repite la consulta en segundo plano para traer la sede. |
| `foto` | **No se envía** | El botón de foto muestra la imagen solo en el teléfono. |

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
| `normas`, `notas`, `fuentes`, `estado_validacion` | "¿Por qué esta puerta?", normas desplegables y "¿De dónde sale esta ruta?". |
| `sede.telefono` | Texto del teléfono, tal como llega. |
| `sede.telefonos[0].tel_url` | Botón "Llamar" (con la extensión tras la coma). Si `telefonos` viene vacía, no hay botón. En computador, abre una ventana con el número para copiarlo. |
| `sede.correo_url`, `sede.como_llegar` | Correo; "Cómo llegar" en transporte público y otras rutas (a pie, carro, bicicleta, Waze). La `nota` de precisión va antes de los botones. |
| `sede.nota`, `sede.fuente` | Debajo de la sede. |
| `aviso` | Pie de las pantallas de resultado. |
| Sin usar todavía | `preguntas`, `documento`, `sede.vcard`, `telefonos[].whatsapp_url`, `en_linea` de `otras_puertas`. |

Campos opcionales que el front acepta y la API no manda: `tipo_ruta` y `explicacion`. Si no llegan, el
front usa lo de arriba. Con datos de ejemplo (sin `telefonos`), el front normaliza el teléfono con
`src/lib/telefono.ts` (plan de la CRC).

## Preguntas de seguimiento (continuar la conversación)

Con la ruta ya mostrada, la persona puede seguir preguntando, por voz o por texto, desde el chat, desde "Tu situación" y desde "Tus puertas" (botón **Pregúntame** junto al título y botón **Volver al chat**). Todo queda en la misma conversación del asistente, que se mantiene en memoria al cambiar de pantalla.

- **Hoy (sin endpoint):** `src/chat/seguimiento.ts` responde en el navegador solo con los campos de la tarjeta (`que_llevar`, `sede`, `conciliacion_previa`/`requisito_previo`/`conciliacion`, `plazo`, `abogado`, `en_linea`, `otras_puertas`, `si_no_hay_acuerdo`, `normas`, `primera_puerta[].que_atiende`/`rol`). Si el dato no está, lo dice; si la pregunta no encaja, ofrece "Es otro problema: buscar ruta", que manda un turno nuevo a `/v1/chat/stream`. No se usa IA ni se inventa contenido.
- **Cuando exista el endpoint:** `src/api/seguimiento.ts` lo llama si `VITE_SEGUIMIENTO_API=true` (y la API real está activa). Propuesta, pendiente del contrato del backend:
  - `POST /v1/chat/seguimiento` con `{ pregunta, submateria_id, session_token?, via? }`
  - Respuesta `{ texto, seccion? }`, donde `seccion` es `sede`, `checklist`, `conciliacion`, `puertas` o `explicacion` (para llevar a esa parte de la pantalla).
  - No se envía el relato ni la tarjeta. Si responde con error o tarda más de 12 s, el front responde con la tarjeta.
- Las respuestas se leen en voz alta cuando la persona preguntó por voz (`via: "voz_tiempo_real"`).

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
