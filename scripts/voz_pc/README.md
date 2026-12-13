# Voz de la app en el PC del equipo

La API (Vercel) lee en voz alta las respuestas con `POST /v1/voz`. La voz la genera **VoiceStudio** (modelo
OmniVoice, k2-fsa) en un PC con GPU NVIDIA, publicado por un túnel de **ngrok**. Si el PC está apagado, la API
responde 503 y la app sigue igual (el front usa la voz del navegador). Contrato: `docs/contrato-api.md` §4.8.

```
Front ──> API en Vercel ──POST /v1/voz──> túnel ngrok ──> PC: 127.0.0.1:3900 (Docker, GPU) ──> audio mp3
```

## Instalar (una vez por PC)

Requisitos: Docker Desktop con WSL2 y GPU (`docker info` muestra el runtime `nvidia`), ngrok con la cuenta
configurada (`ngrok config check`) y la clave en el `.env` de llaves (fuera del repo):

```
VOICESTUDIO_API_KEY=<python -c "import secrets; print(secrets.token_urlsafe(32))">
```

```powershell
powershell -ExecutionPolicy Bypass -File scripts\voz_pc\instalar.ps1 -EnvFile C:\ruta\a\.env
```

Registra la tarea programada **"CiudadanIA - voz"**, que corre `iniciar.ps1` cada vez que el usuario inicia sesión
(Docker Desktop vive en la sesión del usuario):

1. Abre Docker Desktop si no está abierto.
2. Descarga la imagen `ghcr.io/debpalash/voicestudio:stable` (~18 GB, solo la primera vez) y crea el contenedor
   `voicestudio`: GPU, solo en `127.0.0.1:3900`, `--restart unless-stopped`, modelos en el volumen `omnivoice-data`.
3. Abre ngrok con el dominio fijo de la cuenta y deja la URL en `%LOCALAPPDATA%\CiudadanIA\voz\url.txt`.
4. Calienta el modelo (la primera vez baja ~2,4 GB de pesos).

Registro: `%LOCALAPPDATA%\CiudadanIA\voz\voz.log`.

## Conectar la API

En Vercel (proyecto `ciudadania-api`), y luego redesplegar:

| Variable | Valor |
|---|---|
| `VOZ_URL` | La URL de `url.txt` (dominio fijo de ngrok, no cambia al reiniciar) |
| `VOZ_API_KEY` | La misma `VOICESTUDIO_API_KEY` |
| `VOZ_VOZ` | `co-neutro` (por defecto). Debe ser un perfil **bloqueado**: `alloy` y los demás nombres de OpenAI no son una voz fija, OmniVoice inventa una distinta en cada audio (hombre en una frase, mujer en la siguiente) |
| `VOZ_SEMILLA` | `20261213` (por defecto): la misma semilla en cada audio |
| `VOZ_VELOCIDAD` | `1.0` (0,25 a 4,0) |
| `VOZ_VOCES` | Voz colombiana por región: `{"neutro":"co-neutro","paisa":"co-paisa",…}` (ver abajo). En producción: `{"neutro":"co-neutro"}` |
| `VOZ_INSTRUCCIONES` | Etiquetas de OmniVoice, p. ej. `female, middle-aged, low pitch`. El texto libre ("tono cálido") se ignora |

Otras: `VOZ_FORMATO` (`mp3`), `VOZ_MAX_CARACTERES` (1500), `VOZ_POR_MINUTO` (30 por IP), `VOZ_TIMEOUT_S` (120).

## Una sola voz: el perfil `co-neutro`

Desde el 13-dic-2026 (tarde) el perfil **`co-neutro`** (id `9b3a0067`) es una voz sintética **diseñada** en VoiceStudio (no es la voz de ninguna persona real): instruct `male, elderly, very low pitch`, idioma Spanish, **bloqueada** sobre la muestra `history_id b6adea9b` con `seed 7606` (tono medido ~120 Hz). Al estar bloqueada, todas las frases salen con la misma voz.

La voz anterior ("Spanish Companion": mujer joven, id `3706e7cb`) sigue en el PC con el nombre **`co-neutro-anterior`**. Respaldo de la muestra actual: `%LOCALAPPDATA%\CiudadanIA\voz\respaldo-voz`.

Cómo rehacerla (con la clave de `.env`):

1. `POST /profiles` con `kind=design`, instruct `male, elderly, very low pitch`, `vd_states` `Gender=male`, `Age=elderly`, `Pitch="very low pitch"`, idioma Spanish y `seed 7606` → devuelve el `profile_id`.
2. Si la muestra `b6adea9b` sigue en `GET /history`, pasar al paso 3 con ese id. Si el historial se perdió: `POST /generate` (multipart) con ese instruct, `language=Spanish`, `seed=7606`, el `profile_id` y el texto de bienvenida de la app → queda en `GET /history` con su `id`.
3. `POST /profiles/{profile_id}/lock` (formulario) con `history_id` y `seed=7606` → el perfil queda fijo sobre esa muestra.
4. `PUT /profiles/{profile_id}` con `name=co-neutro` (antes, renombrar o borrar el perfil que tenga ese nombre).

**Al cambiar la voz, borrar la caché de audio:** la API guarda los audios en Redis con llaves `voz:*` que llevan el nombre de la voz (no su id), así que tras cambiar el perfil `co-neutro` hay que borrar las llaves `voz:*` (si no, durante su TTL de 1 h se siguen oyendo audios con la voz anterior).

El acento sigue sin controlarse: OmniVoice no tiene acentos para el español. Para que suene colombiana hay que clonar una voz real con consentimiento (abajo).

## Voz colombiana (perfiles clonados)

OmniVoice habla español (`VOZ_IDIOMA=es`), pero no tiene un ajuste de acento para el español: la voz por defecto suena con acento de España. Para la demo del 13-dic-2026 se dejó así. Para que suene colombiana se **clona** una voz a partir de una grabación corta. Solo se clonan voces de personas que lo autoricen (la propia o de alguien del equipo que firme su consentimiento); nunca voces de terceros, de internet ni de otros sistemas de voz.

1. Graben 10 a 20 s, en un lugar sin ruido, leyendo con naturalidad (celular o micrófono del PC; WAV o MP3):

   > "Hola, le habla la asistente de orientación en justicia. Cuénteme con calma qué le pasó y le digo a qué entidad puede acudir primero, qué documentos llevar y dónde queda la sede más cercana."

2. En este PC abran VoiceStudio (`http://127.0.0.1:3900`; la página no se publica por el túnel), vayan a las voces o perfiles y creen una voz **clonada** con esa grabación:
   - nombre: **`co-neutro`** (exacto) para la voz general; para una región, `co-` más la `habla`: `co-rolo`, `co-cundiboyacense`, `co-paisa`, `co-costeno`, `co-santandereano`, `co-valluno`, `co-pastuso`, `co-llanero`;
   - idioma: español; texto de referencia: lo que se leyó, palabra por palabra;
   - acepten el registro de consentimiento que pide VoiceStudio.
3. `co-neutro` es la voz que usa la API (`VOZ_VOZ` y `VOZ_VOCES`): si clonan una voz colombiana con ese nombre (borrando antes el perfil sintético), se usa de inmediato, sin redesplegar.
4. Para una región nueva agreguen su perfil a `VOZ_VOCES` en Vercel y redesplieguen. Sin voz propia, esa región usa `co-neutro`.

Prueba local: `POST http://127.0.0.1:3900/v1/audio/speech` con `{"model":"omnivoice","input":"…","voice":"co-neutro","language":"es"}` y la clave de `.env`.

## Operar

- ¿Está arriba? `GET https://ciudadania-api.vercel.app/v1/voz/estado` → `{"disponible": true, …}`.
- Interfaz de VoiceStudio en el PC: http://localhost:3900 (pide la clave). Ahí se crean perfiles de voz.
- Reiniciar todo: `Start-ScheduledTask -TaskName "CiudadanIA - voz"`.
- Actualizar VoiceStudio: `docker rm -f voicestudio; docker pull ghcr.io/debpalash/voicestudio:stable` y reiniciar la tarea.
- Desinstalar: `Unregister-ScheduledTask -TaskName "CiudadanIA - voz" -Confirm:$false; docker rm -f voicestudio`.

## Límites y cuidados

- **Licencia:** la app es AGPL-3.0 y los pesos por defecto de OmniVoice son **CC-BY-NC (no comercial)**. Sirve para
  la demo; para producción en la entidad hay que usar otro motor o revisar la licencia.
- **Privacidad:** al PC solo llega el texto de la respuesta (lo que dice la app), nunca el relato ni audio de la persona.
- **Disponibilidad:** depende de que el PC esté encendido, con sesión iniciada y con internet. La tarea arranca al
  iniciar sesión, no antes (Docker Desktop lo exige).
- El túnel es público pero VoiceStudio exige la clave en cada petición; en el PC solo escucha en `127.0.0.1`.
