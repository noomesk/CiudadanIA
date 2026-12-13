# EntiApp · ¿A qué puerta toco?

**Equipo EntiApp** · GovTech Hackathon 2026 (12 y 13 de diciembre, Universidad del Rosario) · Track Justicia · Reto del Ministerio de Justicia y del Derecho: [¿A qué puerta toco?](https://hack.usecroma.com/retos/a-que-puerta-toco)

La persona cuenta su problema con sus palabras (escribiendo, hablando o con la foto de un documento) y EntiApp le dice **a qué entidad ir primero, si debe conciliar antes, qué llevar, dónde queda la sede más cercana y en qué normas y sentencias se basa**. Si está en peligro, le muestra primero las líneas para llamar. Y puede seguir preguntando, por voz o por texto, hasta entender qué hacer.

Está pensada primero para el celular (se instala como app, PWA) y se adapta a tableta y computador. Tiene modo de letra grande, se puede usar solo con la voz y no pide nombres, cédulas ni cuentas.

> EntiApp orienta: no es asesoría legal ni reemplaza a un abogado.

| | |
|---|---|
| **App** | https://enti-app.vercel.app |
| **API** | https://ciudadania-api.vercel.app ([documentación interactiva](https://ciudadania-api.vercel.app/docs) · [estado de los servicios](https://ciudadania-api.vercel.app/v1/servicios)) |
| **Contrato de la API** | versión 1.9.1 · [docs/contrato-api.md](docs/contrato-api.md) · [contracts/openapi.json](contracts/openapi.json) |

> El proyecto empezó con el nombre *CiudadanIA*. Por eso la URL de la API (`ciudadania-api`), la carpeta del repositorio y algunos nombres internos lo conservan: cambiarlos rompería el despliegue. La app es **EntiApp**.

---

## Construido con

### Aliados principales

| | Para qué lo usamos |
|---|---|
| ![Croma](https://img.shields.io/badge/Croma-registros_oficiales-0B5FFF) | **Fuentes oficiales del Estado colombiano.** Por su API buscamos trámites (SUIT), normas (SIDN de la Rama Judicial y Gestor Normativo de Función Pública), sentencias (Corte Constitucional) y páginas oficiales de las entidades. Por su **servidor MCP conectado a Claude**, el asistente busca en esas fuentes cuando la persona pregunta "¿qué ley me respalda?" o "¿hay sentencias?", y cita solo enlaces gov.co. Con Croma el equipo verificó las normas y armó las sentencias ancla por tema. |
| ![Claude](https://img.shields.io/badge/Claude-Anthropic-D97757?logo=anthropic&logoColor=white) | **Entender y explicar, nunca decidir la puerta.** Claude Haiku 5.5 extrae los hechos del relato (sin datos personales), lee la foto de un documento, responde las preguntas de seguimiento y consulta Croma por MCP. Claude Sonnet 5.5 redacta la explicación en palabras sencillas, arma casos nuevos con fuentes oficiales y revisa la calidad de las respuestas. |
| ![TypeSafe](https://img.shields.io/badge/TypeSafe-Jev-111111) | **Juicios de sí o no con probabilidad.** Jev contrasta la clasificación: "¿el problema es de este tema?", "¿esta guía o este trámite le sirve?". Solo puede bajar la confianza, nunca cambiar la puerta; y cuando el encaje es bajo, activa la búsqueda en fuentes oficiales con Croma. |
| ![ClickHouse](https://img.shields.io/badge/ClickHouse-Cloud-FFCC01?logo=clickhouse&logoColor=black) | **Datos.** ClickHouse Cloud guarda las métricas anónimas de cada consulta (tiempos, tema, si hubo aviso de peligro; nunca el relato). Su **Postgres administrado con pgvector** guarda la base de casos verificados que crece con cada consulta nueva, los documentos de LegalApp con sus vectores y el directorio de entidades y centros de conciliación. |

### Otros servicios y datos

| Servicio | Uso |
|---|---|
| ![Vercel](https://img.shields.io/badge/Vercel-000000?logo=vercel&logoColor=white) | Aloja la app (PWA) y la API (contenedor con Fluid compute). |
| Voyage AI | Vectores para buscar casos y documentos parecidos. |
| ![Upstash](https://img.shields.io/badge/Upstash-Redis-00E9A3?logo=redis&logoColor=white) | Sesiones anónimas (2 h), límites de uso y cachés (Croma, Jev, audio y respuestas sobre leyes). |
| VoiceStudio (OmniVoice) | Voz de la app, generada en una GPU del equipo y publicada por un túnel. Una sola voz fija. |
| Web Speech API | Dictado en el navegador (el audio nunca llega a nuestra API). |
| Datos | LegalApp del Ministerio de Justicia, taxonomía de 71 temas y reglas del equipo de Derecho, 25.511 sedes georreferenciadas, centros de conciliación de datos.gov.co (SICAAC), 86 sentencias ancla de la Corte Constitucional. |

---

## Cómo se usa la app

### En la página de inicio

- **Ir al chat**: cuentas tu problema con tus palabras (pasos 1 a 6).
- **Elegir mi tema**: si prefieres no escribir, eliges el área (familia, arriendo, trabajo…) y luego el tema; la app arma la misma ruta.
- **Letra grande** (arriba a la derecha): agranda la letra en toda la app. El teléfono la recuerda.
- **Tu municipio** (ícono de ubicación): eliges el municipio o usas tu ubicación para que la sede que aparece sea la más cercana. La ubicación no se guarda.
- **Líneas de emergencia**: la tarjeta roja del final trae las líneas nacionales gratuitas (123 emergencias, 155 violencia contra la mujer, 141 ICBF, 106 salud mental, 122 Fiscalía, 165 GAULA contra secuestro y extorsión) y las de Bogotá, Medellín, Cali y Bucaramanga (algunas por WhatsApp). En el celular se llaman con un toque; en el computador muestran el número con el botón **Copiar número**. Cada número sale de una página oficial (gov.co).

### 1. Cuenta tu problema

Abre https://enti-app.vercel.app y toca **Ir al chat**. Toca el micrófono y habla, o escribe, como se lo contarías a alguien: *"El arrendador no me devuelve el depósito"*. También puedes tocar la cámara y subir la foto de una citación, una carta o una demanda: la app lee qué documento es y lo descarta.

No hace falta saber de leyes ni dar nombres o cédulas.

### 2. Confirma el tema

El asistente te dice qué entendió (*"Tu caso es sobre arriendo. ¿Es eso?"*). Si dices que no, te muestra temas parecidos. Si cuentas algo de violencia o peligro, arriba aparece **"¿Estás en peligro ahora? Puedes llamar ya"** con botones para llamar al 155, 123, 141 u otra línea.

<img src="docs/img/1-chat-peligro.png" width="260" alt="Aviso de peligro con botones para llamar y la pregunta de confirmación">

### 3. Sigue conversando en el mismo chat

Con la ruta lista, debajo aparecen tarjetas: **Tu puerta, Dónde queda, Qué llevar, ¿Conciliar antes?, Tu caso**. Tócalas o pregunta lo que no entiendas (*"no entiendo qué es conciliar"*, *"¿qué ley me respalda?"*). Las respuestas son cortas y traen su tarjeta.

<img src="docs/img/2-chat-tarjetas.png" width="260" alt="Tarjetas de la ruta dentro del chat">

### 4. Tu situación y tus opciones

**Ver mi situación** explica en qué tipo de caso se enmarca lo que contaste. **Ver mis opciones** muestra la ruta completa: a qué entidad ir, si hay que conciliar y dónde gratis, la lista de qué llevar (se puede marcar), la sede más cercana con *Cómo llegar* y *Llamar*, **lo que ha dicho la Corte** y las fuentes oficiales. Cada fuente aparece con su nombre (por ejemplo, *LegalApp (MinJusticia)* o la norma con su enlace) y la ruta dice si fue revisada por el equipo de Derecho o armada con fuentes oficiales.

En ambas pantallas la barra de abajo sigue la conversación: pregunta por voz o texto, y **Chat** te devuelve al chat con todo lo que hablaste.

<img src="docs/img/3-situacion-preguntas.png" width="260" alt="Preguntas en Tu situación"> <img src="docs/img/4-puertas-corte.png" width="260" alt="Lo que ha dicho la Corte en Tus puertas">

### 5. Cuéntale cómo te fue

Si ya fuiste a la primera puerta, dilo: *"ya conciliamos y no ha cumplido"*. La ruta cambia a la puerta siguiente (por ejemplo, del centro de conciliación al juzgado de familia) y te pide llevar el acta.

### 6. Por voz, sin tocar la pantalla

Si empiezas hablando, la app te responde en voz alta y vuelve a escucharte sola. Puedes decir:

| Di | Qué pasa |
|---|---|
| "sí" / "no es eso" | Confirma o corrige el tema |
| "ver mis opciones" / "ver mi situación" | Cambia de pantalla |
| "volver al chat" | Regresa al chat |
| "abre el mapa" / "¿cómo llego?" | Abre la ruta a la sede en el mapa |
| "¿qué ley me respalda?" | Busca normas y sentencias en fuentes oficiales |
| "contar otro problema" | Empieza un caso nuevo |

El botón **Detener** corta la voz o la espera cuando quieras decir otra cosa.

Más detalle, con los casos de demostración: [docs/como-usar.md](docs/como-usar.md).

---

## Arquitectura

```mermaid
flowchart LR
    P([Persona]) -->|texto, voz, foto| W[App web PWA<br/>React · Vercel]
    W -->|SSE / WebSocket| A[API FastAPI<br/>Vercel]
    W -->|preguntas de seguimiento| A
    W -->|audio| A
    subgraph Decide["Decide la puerta (sin IA)"]
        T[Triage de riesgo]
        R[Motor de reglas<br/>taxonomía + YAML]
    end
    A --> T --> R
    A <-->|extraer, explicar| CL[Claude<br/>Haiku · Sonnet]
    A <-->|¿encaja? ¿sirve?| J[Jev · TypeSafe]
    A <-->|SUIT · SIDN · Corte| CR[Croma<br/>API y MCP]
    CL <-->|MCP| CR
    A <--> PG[(Postgres + pgvector<br/>ClickHouse Cloud)]
    A <--> RD[(Redis · Upstash)]
    A --> CH[(ClickHouse<br/>métricas anónimas)]
    A <-->|voz| VS[VoiceStudio<br/>GPU del equipo]
```

Principio central: **la IA entiende y explica; la puerta la decide un motor de reglas** con la taxonomía del equipo de Derecho. Cada dato que se muestra sale de `data/` o de una fuente oficial, y cada frase redactada pasa una verificación que quita normas o teléfonos que no estén en la ruta.

Detalle de componentes, flujo de una consulta, qué se guarda y dónde, y cómo se degrada si un servicio falla: [docs/arquitectura.md](docs/arquitectura.md). Paso a paso del backend: [docs/secuencia-backend.md](docs/secuencia-backend.md).

---

## Estructura del proyecto

```
/
├─ apps/
│  ├─ web/                    App: React 19 + TypeScript + Vite + Tailwind, PWA
│  │  └─ src/
│  │     ├─ chat/             Asistente, Tu situación, Tus puertas, hilo de preguntas, tarjetas, mapa
│  │     ├─ screens/          Inicio y modo "Elegir mi tema"
│  │     ├─ components/       Encabezado, barra inferior, líneas de emergencia, selector de municipio
│  │     ├─ hooks/            Orientación (SSE/WS), dictado, voz y preferencias
│  │     ├─ api/              Cliente y tipos del contrato
│  │     ├─ data/             Líneas de emergencia y normas verificadas
│  │     └─ lib/              Fuentes legibles, teléfonos, fotos, navegación
│  └─ api/                    API: FastAPI, Python 3.12, uv
│     ├─ app/
│     │  ├─ api/              Endpoints: chat SSE, WebSocket, explicar, voz, sedes, salud, monitor
│     │  ├─ pipeline/         Triage, extracción, contraste (Jev/Croma), ruta, avance del caso, redacción, verificación
│     │  ├─ rules/            Motor de reglas + reglas YAML + triage.yaml
│     │  ├─ llm/              Cliente de Claude, Croma por MCP, prompts
│     │  ├─ integrations/     Croma, Jev, Redis, VoiceStudio
│     │  ├─ db/ rag/          Postgres, carga de data/, búsqueda de documentos
│     │  └─ observability/    Eventos anónimos (ClickHouse)
│     └─ tests/               404 pruebas, sin servicios externos
├─ data/                      Datos del equipo de Derecho y de Croma (no se modifican desde el código)
├─ contracts/openapi.json     Contrato generado desde el código
├─ docs/                      Arquitectura, uso, contrato, despliegue
├─ eval/                      Casos y ejecutor de la evaluación
├─ scripts/                   Despliegue, carga de datos, voz en el PC
└─ Dockerfile.vercel          Imagen de la API en Vercel
```

## Tecnologías

| Capa | Tecnologías |
|---|---|
| App | React 19, TypeScript 7, Vite 8, Tailwind 4, vite-plugin-pwa, Web Speech API, `speechSynthesis` de respaldo |
| API | Python 3.12, FastAPI, Pydantic 2, uvicorn, SDK de Anthropic (con conector MCP), httpx, psycopg 3, redis-py, uv |
| IA | Claude Haiku 5.5 y Sonnet 5.5 (Anthropic), Jev (TypeSafe), Voyage AI (`voyage-4-lite`), OmniVoice (VoiceStudio) |
| Datos | Postgres + pgvector y ClickHouse (ClickHouse Cloud), Redis (Upstash), archivos JSON/CSV de `data/` |
| Infraestructura | Vercel (app y API en contenedor), GitHub, túnel ngrok para la voz |
| Calidad | pytest (404 pruebas), contrato OpenAPI verificado en las pruebas, pruebas de punta a punta con Playwright en Edge |

---

## Cómo correrlo en local

Requisitos: Python 3.12, [uv](https://docs.astral.sh/uv/) y Node 20 o superior.

```bash
# API (sin claves: datos locales, búsqueda léxica, Claude simulado)
cd apps/api
uv sync
cp ../../.env.example .env          # PowerShell: Copy-Item ..\..\.env.example .env
uv run uvicorn app.main:app --reload --port 8000     # http://localhost:8000/docs
uv run pytest                        # 404 pruebas, sin servicios externos

# App
cd apps/web
npm ci
cp .env.example .env                 # VITE_API_URL=http://localhost:8000 y VITE_USE_MOCK=false para la API real
npm run dev                          # http://localhost:5173
```

Sin `VITE_USE_MOCK` la app funciona con datos de ejemplo y sin red (aparece el aviso *Maqueta*); sirve para revisar el diseño sin gastar créditos.

> **Ojo con los créditos.** Con `LLM_PROVIDER=auto` y `ANTHROPIC_API_KEY` definida, la API llama a Claude de verdad. Para probar gratis: `LLM_PROVIDER=mock`.

Cada servicio externo (Redis, Postgres, Voyage, Jev, Croma, ClickHouse, voz) se activa con su variable en `.env` y tiene respaldo local: si falla, la API sigue con los datos de `data/`.

Despliegue: [docs/despliegue.md](docs/despliegue.md). Voz en el PC del equipo: [scripts/voz_pc/README.md](scripts/voz_pc/README.md).

---

## Documentación

| Documento | Contenido |
|---|---|
| [docs/como-usar.md](docs/como-usar.md) | Guía de uso y casos de demostración |
| [docs/arquitectura.md](docs/arquitectura.md) | Componentes, flujo, datos, privacidad, degradación |
| [docs/secuencia-backend.md](docs/secuencia-backend.md) | Una consulta paso a paso (diagrama de secuencia) |
| [docs/contrato-api.md](docs/contrato-api.md) | Endpoints, mensajes, tarjeta de ruta, errores y ejemplos |
| [docs/contrato-front.md](docs/contrato-front.md) | Cómo usa el front el contrato |
| [docs/despliegue.md](docs/despliegue.md) | URLs, cómo desplegar, arranque en frío, servicios |
| [docs/ia-modelos-latencia-costos.md](docs/ia-modelos-latencia-costos.md) | Modelos, tiempos y costos medidos |
| [docs/apuntes-pruebas-13dic.md](docs/apuntes-pruebas-13dic.md) | Pruebas sobre la app desplegada y lo que se corrigió |
| [apps/web/README.md](apps/web/README.md) | La app web: cómo correrla, estructura y accesibilidad |
| [scripts/voz_pc/README.md](scripts/voz_pc/README.md) | Cómo se publica la voz desde el PC con GPU |
| [data/README.md](data/README.md) | Origen y verificación de los datos |
| [data/geo/README.md](data/geo/README.md) | Sedes georreferenciadas y cómo se obtuvieron |

## Reglas del proyecto

- **Nunca inventar contenido jurídico.** Normas, entidades, requisitos, direcciones y horarios salen de `data/`, de fuentes oficiales o de reglas con su fuente y la marca `TODO: validar con abogado`.
- **La IA no decide la puerta.** Extrae, explica y busca fuentes; la ruta la decide el motor de reglas.
- **Sin datos personales** (Ley 1581 de 2012). No se guardan el relato, el audio ni la foto. Las métricas solo registran categorías, tiempos y resultados.
- **Ningún secreto en el repo.** Variables en `.env` (ignorado por git); ejemplo en `.env.example`.
