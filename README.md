# CiudadanIA · ¿A qué puerta toco?

Equipo CiudadanIA · GovTech Hackathon 2026 (12 y 13 de diciembre, Universidad del Rosario) · Track Justicia · Reto del Ministerio de Justicia y del Derecho: [¿A qué puerta toco?](https://hack.usecroma.com/retos/a-que-puerta-toco)

La persona cuenta su problema con sus palabras, por texto o por voz, y la app le dice:
- a qué autoridad acudir;
- si debe conciliar antes;
- qué llevar;
- dónde queda la sede más cercana;
- en qué norma se basa la orientación.

Cuando no hay certeza, la remite a una persona.

> Esta herramienta orienta: no es asesoría legal ni reemplaza a un abogado.

Es una app pensada primero para el celular: una PWA que funciona como página web y también se instala en Android, para llegar a personas que no tienen computador.

---

## Estado actual (12-dic-2026)

Rama de trabajo: `feat/base-architecture`. Tiene commits locales y **todavía no se ha subido a GitHub**.

| Parte | Estado |
|---|---|
| `data/` | Datos del equipo de Derecho, verificados: taxonomía de 71 submaterias, 781 rutas de LegalApp, 30.524 sedes, directorio de 1.102 municipios y 160 casos de prueba. **No se modifica desde el código.** |
| `apps/api` | Backend FastAPI funcionando. **75 tests pasan** sin claves (LLM y STT en modo mock). |
| `apps/web` | Scaffold mínimo con React, Vite, Tailwind y PWA. `npm run build` pasa. **Sin commit todavía.** |
| `eval/` | `casos_equipo.jsonl` (90 casos del equipo, sin validar por Derecho) y `run_eval.py`, que también corre los 120 casos de Derecho. |
| `scripts/` | `ingest_documentos.py` carga LegalApp y la taxonomía en Postgres. |
| `docs/` | Carpeta vacía. Faltan la arquitectura y el protocolo WebSocket. |
| Pendiente | `CLAUDE.md`, `Makefile` y `docs/` |

### Lo que ya hace la API

Sigue un flujo de 8 pasos (`apps/api/app/pipeline/`):

1. **Triage** (sin IA): detecta violencia, menores en riesgo o emergencias y muestra primero las líneas 155, 123, 141, 165 o 106, según `data/guia_respuesta.md`.
2. **Extracción** (Claude, modelo rápido): convierte el relato en datos estructurados, entre ellos la submateria de la taxonomía. No guarda nombres ni cédulas.
3. **Aclaración:** si la confianza es baja, hace máximo 3 preguntas cortas, tomadas de las reglas de desempate de la taxonomía.
4. **Recuperación de fuentes:** busca las rutas de LegalApp relacionadas (búsqueda léxica local) y de ahí saca "qué llevar".
5. **Ruta:** un **motor de reglas determinista** decide la puerta. La IA no decide. La base es `data/json/taxonomia.json`, ajustada con reglas YAML que citan su fuente.
6. **Sede:** con coordenadas busca la sede más cercana; si no hay coordenadas, usa el municipio (`codigo_dane`).
7. **Redacción** (Claude, modelo capaz): explica la ruta en lenguaje sencillo. Si falla, usa una plantilla.
8. **Verificación y registro:** descarta frases que citen normas o teléfonos que no están en la tarjeta, y registra métricas sin datos personales.

### Endpoints

| Método | Ruta | Para qué |
|---|---|---|
| GET | `/health` | Estado de la API y de los datos cargados |
| GET | `/health/deep` | Llama de verdad a cada servicio externo (guardado 60 s); 503 si alguno falla |
| GET | `/v1/servicios` | Estado de cada servicio: `fuente` (nube, local o apagado), si responde, latencia y cuántas veces se usó el servicio o su respaldo local. 503 si alguno no está en la nube, no responde o usó el respaldo en los últimos 5 minutos. Sin URLs, llaves ni textos de error |
| GET | `/docs` | Documentación OpenAPI |
| POST | `/v1/chat/stream` | Respuesta en streaming (Server-Sent Events) |
| WS | `/v1/ws` | Texto y voz en tiempo real |
| GET | `/v1/offices` | Sedes cercanas por coordenadas o por municipio |

Orden de los eventos que recibe el cliente: `session` → `status`… → `route_card` → `token`… → `done`. Si falta un dato, el turno es `session` → `clarifying_question` → `done`, y la respuesta llega en otro turno con `answers`. Si la IA falla, llega `error` con `fallback: "guided_mode"`.

### Hallazgo en los datos (para revisar con Derecho)

En arriendo (submateria CIV01), `taxonomia.json` dice que la conciliación es "requisito". Pero `data/docs/ESTADO-VERIFICACION-12dic.md` (R04) corrigió que **en la restitución del inmueble no es obligatoria** (Ley 2220 de 2022 art. 68 inc. 2). Por ahora lo resuelve la regla `arriendo_restitucion` en `apps/api/app/rules/arriendo.yaml`. Conviene corregirlo también en la taxonomía.

Todas las reglas YAML llevan la marca `# TODO: validar con abogado`.

---

## Estructura

```
/
├─ apps/
│  ├─ web/                 # React + TS + Vite + Tailwind, PWA
│  └─ api/                 # FastAPI (Python 3.12, uv)
│     ├─ app/
│     │  ├─ main.py  config.py
│     │  ├─ api/           # health, chat SSE, websocket, sedes, seguridad
│     │  ├─ pipeline/      # los 8 pasos + orchestrator.py
│     │  ├─ rules/         # engine.py + reglas *.yaml + triage.yaml + tests/
│     │  ├─ llm/           # cliente Claude (y mock), prompts, esquemas
│     │  ├─ rag/           # embeddings (Voyage opcional) y retriever
│     │  ├─ voice/         # interfaz SttProvider + proveedores (mock, esqueleto real)
│     │  ├─ db/            # carga local de data/, Postgres y migración SQL
│     │  ├─ observability/ # eventos anonimizados (JSONL o ClickHouse)
│     │  └─ schemas/       # modelos Pydantic (RouteCard, mensajes WS)
│     └─ tests/
├─ data/                   # datos del equipo de Derecho (no se modifica)
├─ eval/                   # casos de prueba y ejecutor
├─ scripts/                # carga de datos a Postgres
├─ docs/
└─ README.md
```

Por defecto todo corre **local y sin servicios pagos**:
- Los datos se leen desde `data/`.
- La búsqueda de fuentes es léxica.
- Las sedes se calculan en memoria.
- Los eventos se guardan en `var/events.jsonl`.

Redis, Postgres (pgvector), Voyage, Jev, Croma y ClickHouse se activan con variables de entorno (`.env.example`). Cada uno tiene respaldo: si falla, la API sigue con los datos de `data/`.

---

## Desplegado

API en producción: **https://ciudadania-api.vercel.app** (WebSocket `wss://ciudadania-api.vercel.app/v1/ws`, documentación en `/docs`). Acepta cualquier origen. Contrato 1.3.0. Cómo se despliega, cómo se conecta el front y cómo calentarla: [docs/despliegue.md](docs/despliegue.md).

## Cómo correrlo

Requisitos: Python 3.12, [uv](https://docs.astral.sh/uv/) y Node 20 o superior.

### API

```bash
cd apps/api
uv sync
cp ../../.env.example .env        # en PowerShell: Copy-Item ..\..\.env.example .env
uv run uvicorn app.main:app --reload --port 8000
```

Abre http://localhost:8000/docs.

Tests (no llaman a ningún servicio externo):

```bash
cd apps/api
uv run pytest
```

> **Ojo con los créditos.** Con `LLM_PROVIDER=auto`, si tu sistema tiene definida `ANTHROPIC_API_KEY`, la API llama a Claude de verdad y gasta créditos. Para probar gratis, pon `LLM_PROVIDER=mock` en `apps/api/.env`.

Modelos configurables en `.env`: `MODEL_FAST=claude-haiku-5-5` (extracción) y `MODEL_SMART=claude-sonnet-5-5` (redacción, con `COMPOSE_EFFORT=low`).

### Web

```bash
cd apps/web
npm install
cp .env.example .env              # VITE_API_URL=http://localhost:8000
npm run dev                       # http://localhost:5173
npm run gen:api                   # con la API corriendo: genera los tipos desde el OpenAPI
```

**Windows:** si `uv` no se reconoce después de instalarlo con `winget install astral-sh.uv`, cierra y vuelve a abrir la terminal.

---

## Reglas del proyecto

- **Nunca inventar contenido jurídico.** Normas, entidades, requisitos, direcciones y horarios salen de `data/` o de reglas con `source` y la marca `# TODO: validar con abogado`.
- **El LLM solo extrae y redacta.** La puerta y el paso previo los decide el motor de reglas.
- **Sin datos personales** (Ley 1581 de 2012). No se guardan el audio ni el relato. La observabilidad solo registra categorías, la ruta, métricas y latencias.
- **Ningún secreto en el repo.** Se usa `.env.example`, y `.env*` está en `.gitignore`.
- **Idioma:** código en inglés; textos para el usuario y documentación en español.

## Próximos pasos

1. `eval/run_eval.py`: medir el acierto de entidad y de conciliación sobre `eval/cases.jsonl` y sobre los 120 casos de `data/csv/casos_taxonomia.csv` (meta del reto: 85 % o más).
2. Commit de `apps/web` y `eval/`.
3. `scripts/ingest_legalapp.py` con `--dry-run`.
4. `docs/architecture.md`, `docs/ws-protocol.md`, `CLAUDE.md` y `Makefile`.
5. Front: tarjeta de ruta, modo accesible, voz y modo sin conexión.
