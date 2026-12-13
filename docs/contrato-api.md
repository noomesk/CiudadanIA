# Contrato de la API · versión 1.12.0

Guía para integrar el front con el backend (`apps/api`): cada endpoint, cada mensaje, la tarjeta de ruta, el manejo de errores y los flujos completos con ejemplos reales de producción.

- **Fuente de verdad técnica:** `contracts/openapi.json`, generado desde los modelos Pydantic con `scripts/exportar_contrato.py`. `apps/api/tests/test_contract.py` falla si el código cambia y el archivo no. Este documento explica ese archivo; si alguna vez no coinciden, manda el OpenAPI y este documento se corrige.
- **Versión:** llega en el primer mensaje de cada turno (`session.version`) y en `info.version` del OpenAPI. Un cambio que rompe (quitar un mensaje o un campo, o volver obligatorio algo que no lo era) sube la versión mayor; agregar un mensaje o un campo sube la menor. **El cliente debe ignorar los mensajes y campos que no conozca.**

## Índice

1. [Inicio rápido](#1-inicio-rápido)
2. [Conceptos](#2-conceptos)
3. [Conexión: URL, orígenes, arranque en frío y límites](#3-conexión-url-orígenes-arranque-en-frío-y-límites)
4. [Endpoints](#4-endpoints)
5. [Mensajes del servidor](#5-mensajes-del-servidor)
6. [Reglas del turno](#6-reglas-del-turno-ws-y-sse)
7. [La tarjeta (`RouteCard`)](#7-la-tarjeta-routecard)
8. [Manejo de errores](#8-manejo-de-errores)
9. [Flujos completos con ejemplos](#9-flujos-completos-con-ejemplos)
10. [Privacidad: lo que el front debe cuidar](#10-privacidad-lo-que-el-front-debe-cuidar)
11. [Límites](#11-límites)
12. [Front de `main` frente al contrato: pendientes](#12-front-de-main-frente-al-contrato-pendientes)
13. [Rendimiento medido](#13-rendimiento-medido)
14. [Cambios, fuentes de verdad y cómo cambiar el contrato](#14-cambios-fuentes-de-verdad-y-cómo-cambiar-el-contrato)

---

## 1. Inicio rápido

```bash
# apps/web/.env
VITE_API_URL=https://ciudadania-api.vercel.app
VITE_USE_MOCK=false        # sin esto, el front de main usa datos de ejemplo y no llama a la API
```

1. Al abrir la app: `fetch(API_URL + "/health")` sin esperar la respuesta (calienta la instancia, ver §3.3).
2. Para cada consulta: `POST /v1/chat/stream` (SSE) o un mensaje `text` por el WebSocket `/v1/ws`.
3. Pinte `status` como avance, la `route_card` en cuanto llegue, concatene los `token` como explicación y deje de cargar con `done`.
4. Si llega `clarifying_question`, muestre las preguntas y reenvíe **el mismo relato** con `answers`.
5. Si llega `error`, muestre `message` tal cual; con `fallback: "guided_mode"`, ofrezca el modo guiado.

Tipos TypeScript desde la API desplegada: en `apps/web`, `VITE_API_URL=https://ciudadania-api.vercel.app npm run gen:api` (escribe `src/api/schema.d.ts`).

## 2. Conceptos

| Concepto | Qué es |
|---|---|
| **Sesión** | Un token anónimo (`session_token`, ~32 caracteres) que crea **siempre el servidor**. Sirve para el límite de consultas y para borrar la sesión. Vive 2 horas sin uso (Redis). No está ligado a ninguna identidad y nunca guarda el relato. Si el cliente envía un token que no existe o expiró, el servidor crea uno nuevo y lo devuelve en `session`: el cliente siempre guarda el último que recibió. |
| **Turno** | Una consulta y su respuesta: empieza con `session` (SSE) o con el envío de `text` (WS) y **termina siempre con `done`**. |
| **Relato** | Lo que cuenta la persona (`text`, hasta 4.000 caracteres), opcionalmente con una foto de un documento. |
| **Tarjeta** (`route_card`) | La respuesta estructurada: a qué autoridad acudir primero, por qué, qué llevar, qué hacer antes, sede y canales. **Sale de la taxonomía y de reglas, nunca de la IA.** |
| **Explicación** (`token`) | Texto en lenguaje sencillo que explica la tarjeta, en trozos que se concatenan. Lo redacta la IA con los datos de la tarjeta y lo revisa un verificador. |
| **Aclaración** (`clarifying_question`) | Cuando falta un dato para decidir la ruta. Cierra el turno sin tarjeta. |
| **Canal** | SSE (`POST /v1/chat/stream`, un turno por petición) o WebSocket (`/v1/ws`, muchos turnos por conexión). Los mensajes del servidor son **los mismos** en los dos. |

**Orientar, no asesorar.** La API dice a qué puerta tocar y por qué; no da asesoría legal. El campo `aviso` de la tarjeta se muestra siempre.

## 3. Conexión: URL, orígenes, arranque en frío y límites

### 3.1 URLs

| | Producción | Local |
|---|---|---|
| HTTP | `https://ciudadania-api.vercel.app` | `http://localhost:8000` |
| WebSocket | `wss://ciudadania-api.vercel.app/v1/ws` | `ws://localhost:8000/v1/ws` |
| Documentación interactiva | https://ciudadania-api.vercel.app/docs | http://localhost:8000/docs |
| OpenAPI | https://ciudadania-api.vercel.app/openapi.json | http://localhost:8000/openapi.json |

`src/api/ws.ts` del front convierte `http(s)` en `ws(s)` a partir de `VITE_API_URL`.

### 3.2 Orígenes, CORS y autenticación

- **No hay autenticación ni cookies.** La API es pública y anónima.
- **En producción se acepta cualquier origen** (`ALLOWED_ORIGINS=*`): CORS responde `Access-Control-Allow-Origin: *` y el WebSocket acepta cualquier `Origin`.
- CORS permite los métodos `GET` y `POST` y la cabecera `Content-Type`. **No envíe cabeceras propias** (por ejemplo `Authorization` o `X-Algo`): el navegador las bloquearía en la comprobación previa.
- Si en el futuro se limita `ALLOWED_ORIGINS`, un origen no permitido recibe **HTTP 403** al abrir el WebSocket (el navegador lo reporta como `close` con código 1006) y las respuestas HTTP llegan sin cabecera CORS.

### 3.3 Arranque en frío y cómo calentar

Vercel apaga la instancia tras ~5 minutos sin tráfico. **La primera petición en frío tarda ~4 s más** (medido el 13-dic-2026; caliente, `/health` responde en ~0,35 s).

- **El front llama `GET /health` al abrir la app, sin esperar la respuesta.** Mientras la persona escribe o habla, la instancia arranca.
- Para demos: `scripts/mantener_caliente.sh` (llama `/health` cada 4 min). Más opciones en `docs/despliegue.md`.

### 3.4 Límites de uso y tiempos

| | Producción |
|---|---|
| Consultas por minuto por sesión | 60 |
| Consultas por minuto por IP | 240 (IP real de `x-forwarded-for`; solo se usa con hash) |
| Duración máxima de un turno | 55 s (las fuentes externas tienen 30 s; si no responden, llega `tipo: "mas_cercano"`) |
| Duración máxima de una conexión WebSocket | **300 s** (límite de Vercel; ver §4.5.5) |
| Preguntas de seguimiento (`/v1/explicar`) | 20 por minuto por IP |
| Tamaño máximo de una petición HTTP | 4,5 MB (límite de Vercel; la foto ya está limitada a 1,5 MB) |

## 4. Endpoints

| Método y ruta | Para qué | Respuestas |
|---|---|---|
| [`GET /health`](#41-get-health) | Calentar la instancia y ver qué está configurado | 200 |
| [`GET /health/deep`](#42-get-healthdeep) | Probar de verdad cada servicio externo | 200 / 503 |
| [`GET /v1/servicios`](#43-get-v1servicios) | Estado de cada servicio en la nube | 200 / 503 |
| [`POST /v1/chat/stream`](#44-post-v1chatstream-sse) | Una consulta con respuesta en streaming (SSE) | 200 stream / 422 |
| [`WS /v1/ws`](#45-websocket-v1ws) | Conversación por WebSocket (texto y voz) | 101 / 403 |
| [`POST /v1/session/delete`](#46-post-v1sessiondelete) | Borrar la sesión anónima | 200 / 422 |
| [`GET /v1/offices`](#47-get-v1offices) | Sedes de una puerta cerca de la persona | 200 / 404 / 422 |
| [`GET /v1/voz/estado`](#48-voz-get-v1vozestado-y-post-v1voz) | ¿Está disponible la lectura en voz alta? | 200 |
| [`POST /v1/voz`](#48-voz-get-v1vozestado-y-post-v1voz) | Leer en voz alta el texto de una respuesta (audio) | 200 audio / 422 / 429 / 503 |
| [`POST /v1/explicar`](#49-post-v1explicar-preguntas-de-seguimiento) | Seguir conversando sobre la ruta ya entregada ("no entiendo qué es conciliar") | 200 / 422 / 429 / 503 |
| [`GET /v1/publico/metricas/*`](#410-métricas-ciudadanas-públicas-1120) | Métricas abiertas y agregadas (sin clave, CORS abierto). **No las usa el chat** | 200 / 422 / 429 / 503 |
| [`POST /v1/metricas/eventos`](#410-métricas-ciudadanas-públicas-1120) | El front reporta un clic en el mapa o en una sede, "Tus puertas" o una llamada | 202 / 403 / 422 / 429 |
| `GET /docs`, `GET /openapi.json` | Documentación interactiva y esquema | 200 |
| `GET /monitor` | Tablero interno (HTTP Basic). **No es para el front**; está fuera del contrato | 200 / 401 / 404 |

### 4.1 `GET /health`

Responde rápido y sin llamar servicios externos. Úselo para **calentar** la instancia al abrir la app y como chequeo básico.

```json
{
  "status": "ok",
  "llm_provider": "anthropic",
  "stt_provider": "mock",
  "db_backend": "postgres",
  "sessions": "redis",
  "embeddings": "voyage",
  "jev": true,
  "croma": true,
  "taxonomy_version": "2026-12-12",
  "submaterias": 71,
  "offices": 25511,
  "rules_version": "d2e6c2bfd1bc"
}
```

El front no necesita leer el cuerpo. Si falla la red o no es 200, no bloquee la app: la primera consulta reintentará el arranque.

### 4.2 `GET /health/deep`

Llama de verdad a Redis, Postgres, Voyage, Anthropic, Jev, Croma y ClickHouse (el resultado se guarda 60 s). **200** si todos responden; **503** con el mismo cuerpo si alguno falla.

```json
{
  "status": "ok",
  "checks": {
    "redis":    {"status": "ok", "ms": 2337, "detail": "ping"},
    "postgres": {"status": "ok", "ms": 2283, "detail": "891 documentos, 8 casos verificados"},
    "anthropic":{"status": "ok", "ms": 2477, "detail": "claude-haiku-5-5, claude-sonnet-5-5"}
  }
}
```

`status`: `ok` o `degraded`; cada `checks.*.status`: `ok`, `error` u `off`. Es para diagnóstico, no para el flujo de la persona.

### 4.3 `GET /v1/servicios`

Estado de cada servicio sin URLs, llaves ni textos de error. **200** si todo está en la nube, responde y no usó su alternativa local en los últimos 5 minutos; si no, **503** con el mismo cuerpo.

```json
{
  "status": "ok",
  "todos_en_nube": true,
  "activo_hace_s": 13,
  "servicios": {
    "postgres":   {"fuente": "nube", "estado": "ok", "ms": 1713, "usos": 1, "respaldos": 0, "ultimo_respaldo_hace_s": null},
    "clickhouse": {"fuente": "nube", "estado": "ok", "ms": 309,  "usos": 1, "respaldos": 0, "ultimo_respaldo_hace_s": null}
  }
}
```

| Campo | Valores |
|---|---|
| `status` | `ok` o `degradado` |
| `servicios.*.fuente` | `nube`, `local` (alternativa local) o `apagado` |
| `servicios.*.estado` | `ok`, `error` u `off` |
| `usos` / `respaldos` | Veces que se usó el servicio o su alternativa local desde que arrancó la instancia |

Útil para una pantalla de estado o antes de una demo. `degradado` no impide responder: la API sigue con la alternativa local.

### 4.4 `POST /v1/chat/stream` (SSE)

Una consulta por petición; la respuesta es un stream de eventos. **Es el canal más simple y no tiene el corte de 300 s del WebSocket.**

#### Petición

`Content-Type: application/json` (UTF-8).

```json
{
  "text": "Mi arrendador no me quiere devolver el depósito del apartamento",
  "codigo_dane": "11001",
  "session_token": "kvJOQVl-Gl9xs4dZn5jzEaxYbD9_tzQR",
  "via": "texto"
}
```

| Campo | Tipo | Obligatorio | Reglas |
|---|---|---|---|
| `text` | string | Sí, o `foto` | Hasta 4.000 caracteres |
| `foto` | `{mime, base64}` | Sí, o `text` | `mime`: `image/jpeg`, `image/png` o `image/webp`. Hasta 1,5 MB ya decodificada. Se lee y se descarta |
| `codigo_dane` | string | No | 5 dígitos (municipio). Mejora la sede y los centros de conciliación |
| `lat`, `lon` | number | No | Dentro de Colombia (lat −5 a 14, lon −82 a −66). Si vienen, la sede es la más cercana con distancia |
| `session_token` | string | No | El último recibido en `session`. Sin él, el servidor crea uno |
| `answers` | string[] | No | Hasta 3. Respuestas a una `clarifying_question` (ver §6 regla 3) |
| `hechos` | string[] | No | Hasta 12. Datos del caso que el front ya conoce, como `"clave=valor"` (p. ej. `estado_vinculo=casados`, `hijos_menores=si`, `anos_convivencia=3`). Las claves son las de `data/entiapp/reglas.json`. Ganan sobre lo que la API saca del relato. Lo que no tenga la forma `clave=valor` se ignora. También va en el mensaje WS `text` |
| `via` | string | No | `texto` (por defecto), `nota_voz` o `voz_tiempo_real`. En voz la respuesta es corta y empieza con una frase inmediata (§6 regla 7) |

#### Respuesta

`200`, `Content-Type: text/event-stream`. Cada evento es una línea `data: <JSON>` seguida de una línea en blanco:

```
data: {"type":"session","session_token":"kvJOQVl-Gl9xs4dZn5jzEaxYbD9_tzQR","version":"1.11.0"}

data: {"type":"status","stage":"recibido","text":"Con mucho gusto. Ya estoy revisando su caso."}

data: {"type":"route_card","card":{...}}

data: {"type":"token","text":"Esto es lo que corresponde a su caso.\n\n"}

data: {"type":"done"}

```

- El **primer** evento es siempre `session`; el **último**, siempre `done`.
- No hay `id:`, `event:` ni comentarios: solo `data:`.
- `EventSource` no admite `POST`: use `fetch` y lea `res.body` (así lo hace `apps/web/src/api/sse.ts`).

```ts
const res = await fetch(`${API_URL}/v1/chat/stream`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
  signal: abort.signal,                     // para cancelar (otra consulta, 60 s sin done…)
});
if (!res.ok) {                              // 422: el cuerpo es JSON, no un stream (ver §8.1)
  const err = await res.json().catch(() => null);
  throw new HttpError(res.status, err);
}
const reader = res.body!.pipeThrough(new TextDecoderStream()).getReader();
let buf = "";
for (;;) {
  const { value, done } = await reader.read();
  if (done) break;
  buf += value;
  let i;
  while ((i = buf.indexOf("\n\n")) !== -1) {
    const line = buf.slice(0, i); buf = buf.slice(i + 2);
    if (line.startsWith("data: ")) onEvent(JSON.parse(line.slice(6)));
  }
}
// Si el stream terminó sin "done", trátelo como corte de red (ver §8.3).
```

#### Errores HTTP

| Código | Cuándo | Cuerpo |
|---|---|---|
| 422 | Sin `text` ni `foto` | `{"detail":[{"type":"value_error","loc":["body"],"msg":"Value error, Falta el relato o la foto",…}]}` |
| 422 | `text` de más de 4.000 caracteres, más de 3 `answers`, `codigo_dane` sin 5 dígitos, `lat`/`lon` fuera de Colombia, `mime` no permitido | `{"detail":[{"type":"string_too_long","loc":["body","text"],"msg":"String should have at most 4000 characters",…}]}` |
| 422 | El cuerpo no es JSON válido o no está en UTF-8 | `{"detail":"There was an error parsing the body"}` |
| 413 | Petición de más de 4,5 MB (Vercel) | Página de error de Vercel |
| 5xx | Caída de la plataforma (no de la API: la API responde con `error` dentro del stream) | Variable |

Los errores **dentro** del turno (IA caída, foto ilegible, límite de consultas…) no son errores HTTP: llegan como mensaje `error` dentro del stream con `200` (ver §8.2).

### 4.5 WebSocket `/v1/ws`

Una conexión para muchos turnos. Mismos mensajes del servidor que SSE, más el ciclo de sesión.

#### 4.5.1 Mensajes del cliente

Cada mensaje es un JSON de texto con `type`:

| `type` | Campos | Para qué |
|---|---|---|
| `start_session` | `session_token?` (el último recibido), `mode?`: `text` (por defecto) o `voice` | Abre o retoma la sesión. **Debe ser el primer mensaje.** Con `mode: "voice"`, todas las respuestas de la conexión son para escuchar |
| `location` | `lat` + `lon`, o `codigo_dane` | Ubicación para **esta conexión** (no sobrevive a una reconexión). Opcional |
| `text` | `text?`, `foto?`, `answers?`, `via?` | Una consulta (mismas reglas que el cuerpo de SSE). Inicia un turno |
| `delete_session` | — | Borra la sesión; responde `session_deleted` |
| `audio_chunk` / `audio_end` | `data` (base64), `seq` | **No usar en producción**: el reconocimiento de voz del servidor está en modo simulado (`stt_provider: "mock"`) y devolvería una transcripción falsa. La voz se reconoce en el navegador (Web Speech) y se envía como `text` con `via: "voz_tiempo_real"` o `"nota_voz"` |

#### 4.5.2 Ciclo

```
cliente  → start_session {session_token?, mode?}
servidor → session {session_token, version}
cliente  → location {lat, lon} | {codigo_dane}            (opcional)
cliente  → text {text?, foto?, answers?, via?}
servidor → status* → route_card → status → token* → done   (respuesta)
         | status* → clarifying_question → done           (falta un dato)
         | status? → error → done                         (no se pudo)
cliente  → text …                                          (otro turno, misma conexión)
cliente  → delete_session
servidor → session_deleted
```

- **Un turno a la vez.** Espere `done` antes de enviar otro `text`; los mensajes enviados durante un turno se procesan cuando termina.
- Un mensaje que no cumple el contrato responde `error` con `bad_message` y **la conexión sigue abierta**.
- `text` antes de `start_session` responde `error` con `no_session`.
- Después de `delete_session` la conexión sigue abierta pero sin sesión: para otra consulta, envíe `start_session` (sin token).

#### 4.5.3 Ejemplo

```ts
const ws = new WebSocket(API_URL.replace(/^http/, "ws") + "/v1/ws");
ws.onopen = () => {
  ws.send(JSON.stringify({ type: "start_session", session_token: saved ?? undefined, mode: "text" }));
  if (ubicacion) ws.send(JSON.stringify({ type: "location", codigo_dane: "11001" }));
};
ws.onmessage = (e) => {
  const msg = JSON.parse(e.data);
  if (msg.type === "session") saved = msg.session_token;   // guarde siempre el último
  else onEvent(msg);                                         // status, route_card, token, error, done…
};
ws.send(JSON.stringify({ type: "text", text: "Mi expareja no paga la cuota de alimentos", via: "texto" }));
```

#### 4.5.4 Cierres

| Evento | Causa | Qué hacer |
|---|---|---|
| No abre: HTTP 403 (en el navegador, `close` 1006) | Origen no permitido (hoy no pasa en producción: se acepta cualquiera) | Revisar `ALLOWED_ORIGINS` |
| `close` tras ~300 s | Límite de duración de Vercel | Reconectar (§4.5.5) |
| `close` 1006 en cualquier momento | Red, despliegue nuevo o reinicio de la instancia | Reconectar (§4.5.5) |

#### 4.5.5 Duración de la conexión y reconexión

- **Vercel cierra toda conexión WebSocket a los 300 s** (máximo del plan Hobby), aunque haya actividad. También puede cerrarse por un despliegue nuevo o una falla de red.
- Al cerrarse, el cliente **reconecta con espera creciente** (1 s, 2 s, 4 s… máximo 30 s) y envía `start_session` **con el mismo `session_token`**. La sesión vive en Redis 2 horas, así que el servidor la reconoce y devuelve el mismo token. Si expiró, llega otro: el cliente lo reemplaza.
- Si había `location`, se envía otra vez después de reconectar.
- **Un turno en curso no se recupera** si la conexión se cae antes de `done`: reenvíe el último `text` tras reconectar, o muestre el error y ofrezca reintentar. Para no perder turnos, reconecte de forma preventiva cuando la conexión lleve ~280 s abierta y no haya un turno en curso.
- Si el WebSocket no abre después de 3 intentos, use `POST /v1/chat/stream`: es el mismo turno y los mismos mensajes, sin este límite.

```ts
let delay = 1000, openedAt = 0;
function connect() {
  const ws = new WebSocket(WS_URL);
  ws.onopen = () => { delay = 1000; openedAt = Date.now(); ws.send(JSON.stringify({ type: "start_session", session_token: saved })); };
  ws.onclose = () => {
    if (turnoEnCurso) reenviarUltimoTexto = true;
    setTimeout(connect, delay); delay = Math.min(delay * 2, 30000);
  };
}
// Cada 10 s: si Date.now() - openedAt > 280_000 y no hay turno en curso, ws.close() para reconectar limpio.
```

### 4.6 `POST /v1/session/delete`

Borra la sesión anónima (el límite de consultas y el token). El relato nunca se guarda, así que no hay más que borrar.

```json
// petición
{ "session_token": "kvJOQVl-Gl9xs4dZn5jzEaxYbD9_tzQR" }
// respuesta 200 (también si el token no existía)
{ "type": "session_deleted" }
```

422 si falta `session_token` o tiene más de 200 caracteres. Úselo en "Borrar mi conversación" o "Salir rápido"; después, borre también lo que el front guarde localmente (§10).

### 4.7 `GET /v1/offices`

Sedes de una puerta (autoridad) cerca de la persona. La tarjeta ya trae la sede más cercana de la primera puerta (`card.sede`); este endpoint sirve para **otras puertas**, para "ver más sedes" o para un mapa.

| Parámetro | Tipo | Por defecto | Reglas |
|---|---|---|---|
| `codigo` | string | `PER` | Código de puerta de la taxonomía (`COM`, `INS`, `PER`, `CC`, `ICBF`, `JCM`, `NOT`, `COLP`…): el `codigo` de un `Door` de la tarjeta |
| `lat`, `lon` | number | — | Dentro de Colombia. Con los dos: las `limit` más cercanas, con `distancia_km` |
| `codigo_dane` | string | — | 5 dígitos. Sin `lat`/`lon`: una sede del municipio (sin distancia) |
| `limit` | int | 3 | 1 a 10 (solo con `lat`/`lon`) |

```http
GET /v1/offices?codigo=COM&lat=4.65&lon=-74.06&limit=1
```

```json
[{
  "nombre": "COMISARÍA DE FAMILIA DE CHAPINERO",
  "tipo": "COM",
  "direccion": "CL 45 No 13-16PS 2 CASA DE JUSTICIA",
  "telefono": "3808331 EXT 67520/21/22",
  "horario": "Lunes a Viernes 8:00 a.m. a 6:00 p.m.",
  "municipio": "BOGOTÁ",
  "distancia_km": 0.2,
  "fuente": "data/geo/salida/matriz_puntos (id LA799, LegalApp (MinJusticia))",
  "nota": "",
  "correo": "dmartinezh@sdis.gov.co",
  "lat": 4.648954,
  "lon": -74.061462,
  "mapa_url": "https://www.google.com/maps/search/?api=1&query=4.648954%2C-74.061462"
}]
```

| Respuesta | Cuándo | Cuerpo |
|---|---|---|
| 200 `[]` | Con `codigo_dane`, el municipio no tiene sede de esa puerta | Lista vacía: muestre "No encontramos una sede en su municipio" y los canales en línea de la puerta |
| 404 | `codigo` desconocido | `{"detail":"Sin sedes para el código XYZ"}` |
| 422 | Sin `lat`+`lon` ni `codigo_dane`, o fuera de rango | `{"detail":"Envía lat y lon, o codigo_dane"}` o el detalle de validación |

Los campos de `Office` están en §7.4.

### 4.8 Voz: `GET /v1/voz/estado` y `POST /v1/voz`

Lectura en voz alta de la respuesta **en español** con una voz neural generada en un PC del equipo con GPU (VoiceStudio/OmniVoice, detrás de un túnel). **Es opcional**: si el PC está apagado, `POST /v1/voz` responde 503 y la app sigue igual con la voz del navegador (`speechSynthesis`). La voz no cuenta en `/v1/servicios` ni en `/health/deep`.

**Voz por región.** Cada `route_card` trae `habla`: la región aproximada por la forma de hablar de la persona (`neutro`, `rolo`, `cundiboyacense`, `paisa`, `costeno`, `santandereano`, `valluno`, `pastuso`, `llanero`). Mándela en `POST /v1/voz` y el servidor elige la voz de esa región; si esa región no tiene voz propia, usa la colombiana neutra. El front no decide voces: se configuran en el servidor (`VOZ_VOCES`). **Hoy (13-dic-2026)** todas usan la voz por defecto del motor, en español con acento de España; las voces colombianas se activan en el servidor cuando estén grabadas, sin cambios en el front. Mande `habla` desde ya.

`GET /v1/voz/estado` (consulta guardada 30 s; nunca devuelve la URL del PC ni los perfiles de voz):

```json
{"disponible": true, "ms": 180, "max_caracteres": 1500, "formato": "mp3", "regiones": ["neutro"]}
```

`POST /v1/voz` con `{"texto": "…", "habla": "paisa", "session_token": "…"}` (solo `texto` es obligatorio) devuelve el audio en el cuerpo (`audio/mpeg`):

| Código | Cuándo | Qué hacer |
|---|---|---|
| 200 | Audio listo | Reproducirlo |
| 422 | Texto vacío, de más de `max_caracteres` o `habla` desconocida | Partir la respuesta por párrafos; mandar `habla` tal como llegó |
| 429 | Más de 10 audios por minuto desde la misma IP, o 40 entre todas | Leer con la voz del navegador |
| 503 | PC apagado, túnel caído o sin configurar | Leer con la voz del navegador |

- Mande **solo el texto de la respuesta** (lo que dice la app), nunca el relato de la persona: el texto viaja al PC del equipo.
- **Tiempos:** 2 a 3 s para una respuesta corta. Justo después de reiniciar el PC, el primer audio puede tardar hasta ~60 s (el servidor espera hasta 120 s). El front no debe esperar tanto: **si en 15 s no llegó, lea con la voz del navegador**.
- Si la persona toca "Detener" o empieza otra lectura, cancele el `fetch` y pause el audio.
- En modo de ejemplo (`VITE_USE_MOCK=true`) no llame a la API: use la voz del navegador.
- Safari solo deja reproducir audio creado dentro del clic: cree el `Audio` al tocar el botón y asígnele el `src` cuando llegue.

**Cambio sugerido en el front** (`apps/web/src/hooks/useSpeech.ts`, `useReadAloud`): misma interfaz (`supported`, `speaking`, `speak`, `cancel`) con `speak(texto, habla?)`. `speechSynthesis` queda como respaldo, tal como está hoy (`leerNativo` es el cuerpo actual de `speak`):

```ts
import { API_URL, USE_MOCK } from "../api/protocol";

const ESPERA_MAX_MS = 15_000;   // si el audio no llega en 15 s, lee la voz del navegador

export function useReadAloud() {
  const nativo = typeof window !== "undefined" && "speechSynthesis" in window;
  const neural = !USE_MOCK && typeof Audio !== "undefined";
  const [speaking, setSpeaking] = useState(false);
  const turno = useRef<AbortController | null>(null);
  const audio = useRef<HTMLAudioElement | null>(null);

  const parar = useCallback(() => {
    turno.current?.abort();
    turno.current = null;
    const a = audio.current;
    audio.current = null;
    if (a) { a.pause(); if (a.src.startsWith("blob:")) URL.revokeObjectURL(a.src); }
    if (nativo) window.speechSynthesis.cancel();
  }, [nativo]);

  const leerNativo = useCallback((text: string) => {
    if (!nativo) return setSpeaking(false);
    // … el código actual de speak: SpeechSynthesisUtterance es-CO, voz local, onend/onerror → setSpeaking(false)
  }, [nativo]);

  const speak = useCallback(async (text: string, habla?: string) => {
    parar();
    setSpeaking(true);
    if (!neural) return leerNativo(text);
    const c = new AbortController();
    turno.current = c;
    const a = new Audio();                 // dentro del clic (Safari)
    audio.current = a;
    const reloj = setTimeout(() => c.abort(), ESPERA_MAX_MS);
    try {
      const r = await fetch(`${API_URL}/v1/voz`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ texto: text.slice(0, 1500), habla }),
        signal: c.signal,
      });
      if (!r.ok) throw new Error(String(r.status));            // 422, 429 o 503
      a.src = URL.createObjectURL(await r.blob());
      clearTimeout(reloj);
      a.onended = () => { if (audio.current === a) { parar(); setSpeaking(false); } };
      a.onerror = a.onended;
      await a.play();
    } catch {
      clearTimeout(reloj);
      if (turno.current !== c) return;                         // lo detuvo la persona u otra lectura
      parar();
      leerNativo(text);                                        // respaldo: voz del navegador
    }
  }, [neural, parar, leerNativo]);

  const cancel = useCallback(() => { parar(); setSpeaking(false); }, [parar]);
  useEffect(() => parar, [parar]);
  return { supported: nativo || neural, speaking, speak, cancel };
}
```

Donde se llama: `voice.speak(speechSummary(card), habla)` en `chat/ruta.tsx` y `voice.speak(leer, habla)` en `chat/SituacionScreen.tsx`, con la `habla` del `route_card` que se está mostrando (sin ella, la voz neutra).

La voz por región, la velocidad y las etiquetas de estilo se ajustan en el servidor (`VOZ_VOCES`, `VOZ_VELOCIDAD`, `VOZ_INSTRUCCIONES`), sin cambiar el front.

**Una sola voz.** El servidor usa siempre el perfil fijo `co-neutro` con la misma semilla, y en el audio dice "opciones" en lugar de "puertas" (en pantalla no cambia). El front no debe mezclar voces: si `/v1/voz` responde 429, espere 1,5 s y repita una vez; si falla dos veces seguidas, use la voz del navegador por 2 minutos y luego vuelva a probar (`hooks/useSpeech.ts`).

### 4.9 `POST /v1/explicar` (preguntas de seguimiento)

Después de la tarjeta, la persona puede seguir preguntando en "Tu situación" y "Tus puertas": qué es una palabra, qué llevar, qué hacer primero, "explícamelo más fácil". Si la conversación va por voz, la app lee la respuesta y vuelve a escuchar. El modelo responde **solo con los datos de la tarjeta** que manda el front: no busca puertas nuevas, no da asesoría legal y no cita artículos. Cada frase pasa la misma verificación de normas y teléfonos que la explicación del chat (§6). Ni la pregunta ni la respuesta se guardan.

#### Petición

```json
{
  "pregunta": "No entiendo qué es conciliar",
  "card": { "...": "la tarjeta del último route_card, tal cual llegó" },
  "historial": [{ "pregunta": "¿Qué tengo que llevar?", "respuesta": "Lleve su documento de identidad…" }],
  "via": "voz_tiempo_real",
  "habla": "neutro",
  "trato": "usted",
  "session_token": "kvJO…"
}
```

| Campo | Obligatorio | Qué es |
|---|---|---|
| `pregunta` | sí | 1 a 500 caracteres (se quitan los espacios de los extremos) |
| `card` | sí | La `RouteCard` que se está mostrando (§7) |
| `historial` | no | Hasta 6 pares anteriores de esta conversación, los más recientes al final (`pregunta` ≤ 500, `respuesta` ≤ 1.500). Sin la pregunta actual |
| `via` | no | `texto` (por defecto) o `voz_tiempo_real` / `nota_voz` si la respuesta se va a escuchar: así llega en 1 a 4 frases cortas |
| `habla` | no | La `habla` del último `route_card` (§4.8) |
| `trato` | no | `usted` (por defecto), `tu` o `sumerce`. El front de noomesk manda `tu`, como habla el resto de la app |
| `session_token` | no | El de la sesión, si hay |

#### Respuesta 200

```json
{
  "respuesta": "Conciliar es sentarse con la otra persona, con alguien neutral que los ayuda a llegar a un acuerdo…",
  "nuevo_caso": false,
  "emergencia": null,
  "seccion": "conciliacion"
}
```

| Campo | Qué hacer |
|---|---|
| `respuesta` | Mostrarla y, en modo voz, leerla con `POST /v1/voz` (con la misma `habla`) y reabrir el micrófono al terminar |
| `nuevo_caso` | `true` si la pregunta cuenta **otro** problema ("y además mi jefe no me paga"): diga la respuesta (una frase corta) y mande la pregunta como relato nuevo a `POST /v1/chat/stream` |
| `fuentes` | Desde 1.9.0. Solo cuando la pregunta es sobre leyes, normas o jurisprudencia ("¿qué ley me respalda?", "¿hay sentencias?"): la API consulta Croma por MCP y devuelve las normas y sentencias oficiales que cita la respuesta, `[{titulo, url, tipo}]` con `tipo` = `norma`, `sentencia`, `tramite` o `pagina` y `url` siempre de gov.co. Muéstrelas como enlaces debajo de la respuesta. Esa respuesta tarda más (5 a 15 s): muestre "Buscando en fuentes oficiales…" |
| `rehacer_ruta` | Desde 1.9.0. `true` si la persona cuenta que ya pasó por la primera puerta ("ya concilié y no cumplió", "no hubo acuerdo"): la respuesta dice cuál es la puerta siguiente y el front pide la ruta otra vez con el mismo `text` y la pregunta agregada a `answers`. La nueva tarjeta trae `etapa` y la primera puerta del paso siguiente |
| `acciones` | Desde 1.11.0. Acciones de pantalla que pide la pregunta (§6.3): "muéstrame en el mapa" → `ir` puertas + `resaltar` sede + `abrir_mapa`; "¿qué documentos llevo?" → `ir` puertas + `resaltar` checklist; "llama a la 155" → `llamar`; "léemelo" → `leer`; "para" → `detener`; avance del caso → `rehacer_ruta`; otro problema → `nuevo_caso`; "me negaron una tutela" → `abrir_enlace` (radicación). Con la respuesta en el chat, el front la muestra ahí y aplica las acciones |
| `seccion` | Desde 1.8.0. Dónde ve la persona ese dato en "Tus puertas": `puertas` (a qué entidad ir), `sede` (dirección, teléfono, horario), `checklist` (qué llevar, plazo, abogado), `conciliacion` o `explicacion` (qué es su caso). `null` si no aplica o es un caso nuevo. Úsela para desplazar la pantalla a esa parte o mostrar su tarjeta en el chat |
| `emergencia` | Si la pregunta muestra peligro claro ("me quiere matar"): llega un `TriageResult` (§7.6) con `lineas`, la respuesta es fija ("Si estás en peligro ahora, llama ya a la línea…"), no pasa por el modelo y `nuevo_caso` es `true`. Muestre el aviso con los botones de llamar |

#### Errores

| Código | Cuándo | Qué hacer |
|---|---|---|
| 422 | Falta la pregunta, pasa de 500 caracteres, más de 6 turnos o una tarjeta inválida | Corregir la petición |
| 429 | Más de 20 preguntas por minuto desde la misma IP | Mostrar `detail` |
| 503 | El modelo no respondió o ninguna frase pasó la verificación | Mostrar `detail` (sugiere consultorio jurídico, personería o Defensoría) y dejar volver a preguntar |

**Preguntas sobre leyes y sentencias (1.9.0).** Si la pregunta pide fuentes jurídicas, Claude consulta Croma por su servidor MCP (conector MCP de la API de Claude) con una lista cerrada de herramientas públicas: normas de SIDN y del Gestor Normativo de Función Pública, sentencias de la Corte Constitucional, la Corte Suprema y el Consejo de Estado, trámites de SUIT y páginas oficiales. Las herramientas de Croma sobre personas (cédulas, registro civil, procesos por documento) quedan apagadas. Las búsquedas llevan palabras generales del tema, nunca datos de la persona. Cada frase pasa la verificación de normas y teléfonos (con las normas oficiales encontradas) y la respuesta sale sin formato ni números de artículos. Si Croma no responde en 30 s, se responde con la tarjeta.

En el front de noomesk (`chat/useHilo.ts`) hay un solo hilo de preguntas para el chat, "Tu situación" y "Tus puertas". Los datos exactos (dirección, teléfono, horario, qué llevar, plazo, abogado) se responden al instante con la tarjeta (`chat/intenciones.ts`, sin IA); lo que pide explicar, o trae palabras de miedo o agresión, va a este endpoint. Si el endpoint falla, se responde con la tarjeta lo que se pueda.

### 4.10 Métricas ciudadanas públicas (1.12.0)

Datos abiertos y agregados para entidades del Estado y el Ministerio de Justicia. Guía completa, con ejemplos: `docs/metricas-ciudadanas.md`. Qué debe reportar el front y cuándo: `docs/guia-front-metricas.md`.

**GET** (sin clave, `Access-Control-Allow-Origin: *`, `Cache-Control: public, max-age=60`, 60 consultas por minuto por IP):

| Ruta | Qué devuelve en `datos` |
|---|---|
| `/v1/publico/metricas/resumen` | `consultas`, `con_ruta`, `con_pregunta_de_aclaracion`, `proteccion_o_emergencia`, `con_croma`, `con_municipio`, `por_canal`, `por_regla_primer_nivel`, `por_etapa` |
| `/v1/publico/metricas/series?periodo=dia\|semana\|mes` | `periodo` y `puntos: [{inicio, consultas}]` (la semana empieza el lunes; los periodos sin consultas salen en 0) |
| `/v1/publico/metricas/entidades` | `primera`, `siguientes` (`[{entidad, nombre, consultas}]`) y `pasos` (`[{de, a, consultas}]`) |
| `/v1/publico/metricas/materias` | `materias` (`[{materia, nombre, consultas}]`) y `submaterias` (`[{submateria, nombre, materia, consultas}]`) |
| `/v1/publico/metricas/municipios?nivel=municipio\|departamento` | `lugares` (`[{codigo_dane, municipio, departamento, consultas}]`) y `sin_ubicacion` |
| `/v1/publico/metricas/mapa` | Interacciones del front: `por_tipo`, `por_entidad`, `por_sede` (con la ubicación pública de la sede), `por_municipio`, `lineas`, `por_periodo` |

Filtros comunes: `desde`, `hasta` (AAAA-MM-DD, hora de Colombia; por defecto los últimos 30 días; máximo 366), `municipio` (DANE de 5 dígitos), `departamento` (2 dígitos), `materia`, `submateria`, `entidad`, `canal` (`texto`, `voz`), `regla` (de primer nivel), `proteccion`, `croma`, `etapa` (`ninguna`, `acuerdo_incumplido`, `sin_acuerdo`). `/mapa` acepta `desde`, `hasta`, `municipio`, `departamento`, `entidad` y `tipo`. Toda respuesta trae `meta` (`desde`, `hasta`, `filtros`, `k_minimo`, `generado`, `fuente`, `nota`).

**Supresión.** Ningún conteo entre 1 y k−1 se publica: sale como el texto `"<5"` (o `"<10"`). Así que **un conteo es un entero o un texto**. En las listas, las celdas pequeñas van juntas en una fila con `"otros": true`; si esa fila no llega a k, se le suman las celdas publicadas más pequeñas. Protección y emergencia usan k = 10, también dentro de las listas y con cualquier filtro de protección, y nunca salen por día.

**POST `/v1/metricas/eventos`** (CORS de `ALLOWED_ORIGINS`; un `Origin` de otro dominio responde 403; 60 por minuto por IP). Cuerpo (`EventoInteraccion`, sin campos de más):

| Campo | Qué es |
|---|---|
| `tipo` | `clic_mapa`, `clic_sede`, `como_llegar`, `abrir_puertas`, `llamar_linea` o `llamar_sede` |
| `entidad` | Código de la puerta (`COM`, `FIS`…). Opcional |
| `sede_id` | `Office.id` de la tarjeta (nuevo en 1.12.0). Si viene, la entidad y el municipio salen de la sede |
| `codigo_dane` | Municipio (5 dígitos). Opcional |
| `linea` | Solo con `llamar_linea`: la línea corta (`155`, `123`, `141`) |
| `sesion` | Opcional: id anónimo de la visita (`crypto.randomUUID()`), **no** el `session_token`. Se guarda con hash y nunca se publica |

Responde `202 {"registrado": true}`. 422 si un campo no se conoce, la sede, la entidad o el municipio no existen, o falta `linea`/`sede_id`.

## 5. Mensajes del servidor

Todos llegan como JSON con `type`, por SSE (`data: …`) o por WebSocket (un mensaje de texto cada uno).

| `type` | Campos | Cuándo | Qué hace el front |
|---|---|---|---|
| `session` | `session_token`, `version` | Primer evento de cada turno SSE; respuesta a `start_session` en WS | Guardar el token (reemplaza el anterior). Si `version` cambia de mayor, avisar en consola |
| `status` | `stage`, `text`; desde 1.11.0 `audio_url`, `paso`, `progreso` (opcionales) | En menos de 300 ms y luego mientras se espera | Mostrar `text` como avance. En voz, reproducir `audio_url` (audio ya generado, suena al instante) o, si no viene, leer `text`. `progreso` (0 a 1) sirve para una barra. No es un error |
| `route_card` | `card` (§7), `habla`; desde 1.11.0 `acciones` (§6.3) | Como mucho una vez por turno, antes de cualquier `token` | Pintar la tarjeta de inmediato. Guardar `habla` (en memoria, junto a la tarjeta) para pedir la voz de esa región en `POST /v1/voz` (§4.8) |
| `token` | `text` | Después de la tarjeta, varios | Concatenar en orden; es la explicación en lenguaje sencillo (con saltos de línea `\n`) |
| `clarifying_question` | `questions` (1 a 3), `motivo` (1.10.0), `emergencia` y `acciones` (1.11.0), opcionales | Falta un dato para decidir; con `motivo`, por qué se pregunta (§6.1, §6.2) | Mostrar las preguntas; con las respuestas, reenviar el mismo relato con `answers`. Con `motivo`, sin anteponer "Una pregunta más:" |
| `info` | `tema`, `texto`, `aviso`, `fuentes`, `acciones` (desde 1.11.0) | Información sin ruta (qué es una tutela, un derecho de petición…), antes de la `clarifying_question` con `motivo: "mecanismo"` del mismo turno | Mostrar `texto` con sus `fuentes` como enlaces y `aviso` en pequeño; no repetir la pregunta que sigue (trae el mismo texto para clientes viejos) |
| `fuentes` | `fuentes` (`[{titulo, url, tipo}]`, desde 1.11.0) | Después de la tarjeta y de los `token` de Croma, antes de `done` | Mostrar como enlaces oficiales debajo de la explicación |
| `error` | `code`, `message`, `fallback` | Algo no se pudo hacer (§8.2) | Mostrar `message` tal cual; si `fallback` es `guided_mode`, ofrecer el modo guiado |
| `done` | — | Siempre, una vez, al final del turno | Quitar el "cargando"; habilitar otra consulta |
| `session_deleted` | — | Respuesta a `delete_session` (WS) o a `POST /v1/session/delete` | Borrar el token y lo local |
| `transcript_partial` / `transcript_final` | `text` | Solo con `audio_chunk` (no usar en producción) | — |

Etapas de `status` (`stage`) y sus textos actuales:

| `stage` | Texto |
|---|---|
| `recibido` | Primer turno de la sesión: "Hola. Soy un asistente que orienta: te digo a qué entidad ir, qué llevar y dónde queda. No soy un abogado." (con audio). Después: "Con mucho gusto. Ya estoy revisando tu caso." |
| `leyendo_foto` | "Estoy mirando el documento para entender de qué se trata." |
| `buscando` | "Estoy buscando tu caso en las rutas de justicia del Ministerio de Justicia." (con audio) |
| `consultando_fuentes` | Uno de: "Estoy revisando normas, sentencias y trámites en fuentes oficiales del Estado." · "Todo lo que te muestre trae su fuente oficial, para que puedas confirmarlo." · "Gracias por esperar. Estoy confirmando que cada dato venga de una fuente oficial." (con audio) |
| `procesando` (1.11.0) | Mientras Croma arma una respuesta nueva: "Al final vas a ver tu primera puerta, qué llevar y la sede más cercana." · "Sigo armando tu respuesta con lo que encontré. Ya casi." (con audio) |
| `redactando` | "Listo, ya casi. Te lo explico en palabras sencillas." |

Desde 1.11.0 las frases de espera tienen audio ya generado con la voz de la app: `GET /v1/voz/espera` las lista (`id`, `etapa`, `texto`, `audio_url`) y `GET /v1/voz/espera/{id}` devuelve el audio (mp3, `Cache-Control: public, max-age=86400`; 404 si aún no está listo). Medido en local: 2 ms desde la caché frente a 2,5–2,9 s generándolo en la GPU.

Use `stage` para la lógica (por ejemplo, un ícono) y `text` para mostrar; los textos pueden cambiar.

## 6. Reglas del turno (WS y SSE)

1. **`done` llega siempre, una sola vez, y es lo último del turno.** Pasa también con errores y con errores inesperados del servidor. El front deja de mostrar "cargando" al recibirlo.
2. **`status` llega en menos de 300 ms** y se repite con textos distintos mientras se espera.
3. **`clarifying_question` cierra el turno:** sigue `done`, sin tarjeta. Con la respuesta, se envía **otra vez el mismo relato** (`text`) con `answers` (máximo 3, en el orden de las preguntas), y ese turno ya no hace preguntas de aclaración: responde con tarjeta o error. **Excepción (1.10.0, capa de primer nivel):** si la persona todavía no contó un problema (saludo, "necesito ayuda", "necesito un abogado urgente", una prueba o texto sin sentido), llega una `clarifying_question` con `motivo` (`saludo`, `vago`, `vago_llm` o `sin_sentido`) y **no hay ruta, ni tarjeta, ni Croma**. Las `answers` cuentan: si la respuesta tampoco cuenta un problema ("No sé"), vuelve a llegar una pregunta con `motivo`. Ver §6.1.

4. **`route_card` llega como mucho una vez por turno y antes de cualquier `token`.** Los `token` se concatenan en orden.
5. **Emergencia:** si hay riesgo para la vida, llega una `route_card` con `submateria_id: "EMERGENCIA"` y `emergencia.lineas`, un solo `token` con un texto fijo (no lo escribe la IA) y luego `done`. Las líneas se muestran primero y grandes.
6. **`error`** trae un `message` que se puede mostrar tal cual. Si `fallback` es `guided_mode`, ofrezca el modo guiado.
7. **Voz (`via`: `nota_voz` o `voz_tiempo_real`, o sesión WS con `mode: "voice"`):** el primer `token` sale junto con la `route_card` y es una frase sin IA con la primera puerta y la sede (usa el trato de la persona: usted, tú o sumercé). Después llegan 2 a 4 frases cortas para escuchar, que terminan en "En la pantalla tiene todo el detalle." La tarjeta trae todo lo demás. Mientras espera, el front cuenta en voz alta qué es la app, una frase corta a la vez; al terminar cada frase, si ya llegó un `token` (o una pregunta o un error) lo lee, y si no, dice otra. A los 30 s dice que está consultando las fuentes y a los 60 s que no se pudo procesar la solicitud, y cancela. Ninguna frase se corta a la mitad. Si empieza otra consulta, deja de leer. **Nuestra API nunca recibe ni guarda audio** (spec 07 R5.4): el reconocimiento de voz lo hace el navegador, y el navegador sí puede enviar el audio a su proveedor (ver §10).
8. **Sin `done` en 60 s, el cliente cancela** (aborte el `fetch` o descarte el turno en WS) y muestra el error de §8.3. El servidor corta en 55 s, así que esto solo pasa por red.

### 6.1 Capa de primer nivel (1.10.0)

Antes de armar una ruta, la API decide qué hacer con el mensaje (`apps/api/app/pipeline/primer_nivel.py`). Cada turno registra la regla en `rules_applied` del evento anonimizado como `primer_nivel:<regla>`.

| Orden | Regla | Qué pasa |
|---|---|---|
| 1 | **Peligro en curso** (`proteccion_urgente`) | Igual que antes: tarjeta `EMERGENCIA` con las líneas, sin preguntas (regla 5 de arriba). |
| 2 | **Violencia contra la persona** (`proteccion`): amenazas, abuso, violencia intrafamiliar o sexual, "me pegaba" | La ruta sigue **sin preguntas de aclaración** y la tarjeta trae siempre `emergencia.lineas` (`triggered: false`, al menos la 123). Si la IA no responde, llega la tarjeta `EMERGENCIA` de protección en vez de `error`. Gana sobre la regla 3: "ayuda, me amenazan" no es un mensaje vago. |
| 3 | **Sin problema** (`saludo`, `vago`, `sin_sentido`; y `vago_llm` si la IA tampoco ve un problema concreto en un mensaje corto) | Solo `clarifying_question` con `motivo` y una pregunta en tú para que cuente qué pasó. Sin tarjeta, sin Croma; sin tarjeta tampoco hay "Tu situación", "Tus puertas" ni `/v1/explicar`. |
| 4 | **Problema claro** (`relato`) | La ruta de siempre. Si la base no lo cubre (la tarjeta queda en `tipo: "mas_cercano"`), la explicación (`token`) la arma Claude consultando Croma por MCP con fuentes oficiales (mismas herramientas públicas y verificación que §4.9), y las fuentes citadas se agregan a `fuentes` con `ref: "Croma (MCP)"` y su enlace gov.co. Se registra `primer_nivel:croma` (o `croma_no_disponible` / `croma_sin_respuesta`, y queda la explicación normal). Ese turno puede tardar hasta ~45 s, con `status` cada 6 s. |

### 6.2 Fase 3 del primer nivel y reglas de Derecho (1.11.0)

| Caso | Qué llega |
|---|---|
| Saludo ("hol1", "Hola!", "holaa 👋", por voz) | `clarifying_question` `motivo: "saludo"`: la primera vez "Hola, ¿en qué te puedo ayudar?" + el aviso; si ya se saludó en la sesión, "Hola, sigo aquí para ayudarte." |
| Otro tema (clima, chistes, preguntas generales) | `clarifying_question` `motivo: "ajeno"` (o `ajeno_llm`): respuesta breve que reconduce, sin ruta |
| Mecanismo ("¿qué es una tutela?", derecho de petición, acción de cumplimiento, habeas data, acción popular, habeas corpus) | `info` (texto, aviso, fuentes oficiales) + `clarifying_question` `motivo: "mecanismo"`. Sin tarjeta |
| "Necesito un abogado gratis" / "asesoría jurídica" | `route_card` `ASESORIA` (consultorio jurídico, Defensoría, personería, casa de justicia) con fuentes (Ley 2113 de 2021, Ley 941 de 2005) y la sede si se sabe el municipio; `token` fijo |
| Grupo armado (vacunas, extorsión, amenaza, desplazamiento) | Ruta del caso, nunca `EMERGENCIA`, y siempre `emergencia.lineas` con 123 y 165 (con peligro en curso, primero las líneas) |
| Amenaza o acoso sin contexto ("me amenazan") | `clarifying_question` `motivo: "amenaza_sin_contexto"`: quién y por qué, con `emergencia` (la 123) y `acciones` (`llamar`) |
| Nadie identificable ("Wilmer me debe plata") | `clarifying_question` `motivo: "contraparte"`: "¿Qué relación tiene esa persona contigo?" Los nombres propios nunca se guardan: se cambian por el rol |
| Acuerdo sin tipo ("quedamos en…", "acordamos…" y no cumple) | `clarifying_question` `motivo: "acuerdo"`: "¿fue de palabra, por escrito, en un acta de conciliación o ante un juzgado u otra entidad?" Acta, sentencia o entidad → juez (etapa `acuerdo_incumplido`); palabra o escrito simple → primera puerta |
| Laboral (R1) | `card.naturaleza_laboral`: `conciliable` `no` (salario, prestaciones causadas, aportes: no se ofrece conciliar; Ministerio de Trabajo y juez laboral), `si` o `depende` |
| Varias entidades (R2) | Cada `Door` trae `detalle`: `puede`, `no_puede`, `requisitos`, `como_activar` (solo con datos de la base) |
| Conciliación agotada (R3) | Como en 1.9.0 (`etapa`), también después del puente del motor |
| Acción propia (R4: "me negaron una tutela, ¿puedo apelar?") | `card.accion_propia` (acción, ante quién, término verificado y norma, enlace de radicación con su estado, acompañamiento) y el primer `token` la dice en ese orden, sin IA |
| Croma (regla 3) | La tarjeta y una primera frase salen ya; luego `status` `procesando` (con audio), los `token` de Croma y un mensaje `fuentes` |
| Redacción (R5) | Las respuestas abren en afirmativo; las aperturas "no puedo…" se detectan y se pasan después de la primera frase útil |

Los eventos anonimizados de cada turno suman `primer_nivel`, `contraparte_rol`, `croma` y `acciones` (categorías, nunca texto).

### 6.3 Acciones de pantalla (1.11.0)

`acciones: [{tipo, destino, datos}]` llega en `route_card`, `clarifying_question`, `info` y en la respuesta de `POST /v1/explicar`. Es opcional: un front que no lo conozca lo ignora y la respuesta en texto sigue sirviendo.

| `tipo` | `destino` / `datos` | Qué hace el front |
|---|---|---|
| `ir` | `chat` \| `situacion` \| `puertas` | Navegar a esa pantalla (la respuesta se muestra donde esté la persona) |
| `resaltar` | `puertas` \| `sede` \| `checklist` \| `conciliacion` \| `explicacion` \| `lineas` \| `fuentes` \| `accion_propia` | Bajar a esa parte y resaltarla |
| `abrir_mapa` | `datos`: `nombre`, `lat`, `lon` | Abrir la sede en el mapa (si el navegador lo bloquea, mostrar "Cómo llegar") |
| `llamar` | `datos`: `numero`, `tel_url` | Ofrecer el botón de llamar (un toque de la persona) |
| `abrir_enlace` | `datos`: `url`, `titulo` | Ofrecer el enlace oficial (radicación, norma) |
| `mostrar_documento` | — | Mostrar "Tu documento" |
| `leer` | — | Leer en voz alta la última respuesta |
| `detener` | — | Callar la voz y dejar de escuchar |
| `rehacer_ruta` | — | Pedir la ruta otra vez con la pregunta en `answers` |
| `nuevo_caso` | — | Tratar la pregunta como un relato nuevo |

## 7. La tarjeta (`RouteCard`)

El servidor envía **todos los campos**, aunque estén vacíos (`""`, `[]` o `null`). Pinte una sección solo si tiene contenido.

### 7.1 Campos

| Campo | Tipo | Qué es y cómo mostrarlo |
|---|---|---|
| `submateria_id` | string | Código del tema (p. ej. `CIV01`). Especiales: `EMERGENCIA` (§6 regla 5) y `FUERA_DE_ALCANCE` (no es un tema de justicia que se oriente aquí) |
| `submateria`, `rama` | string | Nombre del tema y rama (p. ej. "Arriendo", "Civil") |
| `certeza` | `alta` \| `media` \| `baja` | Con `baja`, destaque la ayuda gratuita y `remitir_a_persona` |
| `tipo` | `coincidencia` \| `nueva_verificada` \| `mas_cercano` | De la base; recién hallada en el registro oficial de trámites; o lo más parecido (mostrar con cautela: "Esto es lo más parecido que encontramos") |
| `primera_puerta` | `Door[]` | **A dónde ir primero.** Puede haber varias alternativas. Siempre salen de la taxonomía, nunca de la IA (§7.2) |
| `otras_puertas` | `Door[]` | Otras autoridades que aplican u orientan |
| `requisito_previo` | string | Qué hacer antes, con sus excepciones. Texto para mostrar completo |
| `paso_previo` | string \| null | Un paso previo puntual, si lo hay |
| `conciliacion_previa` | string | `requisito`, `opcional`, `depende` o `""` |
| `conciliacion` | `ConciliacionInfo` \| null | Dónde conciliar gratis en el municipio (§7.5). `null` si no aplica |
| `si_no_hay_acuerdo` | string \| null | A dónde ir si no hay acuerdo |
| `que_llevar` | string[] (≤ 4) | Documentos para llevar |
| `plazo` | string | Plazos generales |
| `abogado` | string | Si necesita abogado y opciones gratuitas |
| `normas` | string[] | Base legal (p. ej. "Ley 820 de 2003") |
| `notas` | string[] | Aclaraciones importantes |
| `preguntas` | string[] (≤ 3) | Preguntas que conviene llevar o hacerse (no son una aclaración; no cierran el turno) |
| `etapa` | `"acuerdo_incumplido"` \| `"sin_acuerdo"` \| null | Desde 1.9.0: el relato o las `answers` dicen que ya pasó por la primera puerta. `primera_puerta` es la de `si_no_hay_acuerdo` (p. ej. alimentos ya conciliados e incumplidos → juzgado de familia); la anterior pasa a `otras_puertas`, `conciliacion_previa` dice que no hace falta volver a conciliar y `que_llevar` empieza por el acta o la constancia. Reglas del producto, pendientes de validar con abogado |
| `jurisprudencia` | `Sentencia[]` | Desde 1.9.0: sentencias ancla de la Corte Constitucional para el tema (`{numero, fecha, resumen, url}`), revisadas por el equipo (`data/croma/tutelas_anclas.csv`). Hoy hay para 48 temas |
| `fuentes` | `Source[]` | De dónde sale cada dato (§7.7) |
| `sede` | `Office` \| null | Sede sugerida de la primera puerta (§7.4) |
| `remitir_a_persona` | `Referral` \| null | `{motivo, a_quien}`: recomendar que una persona revise el caso. Mostrar destacado |
| `documento` | `PhotoReading` \| null | Lo que se entendió de la foto, sin datos personales (§7.8) |
| `emergencia` | `TriageResult` \| null | Líneas de emergencia (§7.6) |
| `estado_validacion` | string | Estado de validación jurídica (p. ej. "verificada (taxonomia.json)"). Informativo |
| `explicacion` | `{titulo, texto, lo_que_puedes_solicitar, norma}` \| null | Qué es la situación, escrito por el equipo de Derecho (`data/entiapp`). `norma` solo si está verificada. Viene cuando el motor confirma la misma situación que la API |
| `alcance` | `AlcanceInfo` \| null | Solo en un trámite sin conflicto (`submateria_id` = `FUERA_DE_ALCANCE`, §7.10): `{en_alcance: false, motivo, mensaje, tramite: {entidad, nombre, tramite, url, norma}}`. No hay puertas: mostrar `mensaje` y un botón al `tramite.url` |
| `ruta_entiapp` | object \| null | Ruta completa del motor de ENTIAPP con los datos del caso (§7.10): `tipo_ruta`, `pasos` (cada uno con `que_haces`, `por_que_aqui`, `para_que` y `norma` verificada), `conciliar`, `remitir_a_persona`, `checklist`, `reglas_aplicadas` y `hechos_usados`. `null` si el motor no conoce la situación |
| `aviso` | string | Aviso legal: **mostrar siempre** |

### 7.2 `Door` (una puerta)

| Campo | Qué es |
|---|---|
| `codigo` | Código de la autoridad (`CC`, `COM`, `ICBF`, `JCM`, `PER`, `INS`, `NOT`, `COLP`…). Úselo en `GET /v1/offices?codigo=` |
| `nombre` | Nombre para mostrar |
| `rol` | `Primera puerta`, `Aplica` o `Solo orienta` (puede venir vacío) |
| `que_atiende` | **Por qué esta entidad**: qué atiende en esta materia |
| `norma` | La norma que le da esa función |
| `en_linea` | `Canal[]`: canales oficiales en línea (§7.3). Muéstrelos como botones |

### 7.3 `Canal` (canal en línea)

| Campo | Qué es |
|---|---|
| `nombre`, `url` | Nombre y enlace oficial (abrir en pestaña nueva) |
| `tipo` | `radicar` (se puede radicar ahí) o `informacion` (solo orienta) |
| `costo` | p. ej. `gratis` (puede venir vacío) |
| `requiere_abogado` | Texto, puede venir vacío |
| `verificado_en` | Fecha de la última verificación (AAAA-MM-DD) |

### 7.4 `Office` (sede)

| Campo | Qué es |
|---|---|
| `nombre`, `tipo` | Nombre y código de puerta |
| `direccion`, `municipio` | Para mostrar |
| `telefono` | Texto para mostrar, con cada número ya en el formato vigente (`(601) 594 1000, 383030 Ext. 12`): las extensiones y lo que no se pudo convertir con seguridad quedan como vienen. **Para los botones use `telefonos`** |
| `telefonos` | `Telefono[]` (§7.4.1): hasta 3 números listos para marcar. Vacía si el texto no trae un número que se pueda interpretar con seguridad: entonces no pinte el botón Llamar |
| `correo`, `horario` | Pueden venir vacíos |
| `correo_url` | `mailto:` del primer correo válido, en minúscula. Vacío si no hay |
| `lat`, `lon` | Coordenadas o `null` |
| `mapa_url` | Ver el lugar en Google Maps (igual a `como_llegar.ver_mapa`) |
| `como_llegar` | `ComoLlegar` (§7.4.2): rutas en carro, transporte público, a pie, bicicleta y Waze. `null` si no hay ni coordenadas ni dirección |
| `vcard` | Tarjeta de contacto vCard 3.0 (texto) para "Agregar a contactos". Si viene vacía, no pinte el botón |
| `distancia_km` | Solo si se envió `lat`/`lon`; si no, `null` |
| `nota` | Mostrar si no está vacía. Ejemplos: "Hay 94 sedes en su municipio: comparta su ubicación para ver la más cercana." Si empieza por "Esta sede es de otra puerta", la sede no es de la primera puerta |
| `fuente` | De dónde sale el dato |
| `id` | Desde 1.12.0: id de la sede en la matriz de sedes (p. ej. `LA788`); vacío si la sede sale del directorio municipal. El front lo manda como `sede_id` en `POST /v1/metricas/eventos` |

#### 7.4.1 `Telefono`

Normalizado con el plan de marcación de la CRC (vigente desde el 1-dic-2021): los fijos son de 10 dígitos `60X` + 7 (el indicativo viejo de un dígito es la `X`: `(571)5941000` → `(601) 594 1000`), los celulares `3XX` de 10 dígitos y las líneas gratuitas `01 8000`. Lo que no se puede interpretar con seguridad no se ofrece para marcar (sigue escrito en `telefono`). Un número de 7 dígitos que las fuentes escriben sin indicativo en varias regiones es una línea nacional: toma el indicativo que los datos prueban (p. ej. ICBF `437 7630` → 601) o, sin prueba, no se convierte.

| Campo | Qué es |
|---|---|
| `texto` | Para mostrar: `(601) 594 1000 ext. 67520`, `300 123 4567`, `01 8000 912 345` |
| `marcar` | `+57` y 10 dígitos (fijo o celular), `018000…` o línea corta (`123`) |
| `ext` | Extensión, solo dígitos; vacía si no hay |
| `tipo` | `fijo`, `celular`, `linea_gratuita` o `corto` |
| `tel_url` | Enlace del botón **Llamar**: `tel:+576015941000` o `tel:+576015941000,67520` (la coma hace que el teléfono marque la extensión después de contestar) |
| `whatsapp_url` | `https://wa.me/57…` solo en celulares; `null` en los demás. Que el número sea celular no garantiza que la entidad atienda por WhatsApp: rotule el botón "WhatsApp (si lo atienden)" o similar |

#### 7.4.2 `ComoLlegar`

Los enlaces **no llevan el origen**: la app de mapas usa la ubicación del teléfono, así que la API nunca la conoce. Abra los enlaces en pestaña nueva (en el celular abren la app de Google Maps o Waze si está instalada).

| Campo | Qué es |
|---|---|
| `precision` | `exacta` (punto oficial de la sede), `cuadra` (la cuadra o un punto cercano), `aproximada` (solo el municipio; la ruta usa la dirección escrita) o `direccion` (sin coordenadas; la ruta usa la dirección escrita) |
| `nota` | Advertencia para mostrar junto a los botones; vacía si la ubicación es exacta |
| `ver_mapa` | Ver el lugar en Google Maps |
| `carro`, `transporte_publico`, `a_pie`, `bicicleta` | Ruta en Google Maps con ese modo (en Bogotá, transporte público incluye TransMilenio y SITP) |
| `waze` | Navegar con Waze |

Ejemplo real (la sede del ejemplo de §7.8):

```json
"telefonos": [{"texto": "(601) 594 1000", "marcar": "+576015941000", "ext": "", "tipo": "fijo",
               "tel_url": "tel:+576015941000", "whatsapp_url": null}],
"correo_url": "mailto:ccbsalitre@ccb.org.co",
"como_llegar": {"precision": "exacta", "nota": "",
  "ver_mapa": "https://www.google.com/maps/search/?api=1&query=4.685444%2C-74.055489",
  "carro": "https://www.google.com/maps/dir/?api=1&destination=4.685444%2C-74.055489&travelmode=driving",
  "transporte_publico": "https://www.google.com/maps/dir/?api=1&destination=4.685444%2C-74.055489&travelmode=transit",
  "a_pie": "https://www.google.com/maps/dir/?api=1&destination=4.685444%2C-74.055489&travelmode=walking",
  "bicicleta": "https://www.google.com/maps/dir/?api=1&destination=4.685444%2C-74.055489&travelmode=bicycling",
  "waze": "https://waze.com/ul?ll=4.685444,-74.055489&navigate=yes"},
"vcard": "BEGIN:VCARD\r\nVERSION:3.0\r\nFN:CENTRO DE ARBITRAJE Y CONCILIACIÓN DE BOGOTÁ\r\n…\r\nTEL;TYPE=WORK,VOICE:+576015941000\r\nEMAIL;TYPE=WORK:ccbsalitre@ccb.org.co\r\nADR;TYPE=WORK:;;Avenida Calle 26 # 68D-35 Piso 8;BOGOTÁ;;;Colombia\r\nNOTE:Horario: Lunes a viernes de 8:00 a. m. a 5:00 p. m.\r\nEND:VCARD\r\n"
```

#### 7.4.3 Botones de contacto (ejemplo para el front)

```tsx
function AccionesSede({ sede }: { sede: Office }) {
  const ruta = sede.como_llegar;
  const guardarContacto = () => {
    const url = URL.createObjectURL(new Blob([sede.vcard], { type: "text/vcard" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: `${sede.nombre}.vcf` });
    a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <>
      {sede.telefonos.map((t) => (
        <span key={t.tel_url}>
          <a href={t.tel_url}>Llamar {t.texto}</a>
          {t.whatsapp_url && <a href={t.whatsapp_url} target="_blank" rel="noopener">WhatsApp</a>}
        </span>
      ))}
      {sede.correo_url && <a href={sede.correo_url}>Escribir correo</a>}
      {ruta && (
        <>
          {ruta.nota && <p>{ruta.nota}</p>}
          <a href={ruta.transporte_publico} target="_blank" rel="noopener">En transporte público</a>
          <a href={ruta.a_pie} target="_blank" rel="noopener">A pie</a>
          <a href={ruta.carro} target="_blank" rel="noopener">En carro</a>
          <a href={ruta.bicicleta} target="_blank" rel="noopener">En bicicleta</a>
          <a href={ruta.waze} target="_blank" rel="noopener">Waze</a>
        </>
      )}
      <button onClick={guardarContacto}>Agregar a contactos</button>
    </>
  );
}
```

- Si `telefonos` viene vacía, no pinte "Llamar" (muestre `telefono` como texto si no está vacío).
- Con `precision` `aproximada` o `direccion`, muestre la `nota` **antes** de los botones de ruta.
- Las mismas reglas valen para los centros de conciliación (§7.5) y las líneas de emergencia (§7.6).

### 7.5 `ConciliacionInfo`

| Campo | Qué es |
|---|---|
| `requisito` | `requisito`, `opcional` o `depende` (igual a `conciliacion_previa`) |
| `municipio` | Municipio de la búsqueda |
| `gratuitos` | Hasta 3 `CentroConciliacion` (`nombre`, `tipo`, `gratuito`, `direccion`, `telefono`, `correo`, `telefonos`, `correo_url`), gratuitos primero. `telefonos` y `correo_url` funcionan igual que en la sede (§7.4.1) |
| `total_en_municipio`, `gratuitos_en_municipio` | Cuántos centros hay y cuántos son gratuitos |
| `nota` | Explicación para mostrar |
| `directorio_url` | Enlace al directorio oficial SICAAC |

### 7.6 `TriageResult` (emergencia)

| Campo | Qué es |
|---|---|
| `triggered` | `true`: peligro claro; la tarjeta es `EMERGENCIA` y solo trae las líneas y las puertas de protección. `false` (desde 1.6.1): tema de violencia o señales de agresión sin peligro claro; la tarjeta trae su ruta normal **y** las líneas (§12.1 B) |
| `lineas` | `[{numero, descripcion, tel_url}]`: muéstrelas primero, con botón de llamar (`tel_url`, p. ej. `tel:155`) |
| `reasons`, `enfoques` | Motivos y enfoques (p. ej. `violencia_mujer`, `aviso:violencia_mujer`, `tema:FAM03`, `MUJ`). Para lógica interna, no para mostrar |
| `source` | De dónde salen las líneas |

### 7.7 `Source`, `Referral` y `PhotoReading`

- `Source`: `titulo`, `ref` (archivo y llave del dato) y `url` (solo dominios oficiales, o `null`).
- `Referral`: `motivo` y `a_quien`.
- `PhotoReading`: `tipo_documento`, `entidad_emisora`, `asunto_general` y `menciona_plazo` (bool). Nunca trae nombres, cédulas ni direcciones.

### 7.8 Ejemplo real (producción, caso de arriendo, recortado)

```json
{
  "submateria_id": "CIV01", "submateria": "Arriendo", "rama": "Civil",
  "certeza": "alta", "tipo": "coincidencia",
  "documento": null, "emergencia": null, "paso_previo": null,
  "conciliacion_previa": "requisito",
  "primera_puerta": [
    {"codigo": "CC", "nombre": "Centro de conciliación", "rol": "Primera puerta",
     "que_atiende": "Arriendo: cobrar cánones, devolver depósito", "norma": "Ley 2220 art. 68", "en_linea": []},
    {"codigo": "CEQ", "nombre": "Conciliador en equidad", "rol": "Primera puerta",
     "que_atiende": "Convivencia y arriendo", "norma": "Ley 2220", "en_linea": []}
  ],
  "otras_puertas": [
    {"codigo": "JCM", "nombre": "Juzgado civil o promiscuo municipal", "rol": "Aplica",
     "que_atiende": "Restitución del inmueble (sin conciliar antes) y cobros",
     "norma": "CGP arts. 17 y 384; Ley 2220 art. 68 inc. 2",
     "en_linea": [{"nombre": "Demanda en línea - Seccional Bogotá (civil, familia, administrativo y otras no laborales)",
                   "url": "https://procesojudicial.ramajudicial.gov.co/demandaenlinea",
                   "tipo": "radicar", "costo": "gratis", "requiere_abogado": "", "verificado_en": "2026-12-13"}]}
  ],
  "si_no_hay_acuerdo": "Juzgado civil o promiscuo municipal",
  "que_llevar": ["contrato de arrendamiento firmado", "si fue verbal, confesión o declaración de testigos",
                 "dirección y linderos del inmueble", "recibos o consignaciones de pago"],
  "requisito_previo": "Depende: para pedir que te devuelvan el inmueble arrendado (restitución) no tienes que conciliar. …",
  "plazo": "Si te demandan por no pagar el arriendo, …",
  "abogado": "depende: si el asunto es de mínima cuantía (hasta 40 salarios mínimos) puedes actuar sin abogado; …",
  "normas": ["Ley 820 de 2003", "Ley 1564 de 2012 art. 384", "Ley 2220 de 2022"],
  "notas": ["Para cobrar el depósito, el primer paso gratuito es una conciliación."],
  "preguntas": [],
  "fuentes": [{"titulo": "Taxonomía · Arriendo", "ref": "data/json/taxonomia.json#CIV01", "url": null}],
  "sede": {"nombre": "CENTRO DE ARBITRAJE Y CONCILIACIÓN DE BOGOTÁ", "tipo": "CC",
           "direccion": "Avenida Calle 26 # 68D-35 Piso 8", "telefono": "(601) 594 1000, 383030",
           "horario": "Lunes a viernes de 8:00 a. m. a 5:00 p. m.", "municipio": "BOGOTÁ", "distancia_km": null,
           "nota": "Hay 94 sedes en su municipio: comparta su ubicación para ver la más cercana.",
           "correo": "ccbsalitre@ccb.org.co", "lat": 4.685444, "lon": -74.055489,
           "mapa_url": "https://www.google.com/maps/search/?api=1&query=4.685444%2C-74.055489",
           "fuente": "data/geo/salida/matriz_puntos (id LA11330, LegalApp (MinJusticia))"},
  "remitir_a_persona": null,
  "estado_validacion": "verificada (taxonomia.json)",
  "conciliacion": {"requisito": "requisito", "municipio": "BOGOTÁ, D.C.",
                   "gratuitos": [{"nombre": "COLEGIO MAYOR DE NUESTRA SEÑORA DEL ROSARIO", "tipo": "Consultorio jurídico (gratis)",
                                  "gratuito": true, "direccion": "CALLE 12 C # 6 - 25", "telefono": "(601) 297 0200 Ext: 2362", "correo": "…"}],
                   "total_en_municipio": 126, "gratuitos_en_municipio": 43,
                   "nota": "Los consultorios jurídicos de las universidades y las entidades públicas concilian gratis; …",
                   "directorio_url": "…"},
  "aviso": "Esta herramienta orienta: no es asesoría legal ni reemplaza a un abogado. Los datos de contacto pueden cambiar: confírmalos antes de ir."
}
```

### 7.9 Orden sugerido para pintarla

1. Emergencia (`emergencia.lineas`), si existe, arriba y grande.
2. `remitir_a_persona`, si existe.
3. **Primera puerta**: nombre, `que_atiende` (por qué), `norma`, botones de `en_linea`.
4. Sede (`sede`): dirección, horario y los botones de §7.4.3 (**Llamar** con `telefonos`, **Cómo llegar** con `como_llegar`, correo con `correo_url`, **Agregar a contactos** con `vcard`); la `nota` si no está vacía.
5. Antes de ir: `requisito_previo`, `paso_previo`, `conciliacion` (centros gratuitos y enlace SICAAC).
6. Qué llevar, plazo, abogado.
7. Otras puertas y "si no hay acuerdo".
8. Normas, notas, fuentes (plegables).
9. `aviso`, siempre al final y visible.

### 7.10 Regla de alcance y datos del caso (motor de ENTIAPP)

La API usa el motor de `data/entiapp` (`apps/api/app/pipeline/entiapp.py`) en dos momentos:

1. **Antes de clasificar** (después del triage): si el relato es un trámite sin conflicto ni derecho en juego (registrar una marca, patentar, inscribir una obra o crear una empresa), el turno termina sin llamar a la IA: `route_card` con `submateria_id` = `FUERA_DE_ALCANCE`, `primera_puerta` vacía, `alcance` con el mensaje y el enlace oficial (p. ej. marca: SIC, `https://www.gov.co/ficha-tramites-y-servicios/T574`), un `token` con ese texto y `done`. Si el relato trae una señal de conflicto ("usa mi marca sin permiso", "me copiaron"), sigue el flujo normal.
2. **Después de la ruta**: la tarjeta trae `ruta_entiapp`, la ruta del motor para la situación elegida, decidida con los datos del caso como `"clave=valor"`. Esos datos salen de `hechos` (lo que mande el front), de `answers` que tengan esa forma y del relato cuando lo dice con palabras claras (`data/entiapp/hechos_api.json`; si el relato da dos valores para la misma clave, queda sin dato). En separación, divorcio, unión marital y herencias (FAM04, FAM05, FAM06), si los datos disparan una regla de familia, la ruta sale de la situación compleja (FX) y trae `puente_desde`.

3. **Cuando los datos del caso disparan una regla de familia** (`ruta_entiapp.puente_desde` presente), las puertas, la conciliación y la remisión de la tarjeta salen de esa ruta, para que lo que se ve y lo que se lee digan lo mismo. Ejemplo: divorcio con `acuerdo_en_todo=no` → `primera_puerta` = Centro de conciliación (no Notaría), `conciliacion_previa` = `requisito`. Sin puente, la tarjeta queda como la decide la API. La redacción (IA) no recibe `ruta_entiapp`: el texto sigue a la tarjeta.
4. **Si el clasificador decide `FUERA_DE_ALCANCE`** sin que la regla reconozca un trámite (p. ej. "¿cómo hago arroz con pollo?"), la tarjeta igual trae `alcance` con `motivo` = `sin_conflicto`, el `mensaje` y `tramite` = null. El front nunca recibe un `FUERA_DE_ALCANCE` sin `alcance`.

Ejemplo: "Mi esposo y yo queremos divorciarnos de mutuo acuerdo, no tenemos hijos" → `hechos_usados` = `acuerdo_en_todo=si, estado_vinculo=casados, hijos_menores=no, quiere=terminar`, `ruta_entiapp.id_situacion` = `FX02`, regla `FX-R06`.

## 8. Manejo de errores

Hay tres capas. El front debe cubrir las tres.

### 8.1 Errores HTTP (antes de empezar el turno)

Solo en endpoints HTTP. El cuerpo es JSON (`{"detail": …}`), **no** un stream.

| Código | Endpoint | Causa | Qué hacer |
|---|---|---|---|
| 422 | `POST /v1/chat/stream` | Cuerpo inválido (§4.4) | Es un error del front: valide antes de enviar (texto no vacío y ≤ 4.000, foto ≤ 1,5 MB, ≤ 3 respuestas). Muestre "No pudimos enviar su consulta" y registre el `detail` en consola |
| 422 | `GET /v1/offices` | Falta ubicación o rango inválido | Pida la ubicación o el municipio |
| 404 | `GET /v1/offices` | Código de puerta desconocido | Oculte "ver más sedes" para esa puerta |
| 413 | Cualquiera | Petición de más de 4,5 MB | Comprima la foto |
| 503 | `/health/deep`, `/v1/servicios` | Algún servicio falla o usa el respaldo | Solo diagnóstico: no bloquea la app |
| 5xx / sin respuesta | Cualquiera | Plataforma caída o red | Igual que §8.3 |

### 8.2 Mensajes `error` (dentro del turno)

Llegan con HTTP 200 dentro del stream o por el WebSocket, **seguidos de `done`** (salvo `bad_message` y `no_session`, que no abren turno).

| `code` | Cuándo | `message` (se puede mostrar tal cual) | `fallback` | Qué hacer en el front |
|---|---|---|---|---|
| `rate_limited` | Más de 60 consultas/min en la sesión o 240 en la IP | "Recibimos muchas consultas seguidas. Espera un minuto e inténtalo de nuevo." | `null` | Mostrar el mensaje y deshabilitar el envío ~60 s |
| `llm_unavailable` | La IA no respondió a tiempo o falló | "No pudimos procesar tu relato en este momento. Puedes usar el modo guiado: elige tu tema paso a paso y te mostramos a qué puerta tocar." | `guided_mode` | Mostrar el mensaje, botón "Reintentar" y botón "Modo guiado" |
| `internal` | Error inesperado del servidor | El mismo de `llm_unavailable` | `guided_mode` | Igual que `llm_unavailable` |
| `bad_photo` | La foto no se abre o no es una imagen (solo si **no** hay texto) | "No pudimos abrir la foto. Tómela de nuevo." o "Ese archivo no es una foto que podamos leer." | `guided_mode` | Pedir otra foto o que escriba |
| `photo_too_big` | Foto de más de 1,5 MB (solo si no hay texto) | "La foto pesa mucho. Envíela con menos tamaño." | `guided_mode` | Comprimir en el navegador antes de enviar (recomendado: lado mayor ≤ 1600 px, JPEG calidad 0,8) |
| `photo_unreadable` | No se entiende el documento (solo si no hay texto) | "No logramos leer el documento. Tome la foto con más luz o cuéntenos con sus palabras qué dice." | `guided_mode` | Pedir otra foto o que lo cuente |
| `bad_message` | (WS) Mensaje que no cumple el contrato | "Mensaje no válido." | `null` | Error de programación del front; la conexión sigue abierta. No llega `done` |
| `no_session` | (WS) `text` antes de `start_session` | "Primero envía start_session." | `null` | Enviar `start_session` y reintentar. No llega `done` |
| `bad_audio` | (WS) Audio inválido | "No pudimos recibir el audio." | `null` | No aplica en producción (no use audio por WS) |

**Foto con texto:** si la foto falla pero hay `text`, **no llega error**: el turno sigue solo con el texto y `card.documento` es `null`.

### 8.3 Fallas de red y de conexión

| Situación | Cómo detectarla | Qué hacer |
|---|---|---|
| El stream SSE termina sin `done` | `reader.read()` devuelve `done` sin haber recibido `{"type":"done"}` | Mostrar "Se cortó la conexión" con "Reintentar" (reenvía el mismo cuerpo) |
| `fetch` lanza excepción | `TypeError: Failed to fetch` | Sin internet o API caída: mensaje y "Reintentar"; ofrecer modo guiado |
| WebSocket se cierra en un turno | `onclose` antes de `done` | Reconectar (§4.5.5) y reenviar el último `text` |
| 60 s sin `done` | Temporizador del cliente | Cancelar, mostrar el mensaje de `llm_unavailable` y ofrecer modo guiado |
| Primera petición lenta | ~4 s más de lo normal | Arranque en frío (§3.3): no es un error; los `status` lo cubren |

**Nunca deje a la persona sin salida:** todo error muestra un texto claro y al menos una acción (reintentar, modo guiado o llamar a una línea).

## 9. Flujos completos con ejemplos

Ejemplos reales de producción (13-dic-2026). Tiempos desde el envío.

### 9.1 Consulta con tarjeta (caso de arriendo, SSE)

Petición: `{"text": "Mi arrendador no me quiere devolver el depósito del apartamento", "codigo_dane": "11001"}`

```
0,6 s  session      {"session_token":"kvJO…","version":"1.11.0"}
0,6 s  status       recibido · "Con mucho gusto. Ya estoy revisando su caso."
       status       buscando · "Estoy buscando en las rutas de justicia del Ministerio de Justicia."
2,4 s  route_card   CIV01 Arriendo · primera puerta: Centro de conciliación, Conciliador en equidad
2,4 s  status       redactando · "Listo, ya casi. Le explico en palabras sencillas."
3,0 s  token ×31    "Esto es lo que corresponde a su caso.\n\nLo que entendí: su arrendador no le quiere devolver el depósito…"
8,2 s  done
```

### 9.2 Aclaración y respuesta

Turno 1: `{"text": "tengo un problema con una plata"}`

```
session → status (recibido) → status
clarifying_question {"questions":["¿Qué pasó con el dinero: le deben plata, se la sacaron de la cuenta, o es una deuda que no puede pagar?","¿En qué municipio vive?"]}
done
```

Turno 2 (mismo relato y las respuestas, en el orden de las preguntas):
`{"text": "tengo un problema con una plata", "answers": ["Me deben plata de un trabajo que hice", "Bogotá"], "session_token": "…"}`

```
session → status (recibido) → status (buscando)
route_card   CIV02 · certeza media
status (redactando) → token ×34 ("Esto es lo más parecido que encontramos. …") → done
```

### 9.3 Emergencia

Petición: `{"text": "mi pareja me pegó anoche y me amenazó con matarme", "codigo_dane": "05001"}`

```
session → status (recibido)
route_card   submateria_id "EMERGENCIA"
             emergencia.lineas: 155 (orientación a mujeres víctimas de violencia), 106 (salud mental, 24 h) y 123
             remitir_a_persona: {"motivo":"Tu relato muestra un posible riesgo. Primero comunícate con estas líneas.","a_quien":"Línea 155, Línea 106"}
             primera_puerta: Comisaría de familia · sede: Comisaría de Familia de Permanencia (24/7)
token ×1     texto fijo, sin IA: "Primero, comuníquese con: Línea 155 …"
done
```

Muestre las líneas primero, con botón de llamar. No hay `status redactando` ni explicación de la IA.

### 9.4 Con foto

```json
{"text": "Me llegó esto", "foto": {"mime": "image/jpeg", "base64": "<sin el prefijo data:image/jpeg;base64,>"}}
```

```
session → status (recibido) → status (leyendo_foto) → status (buscando) → route_card (documento: {tipo_documento, entidad_emisora, asunto_general, menciona_plazo}) → … → done
```

Si la foto no se lee y hay texto, sigue sin error y `documento` es `null`. Si solo hay foto y falla: `error` (`bad_photo`, `photo_too_big` o `photo_unreadable`) y `done`.

### 9.5 Ubicación

- **SSE:** envíe `codigo_dane` o `lat`/`lon` en el cuerpo de cada consulta que la necesite.
- **WebSocket:** envíe `location` después de `start_session`; vale para los turnos de esa conexión y se reenvía tras reconectar.
- Sin ubicación, `sede` puede ser `null` o traer una `nota` pidiendo compartirla. Pida la ubicación **solo cuando la persona toque "Cómo llegar" o "Ver sede"** y no la guarde (§10).

### 9.6 Voz

1. El navegador reconoce la voz (Web Speech API, `es-CO`). Nuestra API no recibe audio, solo el texto; el navegador sí puede enviar el audio a su proveedor (ver §10). Sin soporte de reconocimiento (Firefox), oculte el micrófono y ofrezca escribir.
2. Envíe el texto reconocido con `via: "voz_tiempo_real"` (dictado en vivo) o `"nota_voz"` (grabación). En WS puede abrir la sesión con `mode: "voice"`.
3. Llega `route_card` y, enseguida, un primer `token` con una frase para leer de inmediato; luego 2 a 4 frases cortas. Léalas en orden con `speechSynthesis` (§6 regla 7).

### 9.7 Borrar la conversación

`POST /v1/session/delete {"session_token": "…"}` (o `delete_session` por WS) → `{"type":"session_deleted"}`. Después borre el token y lo que el front guarde en el navegador.

### 9.8 Límite de consultas

```
session → error {"code":"rate_limited","message":"Recibimos muchas consultas seguidas. Espera un minuto e inténtalo de nuevo.","fallback":null} → done
```

## 10. Privacidad: lo que el front debe cuidar

- **El relato no se guarda en el servidor** ligado a la persona: la sesión solo tiene el token. Los turnos que se guardan para revisión de calidad quedan redactados (sin nombres, cédulas, teléfonos ni correos personales) y se borran a los 7 días; ClickHouse solo guarda números.
- **Nuestra API nunca recibe ni guarda audio**: solo llega el texto reconocido. Pero **el audio sí puede salir del teléfono**: el reconocimiento de voz lo hace el navegador con su propio servicio. En Chrome y Edge (Android y computador) el audio va a los servidores de Google para transcribirse; Safari (iPhone y Mac) puede usar los servidores de Apple; Firefox no tiene reconocimiento de voz. Por eso el front debe:
  - mostrar junto al micrófono un aviso corto, por ejemplo: "Tu voz la transcribe tu navegador (en Chrome, el servicio de Google). Nosotros solo recibimos el texto. Si prefieres, escribe.";
  - tener **siempre** la opción de escribir a la vista, sobre todo en temas sensibles;
  - ocultar el micrófono y el modo conversación si el navegador no soporta `SpeechRecognition`.
- **La lectura en voz alta** (`speechSynthesis`): con una voz local del teléfono (`voice.localService === true`) el texto no sale del dispositivo; las voces "Google …" de Chrome se generan en servidores de Google. Prefiera una voz local en español y use la de Google solo si no hay otra.
- **La voz colombiana** (`POST /v1/voz`): el texto de la respuesta (no el relato) viaja al PC del equipo, que genera el audio y no lo guarda; tampoco nuestra API. `habla` es una aproximación por palabras de la persona: no la muestre ni la guarde en el navegador más allá de la conversación.
- **Las preguntas de seguimiento** (`POST /v1/explicar`): la pregunta, el historial y la tarjeta van al modelo para responder y no se guardan. El historial vive solo en la pantalla y se pierde al salir.
- **Preguntas sobre leyes y sentencias** (1.9.0): Claude arma búsquedas con palabras generales del tema y las envía a Croma por MCP; nunca datos de la persona. El conector MCP de Anthropic no está cubierto por acuerdos de retención cero (ZDR).
- La foto se lee y se descarta; nunca se guarda.
- **Ubicación:** pídala solo cuando haga falta (al tocar "Cómo llegar" o "Ver sede") y **no la guarde** en `localStorage` ni en cookies. Use el municipio (`codigo_dane`) cuando baste.
- **No envíe datos personales en otros campos** (por ejemplo, no ponga el nombre de la persona en `answers`).
- **Sin cabeceras ni parámetros de rastreo** hacia la API. Use `Referrer-Policy: no-referrer` en el front.
- **Lo que guarde el front en el navegador** (token, conversación) debe poder borrarse con un botón visible, y se borra al llamar `session/delete`.

## 11. Límites

| | |
|---|---|
| `text` | Hasta 4.000 caracteres |
| `foto` | JPEG, PNG o WebP, hasta 1,5 MB decodificada (el campo `base64` admite hasta 8 MB de texto, pero se rechaza lo que pase de 1,5 MB). Sin el prefijo `data:…;base64,` (con él, llega `bad_photo`). El `mime` debe coincidir con el contenido real del archivo |
| `answers` | Hasta 3 |
| `codigo_dane` | 5 dígitos |
| `lat`, `lon` | Dentro de Colombia (lat −5 a 14, lon −82 a −66) |
| `session_token` | Hasta 200 caracteres |
| Sesión | 2 horas sin uso |
| Turno | Máximo 55 s en el servidor; el cliente cancela a los 60 s |
| WebSocket | 300 s por conexión |
| Petición HTTP | 4,5 MB |
| Consultas | 60/min por sesión y 240/min por IP |
| `/v1/explicar` | `pregunta` hasta 500 caracteres, `historial` hasta 6 turnos, 20 preguntas/min por IP |

## 12. Front de `main` frente al contrato: pendientes

Revisión del 13-dic-2026 de `apps/web/src/api/protocol.ts` y los clientes de `main` (front de noomesk, la fuente de verdad del front) contra este contrato. Son los ajustes para conectar la API real:

> Hechas en la rama `feat/chat-continuo` (1.8.0): lectura en voz alta con `POST /v1/voz`, `habla`, fotos, aviso de peligro, conversación por voz, `protocol.ts` y las preguntas de seguimiento (§4.9). Las demás filas siguen pendientes.

| Dónde | Qué falta |
|---|---|
| `.env` | `VITE_USE_MOCK=false` y `VITE_API_URL=https://ciudadania-api.vercel.app`. Sin `VITE_USE_MOCK=false` la app usa datos de ejemplo |
| Al abrir la app | Llamar `GET /health` para calentar (§3.3) |
| `ServerEvent` | Falta `status` (`{type, stage, text}`) y `session_deleted`; `SessionEvent` no tiene `version` |
| `Puerta` | Solo `{codigo, nombre}`: faltan `rol`, `que_atiende`, `norma` y `en_linea` (§7.2, §7.3) |
| `RouteCard` | Faltan `tipo`, `requisito_previo`, `plazo`, `abogado`, `documento`, `conciliacion`; `emergencia` sin `enfoques`/`source` |
| `Sede` | Faltan `correo`, `lat`, `lon` y `mapa_url` |
| `TextMessage` (WS) | Solo `text`: faltan `foto`, `answers` y `via`. Falta el mensaje `delete_session` |
| `ChatStreamRequest` (SSE) | Faltan `foto` y `via` |
| `ws.ts` | Sin reconexión ni reconexión preventiva a los ~280 s (§4.5.5) |
| `sse.ts` | No detecta el fin del stream sin `done` ni cancela a los 60 s (§8.3) |
| Voz | Aviso junto al micrófono sobre quién transcribe la voz y opción de escribir siempre visible (§10) |
| Lectura en voz alta | `useReadAloud` (`hooks/useSpeech.ts`) solo usa `speechSynthesis`: pedir primero el audio a `POST /v1/voz` y usar el del navegador si no llega en 15 s o responde 422/429/503 (§4.8, código listo para copiar) |
| `route_card` | Falta `habla`: guardarla junto a la tarjeta y pasarla a `speak(texto, habla)` (§4.8) |
| Fotos | `onFoto` no envía la foto ("Por ahora no leo fotos"); la API sí la lee. Ver §12.1 A |
| Aviso de peligro | Mostrar "¿Estás en peligro ahora?" con `lineas` también cuando `triggered` es `false`, sin cortar la ruta. Ver §12.1 B |
| Conversación por voz | Reabrir el micrófono al terminar de hablar y leer la respuesta de la API. Ver §12.1 C |
| `protocol.ts` | Debe ir en 1.8.0 (`npm run gen:api` trae `habla`, `VozRequest`, `VozEstado`, `ExplicarRequest` y `ExplicarResponse`) |
| Campos solo del front | `tipo_ruta` y `explicacion` de `RouteCard` no los envía la API: el front debe deducirlos o dejarlos opcionales |

La forma más rápida: `VITE_API_URL=https://ciudadania-api.vercel.app npm run gen:api` y usar los tipos de `src/api/schema.d.ts` en lugar del espejo manual.

### 12.1 Ajustes pedidos el 13-dic-2026: fotos, aviso de peligro y conversación por voz

> **Estado (1.8.0):** el front de la rama `feat/chat-continuo` ya hace A, B y C, y además sigue la conversación en "Tu situación" y "Tus puertas" con `POST /v1/explicar` (§4.9). Lo de abajo queda como referencia de qué se pidió.

Revisión de la app publicada (enti-app.vercel.app) contra la API en producción. La API ya hace las tres cosas; falta conectarlas en el front.

#### A. Fotos de documentos (`chat/AsistenteScreen.tsx`, `hooks/useOrientation.ts`)

Hoy `onFoto` muestra la foto y responde "Por ahora no leo fotos": la foto nunca se envía. La API sí la lee (probado en producción: una notificación de un juzgado sale como "Me llegó una demanda", con `card.documento` y la nota del plazo).

1. Comprimir en el navegador y mandar el base64 **sin** el prefijo `data:…;base64,` (límite 1,5 MB, §4.4):

```ts
import type { Foto } from "../api/protocol";

export async function prepararFoto(file: File): Promise<Foto> {
  const bmp = await createImageBitmap(file);               // respeta la orientación de la cámara
  const escala = Math.min(1, 1600 / Math.max(bmp.width, bmp.height));
  const c = document.createElement("canvas");
  c.width = Math.round(bmp.width * escala);
  c.height = Math.round(bmp.height * escala);
  c.getContext("2d")!.drawImage(bmp, 0, 0, c.width, c.height);
  bmp.close();
  for (const calidad of [0.8, 0.6, 0.45]) {
    const blob = await new Promise<Blob | null>((ok) => c.toBlob(ok, "image/jpeg", calidad));
    if (blob && blob.size <= 1_400_000) {
      const dataUrl = await new Promise<string>((ok) => { const r = new FileReader(); r.onload = () => ok(r.result as string); r.readAsDataURL(blob); });
      return { mime: "image/jpeg", base64: dataUrl.slice(dataUrl.indexOf(",") + 1) };
    }
  }
  throw new Error("La foto pesa mucho");
}
```

2. En `useOrientation`, aceptar `opts.foto` y mandarlo en el cuerpo: `{ text: relato, foto: opts.foto ?? null, answers, via, session_token, ...loc }`.
3. En `onFoto`: `const foto = await prepararFoto(file)` y enviar de una vez `run(relatoRef.current || "Me llegó este documento. ¿Qué hago?", [], { via: takeVia(), foto })`. Mientras llega, el `status` `leyendo_foto` dice "Estoy mirando el documento…". No guarde el base64 después de enviarlo.
4. Mostrar `card.documento` en la situación: `tipo_documento`, `entidad_emisora`, `asunto_general` y, si `menciona_plazo`, un aviso de que el documento trae un plazo.
5. Errores (solo si se mandó la foto **sin** texto): `bad_photo`, `photo_too_big` y `photo_unreadable` traen `message` listo para mostrar (§8.2). Con texto, si la foto falla, el turno sigue solo con el texto.
6. **Cambiar el texto de privacidad** de la hoja de la foto: hoy dice "La foto se queda en tu celular: no la enviamos ni la guardamos", y ya no es cierto. Texto sugerido: "La foto se lee para orientarte y se descarta: no la guardamos. Tápale o recórtale nombres y números de documento si puedes."

#### B. Aviso "¿Estás en peligro ahora?" y llamar (`chat/ruta.tsx`, `chat/AsistenteScreen.tsx`)

Desde 1.6.1, `card.emergencia` llega de dos formas (§7.6):

| `emergencia` | Cuándo | Qué hace el front |
|---|---|---|
| `triggered: true`, `submateria_id: "EMERGENCIA"` | Peligro claro ("me quiere matar", "me tiene encerrada", "le pega a mi mamá"…) | Lo de hoy: líneas arriba y grandes, sin "¿Es eso?" |
| `triggered: false` y `lineas` | Tema de violencia (violencia en la familia, violencia sexual, amenazas, niños en riesgo) o señales como "me empujó", aunque no haya peligro claro | **La ruta normal** (con "¿Es eso?" y sus puertas) **y además** el aviso `UrgenciaBanner` ("¿Estás en peligro ahora? Puedes llamar ya", con los botones `tel_url`) arriba de la conversación y de la situación |

- Separe las dos cosas: `const hayLineas = Boolean(card.emergencia?.lineas.length)` muestra el aviso; `const esEmergencia = card.submateria_id === "EMERGENCIA"` decide el flujo de emergencia. Hoy `isEmergencia` usa `lineas`, así que con 1.6.1 un caso de violencia en la familia saltaría la confirmación y la ruta.
- En voz, diga primero: "Si estás en peligro ahora, llama a la línea 155 o al 123." (los números de `lineas`).

#### C. Conversación por voz fluida (`chat/AsistenteScreen.tsx`, `hooks/useSpeech.ts`)

Hoy: lee con la voz del navegador, lee solo frases fijas ("Entiendo: tu caso es sobre…") y, después de hablar, la persona tiene que tocar el micrófono otra vez.

1. **Voz:** `useReadAloud` con `POST /v1/voz` y respaldo `speechSynthesis` (§4.8, código listo).
2. **Leer la respuesta de la API:** con `via: "voz_tiempo_real"`, los `token` traen 2 a 4 frases cortas para escuchar (§6.7). Cuando llegue `done`, lea `state.text` después de la frase del asistente.
3. **Turnos sin tocar nada:** si la conversación empezó por voz (`autoSpeak`), al terminar de hablar se vuelve a abrir el micrófono cuando la app espera una respuesta:

```ts
const hablaba = useRef(false);
useEffect(() => {
  const termino = hablaba.current && !voice.speaking;
  hablaba.current = voice.speaking;
  if (termino && autoSpeak && !mic.listening && ["contar", "pregunta", "confirmar", "no-es"].includes(phase)) mic.start();
}, [voice.speaking]); // eslint-disable-line react-hooks/exhaustive-deps
```

4. **Que el turno termine al callar:** en `useDictation`, `rec.continuous = false` (el navegador cierra el turno tras un silencio corto), o deje `continuous` y llame `stop()` tras ~1,5 s sin resultados nuevos.
5. **Interrumpir:** si la persona toca el micrófono mientras la app habla, `voice.cancel()` antes de `mic.start()`. No abra el micrófono mientras suena el audio (se escucharía a sí misma).
6. Si dos turnos seguidos llegan vacíos, deje de reabrir el micrófono y muestre "Toca el micrófono para seguir".

## 13. Rendimiento medido

**Producción (Vercel, 13-dic-2026, servicios reales, instancia caliente):**

| Canal | Caso | `route_card` | Primer `token` | `done` |
|---|---|---|---|---|
| SSE | Arriendo | 2,4–2,6 s | 3,0–3,2 s | 6,6–8,6 s |
| WebSocket | Alimentos / despido | 1,9–2,5 s | 2,4–3,1 s | 7,2–7,9 s |

Arranque en frío: +~4 s en la primera petición.

**Contenedor de pruebas (12-dic-2026, redacción con esfuerzo por defecto):**

| Conversaciones a la vez | Errores | Primer `status` p50 | `route_card` p50 / p90 | `done` p50 / p90 |
|---|---|---|---|---|
| 1 (8 consultas) | 0 | 0,28 s | 5,0 / 8,2 s | 15,0 / 21,4 s |
| 5 (10 consultas) | 0 | 0,30 s | 5,1 / 7,5 s | 15,2 / 19,4 s |
| 10 (20 consultas) | 0 | 0,29 s | 5,4 / 8,2 s | 18,0 / 22,4 s |

Con `COMPOSE_EFFORT=low` (el valor actual), Sonnet empieza a escribir en ~0,5 s en lugar de ~5 s; en 16 casos del equipo los textos tienen unas 309 palabras de media (263–377).

## 14. Cambios, fuentes de verdad y cómo cambiar el contrato

### Cambios

| Versión | Qué cambió |
|---|---|
| 1.12.0 | Métricas ciudadanas (§4.10): `GET /v1/publico/metricas/{resumen,series,entidades,materias,municipios,mapa}` (públicas, agregadas, con supresión de celdas menores que 5) y `POST /v1/metricas/eventos` (clics del front). Campo nuevo `Office.id`. Sin cambios en los mensajes del chat. **Número:** la rama `feat/primer-nivel` usa 1.11.0; esta va en 1.12.0. Si se integran en otro orden, al fusionar se deja la mayor y se juntan las dos filas de esta tabla |
| 1.11.0 | Fase 3 del primer nivel y reglas de Derecho (§6.2) y acciones de pantalla (§6.3). Nuevos mensajes `info` y `fuentes`. Campos opcionales: `status.audio_url`, `paso`, `progreso` y la etapa `procesando`; `clarifying_question.emergencia` y `acciones` (y más valores de `motivo`); `route_card.acciones`; `RouteCard.contraparte_rol`, `naturaleza_laboral`, `accion_propia`; `Door.detalle`; `/v1/explicar` `acciones`. Nuevos `GET /v1/voz/espera` y `GET /v1/voz/espera/{id}`. Textos de espera en tú. Grupos armados ya no cortan (ruta + 123 y 165). Croma: prompt propio para la primera respuesta, arranque en paralelo y respuesta parcial |
| 1.10.0 | Capa de primer nivel (§6.1). Campo opcional `motivo` en `clarifying_question` (`saludo`, `vago`, `vago_llm`, `sin_sentido`; null en las preguntas de aclaración de siempre). Sin un problema claro no hay tarjeta ni Croma; con violencia contra la persona no hay preguntas y la tarjeta trae siempre las líneas, aun si la IA no responde; si la base no cubre un problema claro, la explicación sale de Croma con fuentes oficiales. Correcciones: el filtro de frases ya no bota "delito", "culpa" o "le deben" sueltos (sí "es un delito", "te deben pagar"); `/v1/explicar` no toma "delito" suelto como pedir calificar; el avance del caso reconoce "¿Qué hago? No hubo acuerdo…" y vuelve a contar "acordamos", "quedamos en", "la sentencia" y "el acuerdo"; con `puente_desde` la tarjeta conserva `si_no_hay_acuerdo` y el avance se aplica sobre las puertas del motor |
| 1.9.1 | Sin campos nuevos (§7.10). Con `puente_desde`, la tarjeta toma las puertas, la conciliación y la remisión de `ruta_entiapp`; la redacción ya no recibe `ruta_entiapp`; todo `FUERA_DE_ALCANCE` trae `alcance` (`motivo` = `sin_conflicto` si no hay trámite). Datos: regla de alcance por inicio de palabra y con más señales de conflicto (herencia, socio, "a su nombre"); triage con agresión en curso ("le está pegando", "estoy escondida") y sin las falsas alarmas "tengo 15 años trabajando", "me pegó una infección" y la mención de un grupo armado sin amenaza actual (pasa a líneas sin corte); textos de la taxonomía sin palabras vetadas |
| 1.9.0 | Fuentes oficiales: la tarjeta trae `jurisprudencia` (sentencias ancla de la Corte Constitucional) y en `fuentes` las normas con enlace oficial que el equipo verificó con Croma; las guías de LegalApp solo se citan si no hay ninguna fuente oficial. `POST /v1/explicar` responde preguntas sobre leyes y sentencias consultando Croma por MCP y devuelve `fuentes` (§4.9); esas respuestas se guardan 30 días por tema y pregunta (la misma pregunta dicha distinto no vuelve a Croma). Avance del caso: `etapa` en la tarjeta y `rehacer_ruta` en `/v1/explicar`; las `answers` cuentan para las reglas. Sin Jev, un caso guardado en la base se usa si su similitud es ≥ 0,85 (`BASE_SIMILITUD_MIN`) en vez de volver a Croma. Voz: si la GPU está ocupada, el servidor reintenta; el audio de frases repetidas se guarda una hora. Croma se consulta también con encaje de Jev menor que 0,65 (antes 0,50) o sin Jev con confianza menor que 0,80 (`CROMA_ENCAJE_MIN`, `CROMA_CONFIANZA_MIN`) |
| 1.8.0 | Nuevo `POST /v1/explicar`: preguntas de seguimiento sobre la ruta ya entregada, por texto o voz, solo con los datos de la tarjeta; marca `nuevo_caso`, sugiere la `seccion` de la pantalla y responde con las líneas si hay peligro (§4.9). Nada cambia en los endpoints anteriores |
| 1.7.0 | Motor de ENTIAPP en la API (§7.10): regla de alcance antes de clasificar (un trámite sin conflicto responde `FUERA_DE_ALCANCE` con `alcance` y el enlace oficial, sin IA); `hechos` ("clave=valor") en `POST /v1/chat/stream` y en el mensaje WS `text`; la tarjeta trae `explicacion`, `alcance` y `ruta_entiapp`. Solo se agregan campos opcionales |
| 1.6.1 | Sin campos nuevos. Triage: más frases de peligro claro (amenazas de muerte, "me quiere matar", encierro, violación, golpes a la mamá); y `emergencia` con `triggered: false` en tarjetas normales de violencia en la familia, violencia sexual, amenazas y niños en riesgo, o con señales como "me empujó", para ofrecer las líneas sin cambiar la ruta (§7.6, §12.1 B) |
| 1.6.0 | Voz colombiana por región: `route_card` trae `habla`; `POST /v1/voz` acepta `habla` y elige la voz de esa región (si no hay, la colombiana neutra); `GET /v1/voz/estado` trae `regiones`. Solo se agregan campos opcionales |
| 1.5.0 | Lectura en voz alta: `GET /v1/voz/estado` y `POST /v1/voz` (§4.8). Opcional: sin el PC de la voz, responde 503 y la app sigue igual |
| 1.4.0 (teléfonos) | Sin campos nuevos: `telefono` de la sede y de los centros de conciliación sale siempre con los números en el formato vigente (antes, el texto de la fuente con indicativos viejos), igual en los datos del repo y en Postgres. Las líneas nacionales sin indicativo ya no toman el del departamento |
| 1.4.0 | Acciones de contacto. La sede (`Office`) trae `telefonos` (hasta 3, listos para marcar con el plan de la CRC: `texto`, `marcar`, `ext`, `tipo`, `tel_url` y `whatsapp_url` en celulares), `correo_url`, `como_llegar` (rutas en carro, transporte público, a pie, bicicleta y Waze, con `precision` y `nota`; sin el origen de la persona) y `vcard`. Los centros de conciliación traen `telefonos` y `correo_url`; las líneas de emergencia, `tel_url`. Solo se agregan campos: `telefono`, `correo` y `mapa_url` siguen igual |
| 1.3.0 (voz) | Sin cambios de mensajes: se corrige la privacidad de la voz. La API no recibe audio, pero el navegador puede enviarlo a su proveedor (Google en Chrome y Edge, Apple en Safari); aviso junto al micrófono (§10) |
| 1.3.0 (guía) | Sin cambios de mensajes: guía de integración completa (endpoints, errores, flujos, privacidad y pendientes del front), producción en `https://ciudadania-api.vercel.app`, cualquier origen permitido, reconexión del WebSocket (corte a los 300 s) y arranque en frío |
| 1.3.0 | Cada puerta trae `en_linea`: canales oficiales para radicar o informarse. La tarjeta trae `conciliacion` cuando la submateria se concilia: hasta 3 centros gratuitos del municipio, cuántos hay, una nota y el enlace al directorio SICAAC; es `null` si no aplica |
| 1.2.0 | Cada puerta (`Door`) trae `rol`, `que_atiende` y `norma` según la matriz de materias por entidades. En voz, la primera frase y la respuesta usan el trato de la persona (usted, tú o sumercé) |
| 1.1.0 | `via` en `POST /v1/chat/stream` y en el mensaje WS `text`; regla 7 (voz); `GET /v1/servicios` |
| 1.0.0 | Primera versión |

### Fuentes de verdad

- **Backend:** el contrato refleja siempre lo último de `feat/backend`. Se regenera desde el código; no se copia de otra rama. Si el código cambia y el contrato no, `tests/test_contract.py` falla.
- **Front:** la fuente de verdad es el front de noomesk en `main`. En conflictos de `apps/web` gana `main`.
- **Producción** (`https://ciudadania-api.vercel.app`) se despliega desde `main` (ver `docs/despliegue.md`).

### Cambiar el contrato

1. Cambie los modelos en `apps/api/app/schemas/` y, si rompe compatibilidad, `CONTRACT_VERSION` (`apps/api/app/schemas/ws.py`).
2. Desde `apps/api`: `uv run python ../../scripts/exportar_contrato.py`.
3. Actualice este documento (campos, ejemplos y la tabla de cambios).
4. Desde `apps/web`: `npm run gen:api` y `npx tsc -b`. El compilador señala lo que hay que ajustar en el front.
