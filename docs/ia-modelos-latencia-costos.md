# IA: modelos, voz, latencia y costos

Decisiones del backend sobre modelos y proveedores, con lo medido el 13 de diciembre de 2026 contra los servicios reales (API local, servidor caliente, Bogotá). Cada decisión dice cómo se midió para que se pueda repetir.

## Qué modelo hace qué

| Etapa | Quién la hace | Por qué |
|---|---|---|
| Escuchar (voz a texto) | El navegador (Web Speech API, `es-CO`) | Nuestra API nunca recibe audio (spec 07 R5.4), pero el navegador lo envía a su proveedor para transcribirlo (Google en Chrome y Edge; Apple en Safari). Sin costo. |
| Hablar (texto a voz) | El navegador (`speechSynthesis`), con la voz en español del dispositivo | Sin costo ni latencia de red. La calidad depende del equipo (ver "Voz natural" abajo). |
| Entender el relato (submateria, hechos, habla y trato) | Claude Haiku 5.5, salida estructurada | ~1,6 s. Es la etapa en el camino crítico; Haiku no piensa en este modo y su costo es despreciable. |
| Elegir la ruta | Código (reglas YAML y taxonomía) | Determinista: la ruta no la decide un modelo. |
| Contrastar el relato con la guía | Jev | Bandas 0,80 / 0,50 (spec 03). |
| Primera frase hablada | Código, con datos de la tarjeta | Sale apenas está la tarjeta, sin esperar al modelo. |
| Redactar la respuesta | Claude Sonnet 5.5, esfuerzo bajo | En voz: 2 a 4 frases, menos de 70 palabras. En texto: la explicación completa. |
| Armar casos nuevos con fuentes oficiales | Claude Sonnet 5.5, esfuerzo medio (`MODEL_CASE`) | En segundo plano: no suma tiempo a la respuesta. |

### Cómo se eligió

- **Armar casos (Haiku contra Sonnet)**, con la misma evidencia de Croma y la misma verificación por código. Sonnet tardó 4,5–5,8 s y Haiku 6,5–8,3 s. Sonnet además enlazó una norma de SIDN que pasó la verificación, y Haiku no; y Sonnet eligió mejor la rama. Con evidencia que no servía para el tema, los dos devolvieron cero autoridades y no se guardó nada.
- **Respuesta en voz (Haiku contra Sonnet)**, en tres casos. Haiku terminó ~0,2 s antes, pero se pasó del límite (67–85 palabras contra 54–67), repitió ideas y perdió el trato ("sumercé") en el cuerpo. Esos 0,2 s no se notan, porque la primera frase ya suena desde que llega la tarjeta. Se queda Sonnet.
- **Pensamiento de Sonnet.** Con el esfuerzo por defecto, el primer texto tardaba 4,7–5,8 s; con esfuerzo bajo tarda 0,5–0,6 s y la calidad se mantuvo (16 de 16 textos sin frases bloqueadas por el validador).

## Voz

1. La persona habla. El navegador la transcribe y, en modo conversación, envía solo tras una pausa (`via: "voz_tiempo_real"`).
2. Mientras llega la respuesta, la app cuenta qué es EntiApp en frases cortas, sin cortar ninguna. A los 30 s dice que está consultando las fuentes; a los 60 s, que no pudo procesar la solicitud.
3. Con la tarjeta llega la primera frase (código): "Su primera puerta es…" y la sede.
4. Sonnet sigue con 2 a 4 frases. Todo lo que se dice también queda escrito en pantalla.

**Habla regional.** Haiku detecta, en la misma extracción, el habla aproximada (rolo, cundiboyacense, paisa, costeño, santandereano, valluno, pastuso, llanero o neutro) y el trato (usted, tú, sumercé). La primera frase usa ese trato. Sonnet adapta el resto: mismo trato y, como mucho, una expresión regional, solo si la persona usó una parecida. Nunca caricatura ni cambio de datos. "Sumercé" solo si la persona lo dijo: en una prueba, Haiku se lo asignó a un costeño, y ahora el código lo impide. Este dato no se guarda ni se registra.

**Voz natural.** La voz del navegador cambia según el equipo; Edge en Windows trae voces neuronales de Colombia. Una voz igual en todos los equipos, con acento regional, necesita un servicio de voz en la nube. No está entre los proveedores actuales. No rompe la spec 07, porque al servicio solo iría el texto de la respuesta, no el audio de la persona. Agrega costo por carácter y algo de latencia; queda como siguiente paso, a decidir con precios.

## Latencia medida (servidor caliente)

| Etapa | Tiempo |
|---|---|
| Extracción (Haiku) | 1,6 s |
| Evidencia (Voyage + pgvector + Jev) | 1,0–1,3 s |
| Ruta, aclaración y sede | menos de 0,3 s |
| Redacción (Sonnet) | 1,1–1,4 s |
| **Primera frase hablada** | **~2,7 s** |
| **Turno completo** | **~3,8 s** |

El primer turno después de arrancar tarda más (~5,7 s) porque abre las conexiones.

Cómo medir: `orchestrator.run_safe` registra `latency_ms` por etapa en el evento del turno (`verify_log.log_event`).

## Costos por turno (medidos)

Tokens de un turno real ("Mi arrendador no me quiere devolver el depósito del apartamento"). Precios de lista de Anthropic por millón de tokens: Haiku 5.5 US$0,10 entrada / US$0,50 salida; Sonnet 5.5 US$2 entrada / US$10 salida / US$0,10 lectura de caché (escribir en caché cuesta 1,25 veces la entrada). Para Haiku se acota con el precio de entrada completo, porque su precio de lectura de caché no está confirmado.

| Turno | Haiku (extraer) | Sonnet (redactar) | Total aprox. |
|---|---|---|---|
| Texto | 40 entrada + 6.611 leídos de caché + 170 salida ≤ US$0,0008 | 1.707 entrada + 1.222 escritos en caché + 717 salida ≈ US$0,014 (≈ US$0,011 con la caché ya escrita) | **~US$0,011–0,015** |
| Voz | igual, ≤ US$0,0008 | 1.783 entrada + 1.019 leídos de caché + 124 salida ≈ US$0,005 | **~US$0,005–0,006** |
| Caso nuevo (segundo plano, una vez por tema) | — | una llamada de Sonnet con la evidencia | aparte |

Lectura:
- El 97 % del costo de modelo es Sonnet redactando. El prompt de extracción ya se cachea (6.611 tokens leídos de caché).
- 1.000 consultas en texto cuestan ~US$11–15 en modelos; en voz, ~US$5–6.

**Sin medir aquí** (ver la consola de cada proveedor; no se inventan cifras):
- Voyage (`voyage-4-lite`, una consulta por turno).
- Jev.
- Créditos de Croma (spec 05: hasta 60 por enriquecimiento; plan Hobby de 20.000).
- ClickHouse Cloud (pago por uso, se suspende sin tráfico).

**Límites de Croma:** 100 consultas al día por endpoint. Por eso hay caché de 24 h por búsqueda y un solo enriquecimiento por tema a la vez.

El siguiente paso de métricas registra tokens, costo estimado y créditos por turno en ClickHouse, para ver estas cifras en el tablero en vez de calcularlas a mano.

## ¿Sirve ClickHouse para IA o como base de acceso rápido?

Revisado el 13 de diciembre de 2026 contra la documentación de ClickHouse y nuestro servicio (versión 26.6).

- **Funciones de IA** (`aiGenerate`, `aiEmbed`, `aiClassify`, `aiExtract`…). No traen cómputo propio: reenvían el texto a OpenAI o Anthropic con nuestras llaves, guardadas en una "named collection" dentro de ClickHouse. Llevan las llaves a otro sistema y suman un salto de red, sin ahorro ni modelo propio. La documentación dice que aún no están disponibles en ClickHouse Cloud (en nuestro servicio aparecen en `system.functions`, pero no se probaron con llaves). **No se usan.**
- **Búsqueda vectorial** (índice HNSW con `cosineDistance`). Existe y es rápida en volúmenes grandes. Nuestros documentos y casos son pocos miles, y ya están en pgvector con búsqueda híbrida. **Sin ganancia por ahora.**
- **Como base del camino rápido.** El servicio estaba suspendido y la primera consulta tardó 18,5 s en despertarlo. Sirve para lo que ya hace (eventos y métricas, que se envían en segundo plano), no para algo que la persona espere.
- **Agentes / MCP de ClickHouse.** Sirven para que el equipo pregunte en lenguaje natural sobre las métricas (por ejemplo, "¿qué ramas crecieron esta semana?"). Encaja con el tablero, no con la respuesta a la persona.

**Conclusión:** el "modelo pequeño con base de acceso rápido" ya existe con los proveedores actuales:
- Haiku es el modelo pequeño (1,6 s).
- Redis y Postgres son la base rápida (casos verificados, matriz de entidades, caché de Croma).
- El código da la primera frase sin modelo.

Para bajar más el tiempo hasta la primera frase, la siguiente palanca es empezar la búsqueda (Voyage + pgvector) en paralelo con la extracción, en vez de después. Ahorraría ~0,5–1 s. No se cambia de proveedor.

## Datos que la API usa desde la base

| Tabla (Postgres) | Qué guarda | Carga |
|---|---|---|
| `documentos` | Guías, rutas y fichas con su vector (Voyage) y texto para búsqueda híbrida | `scripts/ingest_documentos.py` |
| `casos_verificados` | Trámites de SUIT (`suit:`) y casos enriquecidos (`caso:`, versionados) | Automática, en segundo plano |
| `enriquecimientos` | Bitácora de cada intento de enriquecer (sin texto de la persona) | Automática |
| `matriz_materias_entidades` | Qué atiende cada entidad en cada materia, con su norma (240 filas) | `scripts/cargar_entidades.py` (valida cada fila; `--verificar` compara con `data/`) |
| `centros_conciliacion` | 442 centros SICAAC (el archivo trae 1.035 filas, 571 repetidas), con código DANE cruzado con nuestro directorio (440 de 442; falta San Andrés isla) y si son gratuitos | el mismo script |
| `plataformas_radicacion` | 21 canales en línea por entidad; a la tarjeta solo llegan los de verificación oficial, riesgo no alto y enlace gov.co | el mismo script |

**Cómo se cruzan con la ruta.** Las reglas eligen las puertas y el valor `conciliacion_previa` de la submateria; los datos de entidades no deciden la ruta, solo la completan:
- Cada puerta trae `en_linea`: los canales oficiales de esa entidad (los locales, como la demanda en línea de Bogotá, solo en su municipio). El campo `usar_cuando` del directorio es borrador sin validación jurídica y no se usa.
- Si `conciliacion_previa` es requisito, opcional o depende, la tarjeta trae `conciliacion`: hasta 3 centros gratuitos del municipio (consultorios jurídicos y entidades públicas), cuántos hay en total y el enlace al directorio SICAAC. Si es requisito, añade que la constancia de no acuerdo permite demandar (Minjusticia).
- El municipio sale del código DANE que envía el front o, con GPS, del municipio de la sede más cercana.

Todas se consultan con sentencias fijas y parámetros (nunca texto pegado en el SQL). Las filas pasan por un esquema (códigos `^[A-Z]{2,5}$`, roles de una lista cerrada, largos máximos) antes de usarse. Si Postgres no responde, la API sigue con los archivos de `data/`.

## Métricas y tablero de prueba (`/monitor`)

Cada turno abre un medidor (`app/observability/meter.py`) y su evento anonimizado llega a ClickHouse (`ciudadania_events`) con:

| Campo | Qué guarda |
|---|---|
| `via` | texto, nota_voz o voz_tiempo_real |
| `tokens` | por modelo y clase: `claude-haiku-5-5\|in`, `…\|out`, `…\|cache_read`, `…\|cache_write`, y `voyage\|in` |
| `cost_usd` | costo estimado de Anthropic con los precios de `meter.py` (no es la factura; la de Haiku en lectura de caché se cobra como entrada normal, cota superior) |
| `calls` | llamadas de red reales (no las que salen de Redis): `croma:<endpoint>`, `jev`, `voyage`. Croma tiene cupo de 100 por endpoint y día |
| `latency_ms` | por etapa: extract, evidence, route, clarify, locate, compose, total |
| `tipo`, `certeza`, `conciliacion`, `canales` | qué tarjeta recibió la persona |

El enriquecimiento en segundo plano (spec 05) registra su propio evento con `mode = 'enriquecimiento'` y `resultado`.

Las preguntas y respuestas se guardan **redactadas** (sin correos, teléfonos, cédulas ni nombres presentados) en Postgres, tabla `turnos` (migración 006), y se borran a los 7 días: al arrancar y cada hora.

`GET /monitor` es un tablero sencillo de prueba (el definitivo es del front) y `GET /monitor/datos` da lo mismo en JSON. Pide usuario y contraseña (HTTP Basic, `MONITOR_USER` y `MONITOR_PASSWORD`); sin contraseña configurada responde 404. No está en el contrato público ni en `openapi.json`. Muestra: resumen (turnos, sesiones, p50 y p95, costo total y por turno, errores, conciliación y canales mostrados), latencia por etapa, uso por vía, tokens por modelo, llamadas de hoy frente al cupo de Croma, tipo y certeza, submaterias más consultadas, errores, turnos por hora, la base de casos que crece y las últimas 30 preguntas y respuestas redactadas.

Primera medición real (1 hora, 4 turnos con la versión nueva): texto ≈ US$0,014 por turno, nota de voz ≈ US$0,007, voz en tiempo real ≈ US$0,011.

## Curaduría automática (spec 06)

Después de responder, sin frenar a la persona (`app/pipeline/curate.py`):

1. **Revisión por código, siempre:** un dato personal que no viene de la tarjeta (los teléfonos y correos de sedes y centros de conciliación son públicos y se aceptan), o una frase con una norma o un teléfono sin respaldo. Si hay algo grave, no se llama al modelo.
2. **Revisión con Sonnet** (effort low, checklist en `app/llm/prompts/curaduria.md`): todas las respuestas `nueva_verificada` y `mas_cercano`, y el 30 % de las `coincidencia` (`CURADURIA_MUESTREO`). Recibe el relato redactado, la tarjeta, la respuesta (con los contactos oficiales intactos) y el tipo.
3. **Acciones con hallazgos graves:**
   - de fuente sobre una entrada automática de `casos_verificados`: se retira y, si era un caso enriquecido, se vuelve a buscar (spec 05);
   - de fuente sobre la taxonomía de Derecho: no se toca, queda `revisar_fuente`;
   - de redacción: el turno redactado va a `regresion_prompts`.
   Los medios y bajos solo se registran.

Tablas: `curaduria_hallazgos` y `regresion_prompts` (migración 007; el texto redactado se borra a los 7 días). En ClickHouse cada revisión es un evento `mode = 'curaduria'` con su costo. `/monitor` muestra hallazgos por tipo, los últimos y los casos retirados.

**Costo medido:** ≈ US$0,01 por revisión con Sonnet (la tarjeta completa es la mayor parte de la entrada); la revisión por código es gratis. Con el muestreo, ≈ US$0,004 por turno en promedio si la mayoría sale de la base.

**Primeros hallazgos reales (13-dic):** "registrar la marca de mi emprendimiento" sale por Negocio propio (COM06) con la SIC como puerta de reclamos de consumo, y lleva requisitos de cobros: hallazgo alto de fuente, queda para el equipo de Derecho. Varios hallazgos bajos de lenguaje: términos sin explicar (conciliación, querella, prescripción).
