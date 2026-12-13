# Contrato de la API · versión 1.3.0

Lo que el front puede esperar del backend (`apps/api`) por HTTP, SSE y WebSocket.

- **Fuente de verdad:** `contracts/openapi.json`, generado desde los modelos Pydantic con `scripts/exportar_contrato.py`. Una prueba (`apps/api/tests/test_contract.py`) falla si el código cambia y el archivo no.
- **Tipos del front:** `apps/web/src/api/schema.d.ts`, generados con `npm run gen:api`. `src/api/protocol.ts` solo les pone nombres cortos. No se escriben a mano.
- **Versión:** llega en el primer mensaje (`session.version`) y en `info.version` del OpenAPI. Un cambio que rompe (quitar un mensaje o un campo, o volver obligatorio algo que no lo era) sube la versión mayor. Agregar un mensaje o un campo sube la menor. **El cliente debe ignorar los mensajes y campos que no conozca.**

## HTTP

| Método y ruta | Para qué | Respuesta |
|---|---|---|
| `GET /health` | Qué está configurado (proveedor de IA, base, sesiones) y versiones de datos | 200 |
| `GET /health/deep` | Llama de verdad a cada servicio externo; guarda el resultado 60 s | 200 si todo responde, 503 si alguno falla |
| `GET /v1/servicios` | Estado de cada servicio: `fuente` (`nube`, `local` o `apagado`), `estado`, `ms`, `usos` y `respaldos` desde que arrancó la API. Sin URLs, llaves ni textos de error | 200 si todo está en la nube, responde y no usó el respaldo en 5 min; si no, 503 con el mismo cuerpo |
| `POST /v1/chat/stream` | Una consulta, respuesta en streaming (SSE) | 200 `text/event-stream`; 422 si el cuerpo no es válido |
| `POST /v1/session/delete` | Borra la sesión anónima `{ "session_token": "…" }` | 200 `{ "type": "session_deleted" }` |
| `GET /v1/offices?codigo=PER&lat=&lon=` o `&codigo_dane=` | Sedes cercanas de una puerta | 200 lista de `Office`; 404 código desconocido; 422 sin ubicación |
| `GET /docs` | Documentación interactiva | |

### `POST /v1/chat/stream`

```json
{
  "text": "Mi arrendador no me devuelve el depósito",
  "foto": { "mime": "image/jpeg", "base64": "…" },
  "codigo_dane": "11001",
  "lat": 4.65, "lon": -74.06,
  "session_token": "…",
  "answers": ["Sí, firmé contrato"]
}
```

Todo es opcional menos tener `text` o `foto`. Cada evento llega como `data: <ServerMessage>` seguido de una línea en blanco. El primero es `session` y el último siempre `done`.

## WebSocket `/v1/ws`

URL en producción: `wss://ciudadania-api.vercel.app/v1/ws` (local: `ws://localhost:8000/v1/ws`).

Se abre con el header `Origin` de un dominio permitido (`ALLOWED_ORIGINS`); si no, el servidor rechaza la conexión (HTTP 403). **En producción `ALLOWED_ORIGINS=*`: se acepta cualquier origen**, y HTTP/SSE responden CORS para cualquier origen. La API no usa cookies ni credenciales, así que abrirla no expone datos de nadie; el abuso lo frenan los límites por sesión y por IP.

### Duración de la conexión y reconexión

- **Vercel cierra toda conexión WebSocket a los 300 s** (máximo del plan Hobby), aunque haya actividad. También puede cerrarse por un despliegue nuevo o una falla de red.
- Al cerrarse (`close`), el cliente **reconecta con espera creciente** (1 s, 2 s, 4 s… máximo 30 s) y envía `start_session` **con el mismo `session_token`**. La sesión vive en Redis 2 horas, así que el servidor la reconoce y no crea otra. Si la sesión ya expiró, llega un `session` con un token nuevo: el cliente lo reemplaza.
- Si había `location`, se envía otra vez después de reconectar (la ubicación no sobrevive a la conexión).
- **Un turno en curso no se recupera** si la conexión se cae antes de `done`: el cliente reenvía el último `text` tras reconectar, o muestra el error y ofrece reintentar. Para no perder turnos, conviene reconectar de forma preventiva cuando la conexión lleve ~280 s abierta y no haya un turno en curso.
- Si el WebSocket no abre después de 3 intentos, use `POST /v1/chat/stream` (SSE): es el mismo turno y los mismos mensajes, y no tiene este límite.

### Arranque en frío

Tras ~5 minutos sin tráfico Vercel apaga la instancia; la primera petición siguiente espera a que arranque (ver `docs/despliegue.md` para la cifra medida). **El front debe llamar `GET /health` al abrir la app** (sin esperar la respuesta): así la instancia está lista cuando la persona termina de hablar o escribir.

```
cliente  → start_session {session_token?, mode?}
servidor → session {session_token, version}
cliente  → location {lat, lon} | {codigo_dane}          (opcional, vale para la sesión)
cliente  → text {text?, foto?, answers?}                 (o audio_chunk… + audio_end)
servidor → status* → route_card → status → token* → done
         | status* → clarifying_question → done         (falta un dato)
cliente  → delete_session
servidor → session_deleted
```

Un mensaje que no cumple el contrato responde `error` con `bad_message` y la conexión sigue abierta. Si se envía `text` antes de `start_session`, llega `error` con `no_session`.

## Reglas del turno (WS y SSE)

1. **`done` llega siempre, una sola vez, y es lo último del turno.** Pasa también con errores y con errores inesperados del servidor. El front puede dejar de mostrar "cargando" al recibirlo.
2. **`status` llega en menos de 300 ms** y se repite con textos distintos mientras se espera. Sirve para mostrar avance. Etapas: `recibido`, `leyendo_foto`, `buscando`, `consultando_fuentes`, `redactando`.
3. **`clarifying_question` cierra el turno:** sigue `done`, sin tarjeta. Con la respuesta, se envía otra vez el mismo relato con `answers` (máximo 3), y ese turno ya no pregunta.
4. **`route_card` llega como mucho una vez por turno y antes de cualquier `token`.** Los `token` se concatenan en orden: son la explicación en lenguaje sencillo.
5. **Emergencia:** si hay riesgo para la vida, llega una `route_card` con `submateria_id: "EMERGENCIA"` y `emergencia.lineas`, un solo `token` con un texto fijo (no lo escribe la IA) y luego `done`.
6. **`error`** trae un `message` que se puede mostrar tal cual. Si `fallback` es `guided_mode`, ofrezca el modo guiado.
7. **Voz (`via`: `nota_voz` o `voz_tiempo_real`, o sesión WS con `mode: "voice"`):** el primer `token` sale junto con la `route_card` y es una frase sin IA con la primera puerta y la sede. Después llegan 2 a 4 frases cortas para escuchar, que terminan en "En la pantalla tiene todo el detalle." La tarjeta trae todo lo demás. Mientras espera, el front cuenta en voz alta qué es la app, una frase corta a la vez; al terminar cada frase, si ya llegó un `token` (o una pregunta o un error) lo lee, y si no, dice otra. A los 30 s dice que está consultando las fuentes y a los 60 s que no se pudo procesar la solicitud, y cancela. Ninguna frase se corta a la mitad. Si empieza otra consulta, deja de leer. El audio nunca sale del navegador (spec 07 R5.4).

## Cambios

| Versión | Qué cambió |
|---|---|
| 1.3.0 (despliegue) | Sin cambios de mensajes: producción en `https://ciudadania-api.vercel.app`, cualquier origen permitido, reconexión del WebSocket (corte a los 300 s) y arranque en frío |
| 1.3.0 | Cada puerta trae `en_linea`: canales oficiales para radicar o informarse (`tipo` radicar o informacion, costo, si pide abogado, fecha de verificación). La tarjeta trae `conciliacion` cuando la submateria se concilia (requisito, opcional o depende): hasta 3 centros gratuitos del municipio, cuántos hay, una nota y el enlace al directorio SICAAC; es `null` si no aplica. Sugerencia para el front: mostrar `conciliacion` junto al paso previo y los canales como botones en cada puerta |
| 1.2.0 | Cada puerta (`Door`) trae `rol`, `que_atiende` y `norma` según la matriz de materias por entidades (vacíos si la matriz no la cubre). En voz, la primera frase y la respuesta usan el trato de la persona (usted, tú o sumercé) |
| 1.1.0 | `via` en `POST /v1/chat/stream` y en el mensaje WS `text`; regla 7 (voz); `GET /v1/servicios` |
| 1.0.0 | Primera versión |

## La tarjeta (`RouteCard`)

El servidor envía todos los campos, aunque estén vacíos (`""`, `[]` o `null`).

| Campo | Qué es |
|---|---|
| `tipo` | `coincidencia` (de la taxonomía), `nueva_verificada` (recién hallada en el registro oficial de trámites) o `mas_cercano` (lo más parecido; mostrar con cautela) |
| `submateria_id`, `submateria`, `rama` | El tema. `EMERGENCIA` y `FUERA_DE_ALCANCE` son especiales |
| `certeza` | `alta`, `media` o `baja`. Con `baja`, destacar la ayuda gratuita |
| `primera_puerta`, `otras_puertas` | Autoridades `{codigo, nombre}`. Siempre salen de la taxonomía, nunca de la IA |
| `requisito_previo`, `paso_previo`, `conciliacion_previa` | Qué hacer antes de ir |
| `que_llevar` | Hasta 4 documentos |
| `plazo`, `abogado`, `si_no_hay_acuerdo` | Plazo general, si necesita abogado y a dónde ir después |
| `normas`, `notas`, `fuentes` | Base legal y de dónde sale cada dato (`fuentes[].url` solo de dominios oficiales) |
| `sede` | La sede más cercana, o `null`. Si `sede.nota` empieza por "Esta sede es de otra puerta", no es la de la primera puerta |
| `remitir_a_persona` | `{motivo, a_quien}`: recomendar que una persona revise el caso |
| `documento` | Lo que se entendió de la foto (sin datos personales), o `null` |
| `emergencia` | Líneas de emergencia, o `null` |
| `aviso` | Aviso legal que se muestra siempre |

## Errores (`error.code`)

| Código | Cuándo | Qué hacer en el front |
|---|---|---|
| `rate_limited` | Más consultas por minuto de las permitidas en la sesión o en la IP (producción: 60 por sesión y 240 por IP) | Pedir que espere un minuto |
| `bad_message` | Mensaje WS fuera del contrato | Error de programación del front |
| `no_session` | `text` sin `start_session` | Enviar `start_session` |
| `bad_audio` | Audio inválido | Pedir que escriba |
| `llm_unavailable` | La IA no responde | Modo guiado |
| `internal` | Error inesperado del servidor | Modo guiado |
| `bad_photo` | La foto no se abre o no es una imagen | Pedir otra foto |
| `photo_too_big` | La foto pesa más de 1,5 MB | Comprimir antes de enviar |
| `photo_unreadable` | No se entiende el documento | Pedir otra foto o que lo cuente |

## Límites

| | |
|---|---|
| `text` | Hasta 4.000 caracteres |
| `foto` | JPEG, PNG o WebP, hasta 1,5 MB (base64). Se lee y se descarta, no se guarda |
| `answers` | Hasta 3 |
| `codigo_dane` | 5 dígitos |
| `lat`, `lon` | Dentro de Colombia (lat −5 a 14, lon −82 a −66) |
| Sesión | 2 horas sin uso. Solo guarda el token, nunca el relato |
| Turno | Máximo 55 s. Las fuentes externas tienen 30 s; si no responden, llega `tipo: "mas_cercano"` |

## Medido el 12 de diciembre de 2026 (contenedor de pruebas, servicios reales)

| Conversaciones a la vez | Errores | Primer `status` p50 | `route_card` p50 / p90 | `done` p50 / p90 |
|---|---|---|---|---|
| 1 (8 consultas) | 0 | 0,28 s | 5,0 / 8,2 s | 15,0 / 21,4 s |
| 5 (10 consultas) | 0 | 0,30 s | 5,1 / 7,5 s | 15,2 / 19,4 s |
| 10 (20 consultas) | 0 | 0,29 s | 5,4 / 8,2 s | 18,0 / 22,4 s |

Por etapa (p50 / p90): extracción 2,8 / 4,1 s; búsqueda y contraste 1,2 / 3,8 s; redacción 11,3 / 14,6 s.

Esas cifras son con la redacción en esfuerzo por defecto. Con `COMPOSE_EFFORT=low` (el valor actual), en la API local con servicios reales, para el caso de arriendo (3 corridas):

| Momento | Antes | Ahora |
|---|---|---|
| `route_card` | 3,8 s | 2,3–3,2 s |
| Primer `token` | 10,0 s | 3,5–4,4 s |
| `done` | 14 s | 7,7–8,5 s |

Con esfuerzo bajo, Sonnet empieza a escribir en ~0,5 s en lugar de ~5 s. En 16 casos del equipo los textos tienen unas 309 palabras de media (263–377), todas las secciones y 0 frases bloqueadas por el verificador.

## Fuentes de verdad

- **Backend:** el contrato refleja siempre lo último de `feat/backend`. Se regenera desde el código (paso 2 de abajo); no se copia de otra rama. Si el código cambia y el contrato no, `tests/test_contract.py` falla.
- **Front:** la fuente de verdad es el front de noomesk en `main`. Un front de prueba en otra rama no manda; en conflictos de `apps/web` gana `main`.
- **Producción** (`https://ciudadania-api.vercel.app`) se despliega desde `main` (ver `docs/despliegue.md`).

## Cambiar el contrato

1. Cambie los modelos en `apps/api/app/schemas/` y, si rompe compatibilidad, `CONTRACT_VERSION`.
2. Desde `apps/api`: `uv run python ../../scripts/exportar_contrato.py`.
3. Desde `apps/web`: `npm run gen:api` y `npx tsc -b`. El compilador señala lo que hay que ajustar en el front.
