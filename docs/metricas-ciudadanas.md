# Métricas ciudadanas · datos abiertos de EntiApp / CiudadanIA

Para entidades del Estado y el Ministerio de Justicia y del Derecho. Muestran **qué problemas llegan, a qué entidades se orienta a la gente y desde dónde**, para atender mejor y para validar que las rutas sean las correctas.

Son datos **agregados y anónimos**: conteos, nunca personas. No hace falta clave. Contrato técnico: `contracts/openapi.json` (sección "métricas públicas") y `docs/contrato-api.md` §4.10.

## 1. Qué se cuenta

Una **consulta** es un turno de conversación de una persona con el asistente (texto o voz). Una persona puede hacer varias consultas sobre el mismo caso (por ejemplo, responde una pregunta de aclaración y luego recibe la ruta). No se cuentan las tareas internas (curaduría, base de casos) ni las lecturas en voz alta.

Por cada consulta se guarda solo esto:

| Dato | Qué es |
|---|---|
| Día | En hora de Colombia |
| Materia | Rama del derecho de la taxonomía: `FAM` familia, `LAB` laboral, `PEN` penal, `CIV` civil, `SSO` salud y seguridad social… |
| Submateria | Código de la taxonomía (`FAM01` cuota de alimentos, `CIV01` arriendo…). Especiales: `EMERGENCIA` (protección, sin detalle), `FUERA_DE_ALCANCE` (trámite sin conflicto), `ASESORIA`, y vacío (sin ruta: saludo o mensaje vago) |
| Primera entidad | Las entidades de la primera puerta de la ruta (`CC` centro de conciliación, `COM` comisaría de familia, `FIS` Fiscalía…) |
| Entidades siguientes | Las otras puertas de la ruta |
| Municipio y departamento | Código DANE. Si la persona compartió su ubicación, solo el municipio más cercano; las coordenadas se descartan |
| Canal | `texto` o `voz` |
| Regla de primer nivel | Cómo se atendió el mensaje: `relato` (contó un problema), `saludo`, `vago`, `vago_llm`, `sin_sentido`, `proteccion`, `proteccion_urgente` |
| Protección | Sí o no: emergencia o violencia. **Sin el motivo** |
| Croma | Si se consultaron fuentes oficiales con Croma |
| Etapa | `ninguna`, `acuerdo_incumplido` o `sin_acuerdo` (la persona ya pasó por la primera puerta) |

Y por cada **interacción** en la app (la reporta el front): el tipo (`clic_mapa`, `clic_sede`, `como_llegar`, `abrir_puertas`, `llamar_linea`, `llamar_sede`), la entidad, la sede (de la matriz pública de sedes), el municipio y la línea marcada (`155`, `123`, `141`).

## 2. Cómo consultarlas

Base: la URL de la API (en producción, la de Vercel; en local, `http://127.0.0.1:8000`). Todas son `GET`, responden JSON y aceptan estos filtros:

| Filtro | Ejemplo | Nota |
|---|---|---|
| `desde`, `hasta` | `2026-12-01` | Fechas incluidas, hora de Colombia. Por defecto, los últimos 30 días. Máximo 366 días |
| `municipio` | `11001` | Código DANE de 5 dígitos |
| `departamento` | `05` | 2 dígitos |
| `materia` | `FAM` | |
| `submateria` | `FAM01` | |
| `entidad` | `COM` | En la primera puerta o en las siguientes |
| `canal` | `voz` | `texto` o `voz` |
| `regla` | `saludo` | Regla de primer nivel |
| `proteccion` | `true` | Solo protección o emergencia (k = 10, nunca por día) |
| `croma` | `true` | |
| `etapa` | `acuerdo_incumplido` | `ninguna`, `acuerdo_incumplido`, `sin_acuerdo` |

Cada respuesta tiene `meta` (periodo, filtros aplicados, `k_minimo`, cuándo se generó y de dónde salen los datos) y `datos`. Las respuestas se guardan 60 segundos; hay un límite de 60 consultas por minuto por IP (429 si se pasa). Si el almacén de eventos no responde, 503.

Los ejemplos de abajo son **respuestas reales** de una API local de prueba (13-dic-2026) con 29 consultas y 24 interacciones generadas para la prueba (no son datos de personas). Se recortó `meta` salvo en el primero.

### Resumen

```bash
curl "$API/v1/publico/metricas/resumen"
```

```json
{"meta": {"desde": "2026-11-14", "hasta": "2026-12-13", "filtros": {"desde": "2026-11-14", "hasta": "2026-12-13"},
          "k_minimo": 5, "generado": "2026-12-13T15:42:51Z", "fuente": "local", "nota": "Datos agregados y anónimos…"},
 "datos": {"consultas": 29, "con_ruta": 24, "con_pregunta_de_aclaracion": 5, "proteccion_o_emergencia": "<10",
           "con_croma": 0, "con_municipio": 24,
           "por_canal": [{"canal": "texto", "consultas": 24}, {"canal": "voz", "consultas": 5}],
           "por_regla_primer_nivel": [{"regla": "otros", "otros": true, "consultas": 29}],
           "por_etapa": [{"etapa": "ninguna", "consultas": 24}, {"etapa": "acuerdo_incumplido", "consultas": 5}]}}
```

`por_regla_primer_nivel` salió todo en "otros": había 21 `relato`, 5 `saludo` y 3 `proteccion_urgente`. Las 3 de protección no llegan a 10; juntas con `saludo` suman 8, que tampoco llega, así que se juntó también la más pequeña publicada. Así nadie despeja las 3 restando. Con más datos las filas aparecen solas.

### Serie por día, semana o mes

```bash
curl "$API/v1/publico/metricas/series?periodo=semana&desde=2026-11-30"
```

```json
{"datos": {"periodo": "semana", "puntos": [{"inicio": "2026-11-30", "consultas": 0}, {"inicio": "2026-12-07", "consultas": 29}]}}
```

### Entidades: a dónde se remite

```bash
curl "$API/v1/publico/metricas/entidades?municipio=11001"
```

```json
{"datos": {
  "primera": [{"entidad": "CC", "nombre": "Centro de conciliación", "consultas": 11},
              {"entidad": "ICBF", "nombre": "Defensoría de familia (ICBF)", "consultas": 6},
              {"entidad": "CEQ", "nombre": "Conciliador en equidad", "consultas": 5},
              {"entidad": "JFA", "nombre": "Juzgado de familia (o municipal donde no hay)", "consultas": 5},
              {"entidad": "otros", "otros": true, "consultas": 8}],
  "siguientes": [{"entidad": "CJ", "nombre": "Casa de justicia o centro de convivencia", "consultas": 16}, "…"],
  "pasos": [{"de": "ICBF", "de_nombre": "Defensoría de familia (ICBF)", "a": "CEQ", "a_nombre": "Conciliador en equidad", "consultas": 6}, "…"]}}
```

Una consulta puede tener varias entidades en la primera puerta (son alternativas), así que la suma de `primera` puede pasar del total. `pasos` cuenta primera puerta → puerta siguiente.

### Materias y submaterias

```bash
curl "$API/v1/publico/metricas/materias"
```

```json
{"datos": {
  "materias": [{"materia": "FAM", "nombre": "Familia", "consultas": 11},
               {"materia": "", "nombre": "Sin ruta (saludo, mensaje vago o sin problema claro)", "consultas": 5},
               {"materia": "otros", "otros": true, "consultas": 13}],
  "submaterias": [{"submateria": "FAM01", "nombre": "Cuota de alimentos", "materia": "FAM", "consultas": 11},
                  {"submateria": "", "nombre": "Sin ruta (saludo, mensaje vago o sin problema claro)", "materia": "", "consultas": 5},
                  {"submateria": "otros", "otros": true, "consultas": 13}]}}
```

### Municipios o departamentos

```bash
curl "$API/v1/publico/metricas/municipios"
curl "$API/v1/publico/metricas/municipios?nivel=departamento"
```

```json
{"datos": {"nivel": "municipio",
           "lugares": [{"codigo_dane": "11001", "municipio": "BOGOTÁ, D.C.", "departamento": "BOGOTÁ, D.C.", "consultas": 19},
                       {"codigo_dane": "05001", "municipio": "MEDELLÍN", "departamento": "ANTIOQUIA", "consultas": 5}],
           "sin_ubicacion": 5}}
{"datos": {"nivel": "departamento",
           "lugares": [{"departamento_codigo": "11", "departamento": "BOGOTÁ, D.C.", "consultas": 19},
                       {"departamento_codigo": "05", "departamento": "ANTIOQUIA", "consultas": 5}],
           "sin_ubicacion": 5}}
```

### Mapa: a qué sede se dirige la gente

```bash
curl "$API/v1/publico/metricas/mapa?desde=2026-12-13"
```

```json
{"datos": {"interacciones": 24,
  "por_tipo": [{"tipo": "clic_sede", "interacciones": 7}, {"tipo": "abrir_puertas", "interacciones": 6},
               {"tipo": "llamar_linea", "interacciones": 5}, {"tipo": "otros", "otros": true, "interacciones": 6}],
  "por_entidad": [{"entidad": "COM", "nombre": "Comisaría de familia", "interacciones": 7}, {"entidad": "otros", "otros": true, "interacciones": 6}],
  "por_sede": [{"sede_id": "LA788", "nombre": "COMISARÍA DE FAMILIA DE MÁRTIRES", "entidad": "COM", "entidad_nombre": "Comisaría de familia",
                "codigo_dane": "11001", "municipio": "BOGOTÁ, D.C.", "departamento": "BOGOTÁ, D.C.", "lat": 4.610444, "lon": -74.085194, "interacciones": 7}, "…"],
  "por_municipio": [{"codigo_dane": "11001", "municipio": "BOGOTÁ, D.C.", "departamento": "BOGOTÁ, D.C.", "interacciones": 13},
                    {"codigo_dane": "otros", "otros": true, "interacciones": 6}],
  "lineas": [{"linea": "155", "llamadas": 5}],
  "por_periodo": [{"inicio": "2026-12-13", "interacciones": 24}]}}
```

Las coordenadas son **de la sede** (un lugar público de la matriz de sedes), nunca de la persona. `/mapa` acepta `desde`, `hasta`, `municipio`, `departamento`, `entidad` y `tipo`.

### En una hoja de cálculo o un script

```python
import httpx
r = httpx.get(f"{API}/v1/publico/metricas/materias", params={"departamento": "05", "desde": "2026-12-01"})
for fila in r.json()["datos"]["submaterias"]:
    print(fila["submateria"], fila.get("nombre"), fila["consultas"])   # consultas puede ser "<5"
```

## 3. Privacidad y sus límites

Lo que se hace:

- **Solo agregados.** Nunca relatos, preguntas, respuestas, nombres, teléfonos, IPs ni ids de sesión. El relato no se guarda en el registro de métricas: lo que se guarda son los códigos de la tabla de arriba (lista blanca en `app/observability/anonymize.py`).
- **k-anonimato.** Ningún conteo entre 1 y 4 se publica: sale como `"<5"`. En las listas, las celdas pequeñas se juntan en `otros`; si `otros` no llega a 5, se le suman las celdas publicadas más pequeñas (supresión secundaria), para que una celda no se despeje restando del total. En las series, los periodos pequeños salen como `"<5"` con la misma regla. El 0 sí se publica.
- **Protección y violencia: k = 10.** Vale para el total de protección, para las celdas `EMERGENCIA`, `proteccion` y `proteccion_urgente` dentro de cualquier lista, y para toda la respuesta cuando se filtra por protección (`proteccion=true`, `regla=proteccion…`, `EMERGENCIA`). Con esos filtros la serie nunca sale por día (mínimo por semana). El motivo (qué tipo de violencia) no se guarda en lo público ni se publica.
- **Ubicación como máximo de municipio.** Código DANE del municipio. Si la persona compartió su ubicación, se guarda el municipio más cercano y se descartan las coordenadas en el momento.
- **Eventos del front.** Solo tipo, entidad, sede, municipio y línea corta (3 dígitos). El id de la visita se guarda con hash y nunca se publica. Campos de más se rechazan.

Límites que hay que conocer:

- **Restas entre consultas con filtros distintos.** Comparar dos respuestas (por ejemplo, un municipio con y sin `materia`) puede acotar un conteo pequeño. La supresión con k = 5 y k = 10 reduce ese riesgo, pero no lo elimina del todo. Si las cifras se van a cruzar con otras fuentes que identifiquen personas, hay que pedir antes una revisión de privacidad.
- **Consultas, no personas.** Una persona puede hacer varias consultas. No se publican personas únicas.
- **Municipio aproximado.** El que sale de las coordenadas es el municipio cuyo centro queda más cerca; en zonas de frontera puede ser el vecino.
- **Clasificación automática.** La materia y la ruta salen del asistente (reglas más IA). Sirven para ver tendencias, no como estadística oficial de casos.
- **Datos anteriores al 13-dic-2026.** No traen las entidades siguientes, la etapa ni el canal guardado; la materia, el canal, la regla y la protección se calculan de lo que ya había.

## 4. De dónde salen

- Producción: ClickHouse, tablas `ciudadania_events` (una fila por consulta) y `ciudadania_interacciones` (eventos del front). En local: `var/events.jsonl` y `var/interacciones.jsonl`.
- Código: `app/api/publico.py` (endpoints), `app/observability/agregados.py` (agregación y supresión), `app/observability/almacen.py` (lectura), `app/observability/campos.py` (qué se guarda por consulta).
- Variables: `METRICAS_PUBLICAS` (apaga todo, 404), `METRICAS_K_MIN` (5, no baja de 5), `METRICAS_K_PROTECCION` (10), `METRICAS_CACHE_S` (60), `METRICAS_POR_MINUTO` (60), `METRICAS_EVENTOS_POR_MINUTO` (60).
