# Panel de entidades de ENTIAPP · métricas parametrizadas (13-dic-2026)

Una sola definición de métricas sirve para cualquier entidad del Estado. Lo que cambia es el filtro: **entidad** (los 67 códigos de `data/entiapp/entidades.json`), **ámbito** (nacional, un departamento o un municipio por código DANE), **periodo**, **comparación** y **canal**. El catálogo completo, con fórmula, campos, dimensiones y umbrales, está en `data/metricas/metricas.json`; `data/metricas/calcular_metricas.py` lo calcula y es la implementación de referencia.

## Principios

- **Sin datos personales:** solo se usan los campos anónimos que la API ya registra (`ALLOWED_FIELDS` en `apps/api/app/observability/anonymize.py`) y la matriz de sedes. Nunca relatos, audios ni coordenadas de la persona.
- **Celdas pequeñas ocultas:** con menos de 10 orientaciones se muestra "menos de 10" (`k_minimo`), para no reidentificar a nadie en municipios pequeños.
- **Sin calificar:** las métricas cuentan orientaciones y rutas; ninguna califica hechos ni dice si algo es legal o ilegal.

## Quién ve qué (roles)

| Rol | Fijo | Puede cambiar |
|---|---|---|
| Ministerio | nada | entidad, ámbito, periodo |
| Entidad nacional (Fiscalía, Policía, ICBF...) | su código | ámbito, periodo |
| Gobierno local (alcaldía, gobernación) | su territorio | entidad, periodo |
| Sede (una comisaría, inspección...) | su código y su municipio | periodo |

## Las 8 familias (29 métricas)

| Familia | Responde | Métricas |
|---|---|---|
| DEM · Demanda | ¿Cuánta gente orientamos hacia la entidad, por qué temas y desde dónde? | DEM01–DEM07 |
| ORI · Calidad de la orientación | Certeza, remisiones a persona, preguntas, fallas, frases bloqueadas, tiempo, utilidad | ORI01–ORI07 |
| URG · Urgencias | Activaciones de la ruta de emergencia y su motivo | URG01 |
| CON · Conciliación | Rutas que indican conciliar antes | CON01 |
| ACC · Acceso | ¿Encontró sede? ¿Dónde hay demanda sin sede? ¿Cobertura de puertas obligatorias? | ACC01–ACC04 |
| DIR · Directorio | Sedes, punto exacto, teléfono, horario, dirección, alertas, origen oficial | DIR01–DIR07 |
| ENF · Enfoques | Orientaciones con enfoque diferencial | ENF01 |
| REF · Referencia | Cifras oficiales de atención y conciliación para comparar | REF01 |

**Disponibles hoy:** 23. **Requieren un campo nuevo en el evento** (ninguno personal): `other_doors` (DEM07), `util` (ORI07), `conciliacion_indicada` (CON01), `dist_km_sede` en km redondeados (ACC03) y `enfoques` (ENF01).

## Diseño del apartado (pantallas)

1. **Encabezado de filtros:** entidad, territorio, periodo, comparación. El rol bloquea lo que no puede cambiar.
2. **Tarjetas clave con semáforo:** DEM01, DEM05, ORI01, ORI02, ACC01, DIR02.
3. **Demanda:** mapa por municipio (DEM04), temas principales (DEM03), canal (DEM06).
4. **Calidad de la orientación:** ORI01–ORI07 con su tendencia.
5. **Acceso y directorio:** municipios con demanda sin sede (ACC02), cobertura (ACC04) y la lista de sedes con alerta para que la entidad las corrija (DIR06).

## Tareas para el equipo

| # | Tarea | Dónde | Hecho cuando |
|---|---|---|---|
| 1 | Agregar al evento los 5 campos nuevos (`other_doors`, `conciliacion_indicada`, `dist_km_sede`, `util`, `enfoques`) | `ALLOWED_FIELDS` en `apps/api/app/observability/anonymize.py` y el `event.update` del orquestador | Los eventos los traen y siguen sin datos personales |
| 2 | Botón "¿Le sirvió?" (sí / no) al final de la tarjeta | `apps/web/src/screens/ResultScreen.tsx` | El evento registra `util` |
| 3 | Endpoint del panel que reciba los parámetros de `metricas.json` y devuelva las métricas, con `k_minimo` aplicado | `apps/api`, por ejemplo `GET /v1/metricas` | Devuelve lo mismo que `calcular_metricas.py` con los mismos filtros |
| 4 | Pantalla del panel con filtros, tarjetas con semáforo, mapa por municipio y lista de sedes con alerta | `apps/web` | Se ve con datos del directorio aunque aún no haya eventos |
| 5 | Roles: fijar entidad o territorio según quién entra | API y web | Una sede no puede ver otra entidad ni otro municipio |

Los umbrales del semáforo son una propuesta inicial; cada entidad puede ajustarlos en `metricas.json`.

## Uso del script

Desde la raíz del repo:

```bash
python3 -I data/metricas/calcular_metricas.py --entidad COM --dane 11001 --eventos eventos.jsonl --desde 2026-12-01 --hasta 2026-12-31
python3 -I data/metricas/calcular_metricas.py --resumen
```

Sin `--eventos` salen solo las métricas del directorio, que ya tienen valores reales. Por ejemplo, las comisarías de familia: 1.329 sedes, 95 % con punto exacto, 83 % con teléfono y 81 % con horario.
