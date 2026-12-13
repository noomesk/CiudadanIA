# Contrato del front (apps/web) con la API

Qué envía el front, qué espera recibir y qué hace con cada mensaje. Es la otra mitad del contrato del
backend: `GET /openapi.json` (versión **1.2.0**) y `docs/secuencia-backend.md` en la rama `feat/backend`.
Los tipos están en `apps/web/src/api/protocol.ts` y deben seguir a los modelos Pydantic de
`apps/api/app/schemas`. Si el backend cambia un campo, se actualizan los dos archivos.

Verificado el 13 de diciembre de 2026 contra `https://ciudadania-api.vercel.app` (todos los
servicios en la nube, `GET /v1/servicios` en 200).

## Configuración

| Variable | Valor | Efecto |
|---|---|---|
| `VITE_USE_MOCK` | sin definir o distinto de `false` | Datos de ejemplo (`src/mocks/mockStream.ts`), sin red. Aparece la franja "Maqueta con datos de ejemplo". |
| `VITE_USE_MOCK` | `false` | Usa la API real. |
| `VITE_API_URL` | `https://ciudadania-api.vercel.app` (nube) o `http://localhost:8000` (local) | Base de la API. |

Arranque contra la nube, sin configurar el backend:

```bash
cd apps/web
VITE_USE_MOCK=false VITE_API_URL=https://ciudadania-api.vercel.app npx vite --port 5175
```

La API responde CORS con `Access-Control-Allow-Origin: *`, así que funciona desde cualquier puerto.

## Transporte

El front usa **SSE**: `POST /v1/chat/stream` con `fetch` y `ReadableStream`, porque `EventSource` no
admite POST (`src/api/sse.ts`). Cada evento es una línea `data: <ServerMessage>` y una línea en blanco.
El WebSocket (`/v1/ws`, `src/api/ws.ts`) está listo pero el chat no lo usa: la voz se transcribe en el
navegador (Web Speech, es-CO) y llega a la API como texto.

## Lo que envía el front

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

| Campo | Cuándo lo manda | De dónde sale |
|---|---|---|
| `text` | Siempre | Lo que escribió o dictó la persona. No se guarda en el navegador ni en analítica. |
| `answers` | Al responder una pregunta | El botón que tocó o lo que dijo. La pregunta "¿En qué municipio vive?" no se le hace a la persona: si es la única, el front responde `["No sé"]`. |
| `via` | Siempre | `texto` al escribir o tocar un botón; `voz_tiempo_real` al dictar. Con voz el backend redacta más corto. |
| `session_token` | Desde el segundo turno | El evento `session` del turno anterior. |
| `codigo_dane` o `lat`/`lon` | Si hay ubicación | La hoja "¿Dónde vives?". Al cambiarla con una tarjeta en pantalla, el front repite la consulta en segundo plano para traer la sede. |
| `foto` | **Todavía no** | El botón de foto del chat muestra la imagen solo en el teléfono. El backend ya acepta `{mime, base64}` (máx. 1,5 MB). |

### `POST /v1/session/delete`

`{"session_token": "…"}`. Se llama al cerrar el chat, al empezar de nuevo y al ir a "Elegir el tema".
Si no hay red, la sesión vence sola en 2 horas.

## Lo que espera recibir y qué hace con cada mensaje

| Mensaje | Qué hace el front |
|---|---|
| `session` | Guarda `session_token` en memoria (nunca en `localStorage`). |
| `status` | Muestra `text` bajo la esfera mientras espera ("Estoy buscando en las rutas…"). Sin `status`, rota sus propios textos. |
| `clarifying_question` | Muestra la primera pregunta con botones de opción (si es del tipo "¿X o Y?") y "No sé". El turno termina con `done`. |
| `route_card` | Guarda la tarjeta. Si es emergencia, muestra las líneas primero; si no, pregunta "Entiendo: tu caso es sobre X. ¿Es eso?". |
| `token` | Acumula el texto en "Te lo explicamos" (pantalla Tus puertas). Llega después de la tarjeta. |
| `error` | Muestra `message` tal cual con "Intentar de nuevo" y "Elegir el tema yo". |
| `done` | Termina el turno. Siempre llega una vez y es el último. |
| `transcript_partial` / `transcript_final` | Solo por WebSocket; el chat no los usa. |
| Cualquier otro tipo | Se ignora. |

Si la conexión falla antes de `done`, el front muestra "No pudimos conectarnos. Revisa tu conexión o
usa el modo guiado."

## Campos de la tarjeta (`RouteCard`) que usa la interfaz

| Campo | Dónde se ve |
|---|---|
| `submateria`, `rama`, `certeza` | Confirmación en el chat y la tarjeta "Tu situación". |
| `emergencia.lineas`, `remitir_a_persona` | Franja roja fija con enlaces `tel:` y "Habla con una persona". |
| `paso_previo`, `primera_puerta`, `otras_puertas`, `si_no_hay_acuerdo` | "Tus puertas". La forma (una, alternativas, paso a paso, al mismo tiempo, persona) se deduce de estos campos si no llega `tipo_ruta`. |
| `primera_puerta[].nombre` | Nombre de cada puerta. `rol`, `que_atiende` y `norma` llegan pero aún no se muestran. |
| `conciliacion_previa` | Etiqueta "¿Hay que conciliar antes?". Valores: `requisito`, `opcional`, `depende`, `no aplica`, `no se concilia` o una frase de una regla. El código nunca se muestra crudo. |
| `requisito_previo` | Detalle bajo "¿Hay que conciliar antes?". |
| `abogado`, `plazo` | "¿Necesitas abogado?" y "Plazos" en el checklist. |
| `que_llevar` | Checklist con casillas (se recuerdan en el teléfono por tema). |
| `normas`, `notas`, `fuentes`, `estado_validacion` | "¿Por qué esta puerta?", normas desplegables y "¿De dónde sale esta ruta?". |
| `sede` | Solo si es del municipio que eligió la persona (o trae `distancia_km` con GPS). Si no, se le pregunta dónde está. |
| `aviso` | Pie de las pantallas de resultado. |
| `tipo`, `documento`, `preguntas`, `sede.mapa_url`, `sede.correo` | Llegan pero aún no se muestran. |

Campos opcionales que el front acepta y el backend todavía no manda: `tipo_ruta` y `explicacion`
(tablas del equipo de Derecho de la maqueta del flujo). Si no llegan, el front usa lo de arriba.

## Reglas que el front respeta

- Las puertas, normas y requisitos salen de la tarjeta; el front no los inventa ni los cambia.
- No se guarda el relato, la voz ni la foto. En el navegador solo quedan las preferencias (ubicación,
  letra grande) y las casillas del checklist.
- Compartir la ruta manda las puertas y la sede, nunca el relato.
