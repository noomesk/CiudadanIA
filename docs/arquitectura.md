# Arquitectura de EntiApp

Estado al 13-dic-2026 · contrato 1.9.1.

## 1. Principios

1. **La IA entiende y explica; la puerta la decide un motor de reglas.** Claude extrae los hechos del relato y redacta en palabras sencillas. A qué entidad ir, si hay que conciliar y qué llevar salen de la taxonomía del equipo de Derecho (`data/json/taxonomia.json`) y de reglas YAML con su fuente (`apps/api/app/rules/`).
2. **Nada jurídico se inventa.** Cada norma, sentencia, entidad, dirección o teléfono sale de `data/` o de una fuente oficial (gov.co). Cada frase que redacta la IA pasa por `verify_log.verify_sentence`, que la descarta si cita una norma o un teléfono que no está en la ruta.
3. **Primero la seguridad.** El triage (sin IA) detecta peligro antes de todo y muestra las líneas para llamar.
4. **Sin datos personales.** No se guardan el relato, el audio ni la foto. Lo que sale hacia servicios externos son hechos abstraídos o palabras generales del tema.
5. **Todo tiene respaldo.** Si un servicio externo falla, la API sigue con los datos locales y lo informa en `/v1/servicios`.

## 2. Componentes

```mermaid
flowchart TB
    subgraph Cliente["Teléfono o computador"]
        W[App web PWA<br/>apps/web]
        SR[Dictado del navegador<br/>Web Speech API]
    end
    subgraph Vercel
        FE[enti-app.vercel.app<br/>archivos estáticos]
        API[ciudadania-api.vercel.app<br/>FastAPI en contenedor]
    end
    subgraph IA
        CL[Claude Haiku 5.5 · Sonnet 5.5]
        J[Jev · TypeSafe]
        V[Voyage AI · vectores]
    end
    subgraph Fuentes["Fuentes oficiales"]
        CR[Croma · API REST y servidor MCP<br/>SUIT · SIDN · Función Pública · Cortes · páginas gov.co]
    end
    subgraph Datos
        PG[(Postgres + pgvector<br/>ClickHouse Cloud)]
        CH[(ClickHouse Cloud<br/>eventos anónimos)]
        RD[(Redis · Upstash)]
        D[data/ en la imagen<br/>taxonomía, sedes, LegalApp, sentencias ancla]
    end
    VS[VoiceStudio · OmniVoice<br/>GPU del equipo, túnel ngrok]

    W --- FE
    SR -. texto .-> W
    W -->|SSE, WebSocket, JSON| API
    API --> CL
    CL -. MCP .-> CR
    API --> J
    API --> V
    API --> CR
    API --> PG
    API --> RD
    API --> CH
    API --> D
    API --> VS
```

| Componente | Dónde | Qué hace |
|---|---|---|
| App web | `apps/web`, Vercel (proyecto `enti-app`, se publica con cada commit a `main`) | Inicio con líneas de emergencia (nacionales y de ciudades, sin depender de la API), modo "Elegir mi tema", chat por voz o texto, foto de un documento, "Tu situación", "Tus puertas", hilo de preguntas, tarjetas, mapa, voz, letra grande; móvil primero y adaptada a computador |
| API | `apps/api`, Vercel (proyecto `ciudadania-api`, contenedor `Dockerfile.vercel`, se despliega con `scripts/desplegar_vercel.sh`) | Orquesta la consulta, decide la ruta, responde preguntas, sirve la voz |
| Datos del proyecto | `data/`, copiados en la imagen | Taxonomía (71 temas), reglas, 25.511 sedes, directorio de municipios, rutas de LegalApp, sentencias ancla, motor de EntiApp |
| Postgres + pgvector | ClickHouse Cloud (Postgres administrado) | Casos verificados (crece solo), documentos de LegalApp con vectores, matriz de entidades, centros de conciliación, plataformas de radicación, turnos para curaduría (7 días) |
| ClickHouse | ClickHouse Cloud | Un evento anónimo por consulta: tiempos por paso, tema, triage, proveedor, si se usó respaldo |
| Redis | Upstash | Sesiones anónimas (2 h), límites por sesión e IP, cachés de Croma (24 h), Jev (1 h), audio (1 h) y respuestas sobre leyes (30 días) |
| Voz | VoiceStudio en un PC con GPU, publicado por ngrok | Texto → audio con una sola voz fija (perfil bloqueado `co-neutro`) |

## 3. Una consulta, de punta a punta

```mermaid
sequenceDiagram
    autonumber
    actor P as Persona
    participant W as App
    participant A as API
    participant L as Claude Haiku
    participant J as Jev
    participant C as Croma
    participant G as Postgres
    participant S as Claude Sonnet

    P->>W: "El papá de mi hijo no paga la cuota"
    W->>A: POST /v1/chat/stream {text, via, foto?}
    A->>A: Triage (reglas). Si hay peligro: tarjeta de emergencia y fin
    A->>L: Extraer tema y hechos (sin nombres)
    A->>G: Documentos y casos parecidos (Voyage + pgvector)
    A->>J: ¿El tema encaja? ¿Estas guías sirven?
    alt Encaje bajo, fuera de la taxonomía o sin Jev con confianza media
        A->>G: Casos ya verificados parecidos
        A->>C: Si no alcanza: trámites SUIT
        Note over A,C: En segundo plano, un caso nuevo con normas, sentencias y páginas oficiales queda en la base
    end
    A->>A: Motor de reglas: puertas, conciliación, qué llevar, avance del caso
    A-->>W: route_card (ruta, sede, jurisprudencia, fuentes oficiales)
    A->>S: Explicar en palabras sencillas
    S-->>W: token… (cada frase verificada)
    A-->>W: done
```

Pasos en `apps/api/app/pipeline/` (orquestados por `orchestrator.py`):

| Paso | Archivo | Qué hace |
|---|---|---|
| Triage | `triage.py` + `rules/triage.yaml` | Frases de peligro claro cortan el flujo (155, 123, 141, 106…). Temas de violencia y señales de agresión agregan las líneas sin cortar la ruta |
| Foto | `photo.py` | Claude lee qué documento es (tipo, entidad, asunto, si menciona un plazo). La imagen se descarta |
| Extracción | `extract.py` | Claude Haiku: tema de la taxonomía, hechos sin datos personales, palabras de búsqueda, forma de hablar |
| Contraste | `contrast.py` | Jev confirma el encaje y las guías. Decide si hace falta buscar en fuentes oficiales (`CROMA_ENCAJE_MIN`, `CROMA_CONFIANZA_MIN`) |
| Base que crece | `refine.py`, `enrich.py` | Primero casos ya verificados (pgvector; sin Jev, similitud ≥ `BASE_SIMILITUD_MIN`); luego Croma SUIT; en segundo plano arma un caso nuevo verificado por código |
| Ruta | `route.py` + `rules/engine.py` | Taxonomía + reglas YAML. La certeza baja si el tema no encaja |
| Avance del caso | `etapa.py` | "Ya concilié y no cumplió", "no hubo acuerdo": pasa a la puerta de `si_no_hay_acuerdo` |
| Fuentes | `retrieve.py` | Normas con enlace oficial y sentencias ancla de la Corte Constitucional; LegalApp solo si no hay nada oficial |
| Sede | `locate.py` | Sede más cercana por coordenadas o municipio, con teléfonos listos para marcar y enlaces de cómo llegar |
| Redacción | `compose.py` | Claude Sonnet explica la ruta; en voz, frases cortas |
| Verificación y registro | `verify_log.py` | Quita frases con normas o teléfonos que no están en la ruta; evento anónimo a ClickHouse |

### Después de la ruta: seguir conversando

`POST /v1/explicar` responde preguntas sobre la ruta ya entregada:

- **Datos exactos** (dirección, teléfono, horario, qué llevar): los responde la app al instante con la tarjeta (`apps/web/src/chat/intenciones.ts`).
- **Explicaciones** ("no entiendo qué es conciliar"): Claude Haiku, solo con los datos de la tarjeta, e indica la `seccion` de la pantalla.
- **Leyes y sentencias** ("¿qué ley me respalda?"): Claude consulta Croma por **MCP** con una lista cerrada de herramientas públicas (normas, sentencias, trámites, páginas oficiales; las de datos de personas quedan apagadas) y devuelve los enlaces citados. Se guarda 30 días por tema y pregunta.
- **Peligro**: responde las líneas sin pasar por el modelo.
- **Otro problema**: `nuevo_caso`; el chat lo orienta como caso nuevo.
- **Avance del caso**: `rehacer_ruta`; la app pide la ruta otra vez con ese dato y cambia de puerta.

El front mantiene **un solo hilo** (`useHilo.ts`) entre el chat, "Tu situación" y "Tus puertas".

### Voz

```mermaid
flowchart LR
    T[Texto a decir] -->|"puertas" → "opciones"| Tr[Trozos: el primero corto]
    Tr --> Q[Cola de la pestaña<br/>lo que se dice antes que lo precargado]
    Q -->|POST /v1/voz| A[API]
    A -->|caché 1 h| RD[(Redis)]
    A -->|reintenta si la GPU está ocupada| VS[VoiceStudio<br/>perfil fijo co-neutro + semilla]
    Q -. si falla dos veces .-> N[Voz del navegador por 2 min]
```

- La app nunca escucha mientras habla, y al abrir el micrófono se calla.
- Al llegar a una pantalla en modo voz dice lo esencial y vuelve a escuchar.
- El dictado lo hace el navegador: nuestra API solo recibe texto.

## 4. Qué se guarda y dónde

| Dato | Dónde | Cuánto tiempo |
|---|---|---|
| Relato, audio, foto | En ningún lado (memoria del turno) | — |
| Conversación en pantalla | Memoria del navegador | Hasta cerrar la pestaña |
| Casillas de "Qué llevar" | `localStorage` del teléfono | Hasta borrarlas |
| Sesión anónima (token) | Redis | 2 h sin uso |
| Turno redactado para curaduría (sin nombres, cédulas, teléfonos ni correos) | Postgres | 7 días |
| Eventos de métricas (sin texto libre) | ClickHouse | — |
| Casos verificados (tema abstraído + fuentes oficiales) | Postgres | Permanente; crece con cada caso nuevo |
| Cachés de Croma, Jev, audio y respuestas sobre leyes | Redis | 24 h, 1 h, 1 h y 30 días |

Lo que sale hacia afuera:
- **Claude:** el relato, para entenderlo.
- **Croma:** palabras generales del tema.
- **Jev:** hechos abstraídos.
- **VoiceStudio:** el texto de la respuesta, nunca el relato.

El conector MCP de Anthropic no está cubierto por acuerdos de retención cero.

## 5. Si algo falla

| Falla | Qué pasa |
|---|---|
| Claude | Plantilla con los datos de la tarjeta; `/v1/explicar` responde 503 con un mensaje y la app responde con la tarjeta lo que puede |
| Jev | No baja la confianza; se consulta Croma si la confianza no es alta; los casos guardados se usan por similitud |
| Croma | Ruta con la taxonomía; preguntas sobre leyes con las normas de la tarjeta |
| Postgres / Voyage | Búsqueda léxica local con `data/` |
| Redis | Sesiones y límites en memoria |
| ClickHouse | Eventos a un archivo local o descartados; no afecta la respuesta |
| PC de la voz | `/v1/voz` 503; la app usa la voz del navegador |

`/v1/servicios` muestra el estado de cada uno (sin URLs ni llaves) y `/monitor` es el tablero interno (con contraseña).

## 6. Decisiones

| Decisión | Por qué |
|---|---|
| Motor de reglas en vez de dejar que la IA elija la puerta | Explicable, verificable por abogados y sin respuestas inventadas |
| Claude Haiku para extraer y responder, Sonnet para redactar | Haiku responde en ~1,5 s; Sonnet escribe mejor la explicación larga |
| Jev solo puede bajar la confianza | Un segundo juicio independiente sin que nadie más decida la puerta |
| Croma por MCP solo para preguntas de leyes | La búsqueda libre tarda 5–13 s y trae resultados poco pertinentes; la tarjeta usa sentencias ancla curadas, que son instantáneas |
| Base de casos que crece | La segunda persona con un problema parecido obtiene la respuesta en milisegundos sin volver a Croma |
| Voz en una GPU propia | Ningún proveedor configurado tenía GPU; una sola voz fija evita cambios de voz entre frases |
| PWA en vez de app nativa | Llega a cualquier celular con un enlace y se puede instalar en Android |
