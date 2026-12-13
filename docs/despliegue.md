# Despliegue

| | App (front) | API (backend) |
|---|---|---|
| URL | https://enti-app.vercel.app | https://ciudadania-api.vercel.app |
| Proyecto de Vercel | `enti-app` (equipo del front), conectado a GitHub | `ciudadania-api`, sin conexión a GitHub |
| Cómo se publica | Solo: cada commit a `main` se publica; las otras ramas dan vistas previas | `scripts/desplegar_vercel.sh` desde `main` (abajo) |
| Orden al cambiar el contrato | Después de la API | Primero |

La app se llama **EntiApp**. El proyecto de la API conserva el nombre inicial del proyecto (`ciudadania-api`), igual que su URL y la carpeta `CiudadanIA-pruebas`: no se renombran para no romper el despliegue ni los enlaces.

## Backend

| | |
|---|---|
| **URL de la API** | https://ciudadania-api.vercel.app |
| WebSocket | `wss://ciudadania-api.vercel.app/v1/ws` |
| SSE | `POST https://ciudadania-api.vercel.app/v1/chat/stream` |
| Documentación interactiva | https://ciudadania-api.vercel.app/docs |
| Estado de los servicios | https://ciudadania-api.vercel.app/v1/servicios |
| Contrato | `docs/contrato-api.md` y `contracts/openapi.json` (versión 1.9.1) |
| Orígenes | Cualquiera (`ALLOWED_ORIGINS=*`) |
| Dónde corre | Vercel, proyecto `ciudadania-api` (plan Hobby), imagen de contenedor `Dockerfile.vercel` con Fluid compute |

## Para el front

```bash
# apps/web/.env
VITE_API_URL=https://ciudadania-api.vercel.app
```

`src/api/ws.ts` cambia `https` por `wss` solo. Sin claves: la API es pública y anónima.

- **Cualquier origen:** `ALLOWED_ORIGINS=*` (CORS `*` y WebSocket abierto a cualquier dominio). Para cerrarlo luego, ponga la lista de dominios separada por comas.
- **El WebSocket se cierra a los 300 s** (límite de Vercel Hobby): el front reconecta y reenvía `start_session` con el mismo `session_token`. Reglas completas en `docs/contrato-api.md` → *Duración de la conexión y reconexión*.
- Límites: 60 consultas por minuto por sesión y 240 por IP (`TRUST_PROXY=true`: la IP real sale de `x-forwarded-for`, no la del proxy de Vercel).

## Arranque en frío y cómo calentar

Vercel apaga la instancia tras ~5 min sin tráfico. Medido el 13-dic-2026: **la primera petición en frío tarda ~4 s**; caliente, `/health` responde en ~0,35 s.

En Hobby no se puede dejar una instancia siempre encendida, y las tareas programadas de Vercel corren como mucho cada 15 min (menos que los 5 min que dura caliente). Por eso se calienta desde fuera:

1. **El front llama `GET /health` al abrir la app** (sin esperar la respuesta). Mientras la persona habla o escribe, la instancia arranca. Es lo más útil y no cuesta nada.
2. **Durante la demo**, en cualquier equipo encendido: `scripts/mantener_caliente.sh` (llama `/health` cada 4 min; Ctrl+C para parar).
3. **Sin equipo encendido:** un monitor gratuito externo (cron-job.org cada 2–4 min, o UptimeRobot cada 5 min) apuntando a `https://ciudadania-api.vercel.app/health`. Hay que crear la cuenta; no queda en el repo.
4. **Para que no se apague nunca:** plan Pro de Vercel, o mover el contenedor a un servicio con instancia mínima encendida. No hace falta para la demo.

Justo antes de presentar, abra `/health` y `/v1/servicios`: la segunda confirma que todos los servicios están en la nube.

Medido al desplegar (13-dic-2026, servicios reales, caso de arriendo y de alimentos):

| | `route_card` | primer `token` | `done` |
|---|---|---|---|
| SSE | 2,6 s | 3,1 s | 6,6 s |
| WebSocket | 2,4 s | 3,0 s | 7,9 s |

## Servicios que usa (todos en la nube, `REQUIRE_CLOUD=true`)

Anthropic, Postgres + pgvector, Voyage, Redis (Upstash), Jev (TypeSafe), Croma y ClickHouse. Si alguno queda en su alternativa local, la API no arranca; las caídas en marcha se ven en `/v1/servicios`.

## Tablero interno `/monitor`

`https://ciudadania-api.vercel.app/monitor` (HTTP Basic, fuera del contrato público). Usuario `monitor`; la contraseña está **solo** en `CiudadanIA-pruebas/.env` (`MONITOR_PASSWORD`, generada con `secrets` de Python, 32 caracteres) y en la variable de Vercel del mismo nombre. Nunca en el repo. Sin la clave responde 401; si se borra la variable, responde 404.

Para cambiarla: genere otra, reemplace la línea en `CiudadanIA-pruebas/.env` y súbala a Vercel sin mostrarla:

```bash
grep '^MONITOR_PASSWORD=' ../CiudadanIA-pruebas/.env | cut -d= -f2- | tr -d '\r\n' | npx vercel env add MONITOR_PASSWORD production --force --token "$VERCEL_TOKEN"
VERCEL_TOKEN=… scripts/desplegar_vercel.sh
```

## Volver a desplegar

Se despliega **desde `main`**, con la línea de comandos (el proyecto no está conectado a GitHub). Requiere el token de Vercel (está en `CiudadanIA-pruebas/.env`, fuera del repo; nunca en el repo).

```bash
VERCEL_TOKEN=… scripts/desplegar_vercel.sh
```

Cambiar una variable (por ejemplo, limitar los orígenes al dominio del front):

```bash
printf '%s' 'https://<front>.vercel.app,http://localhost:5173' | npx vercel env add ALLOWED_ORIGINS production --force --token "$VERCEL_TOKEN"
VERCEL_TOKEN=… scripts/desplegar_vercel.sh
```

`.vercelignore` limita lo que se sube a la API y sus datos (nada de `apps/web`, `eval`, `.env` ni `.git`). El proyecto no está conectado a GitHub: se despliega desde la CLI.
