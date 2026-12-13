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
| `VOZ_VOZ` | `alloy` (voz por defecto del motor) o el id de un perfil creado en VoiceStudio |
| `VOZ_VELOCIDAD` | `1.0` (0,25 a 4,0) |
| `VOZ_INSTRUCCIONES` | Estilo opcional, p. ej. `tono cálido y pausado` |

Otras: `VOZ_FORMATO` (`mp3`), `VOZ_MAX_CARACTERES` (1500), `VOZ_POR_MINUTO` (10 por IP), `VOZ_TIMEOUT_S` (120).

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
