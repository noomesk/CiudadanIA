# Versión 1.12.0 (13-dic-2026) · rama `release/v1.12.0`

Reúne en una sola versión el trabajo del 13 de diciembre. **No está en `main` ni desplegada**: primero pruebas e integridad.

| Origen | Qué trae |
|---|---|
| `origin/main` (hasta f122926) | Cambios de Edwin (1.9.0), ronda 2 de kevrojas1 (1.9.1), Derecho (laboral, conciliación agotada), responsive y el arreglo de fuentes internas del front |
| `feat/primer-nivel` (1.10.0 y 1.11.0) | Correcciones a la ronda 2, capa de primer nivel, reglas R1–R5 de Derecho, mensajes de espera con audio, acciones de pantalla, micrófono que no se enciende solo |
| `feat/metricas-ciudadanas` (1.12.0) | API pública de métricas ciudadanas, eventos del front y tablero interno en `/monitor` |

Puntos para volver atrás: ramas `checkpoint/2026-12-13-*` (ver más abajo).

## Qué cambia para la persona

- **Sin un problema claro no se hace nada.** Saludos ("hol1", "Hola!"), mensajes vagos, temas ajenos o texto sin sentido no dan ruta: el asistente saluda ("Hola, ¿en qué te puedo ayudar?"; si ya saludó, "Hola, sigo aquí para ayudarte.") o pide que cuente qué pasó.
- **Violencia contra la persona: siempre.** Amenazas, abuso o violencia intrafamiliar dan orientación de protección sin pedir más datos. Una amenaza sin contexto pregunta quién y por qué (la causa puede ser lo que se resuelve). Los grupos armados se atienden con la ruta del caso y las líneas 123 y 165, sin cortar.
- **Rol de la contraparte** (madre, empleador, expareja…): se identifica y, si falta, se pregunta "¿Qué relación tiene esa persona contigo?". Los nombres propios se cambian por el rol antes de guardar o enviar nada.
- **Información antes de la ruta:** tutela, derecho de petición, habeas data, etc. se explican con fuentes; "necesito un abogado gratis" lleva a consultorios jurídicos, Defensoría, Personería y casas de justicia.
- **Aviso** "Te oriento sobre a dónde ir; no soy un abogado ni doy asesoría jurídica", una vez por sesión.
- **Acuerdos:** se pregunta si fue de palabra, por escrito, en un acta de conciliación o ante un juzgado, y según eso se elige la ruta.
- **Reglas de Derecho:** R1 laboral conciliable o no (art. 53 CP, art. 14 CST); R2 cada puerta paralela con qué resuelve, qué no, requisitos y cómo se activa; R3 conciliación agotada; R4 acción en nombre propio primero (impugnar una tutela: 3 días, Decreto 2591 art. 31) con el enlace de radicación; R5 redacción en afirmativo.
- **Croma** arma una respuesta nueva cuando la base no cubre el caso; mientras tanto el asistente explica qué es la app con frases de espera cuyo audio ya está generado (≈2 ms desde caché frente a 2,5–2,9 s generándolo).
- **Micrófono:** al entrar dice "Escribe o da clic en el micrófono para empezar" y no se enciende solo.

## Métricas ciudadanas (pública) y tablero interno

- `GET /v1/publico/metricas/{resumen,series,entidades,materias,municipios,mapa}`: sin clave, solo agregados, conteos menores que 5 suprimidos (10 para protección), ubicación hasta municipio. Ver `docs/metricas-ciudadanas.md`.
- `POST /v1/metricas/eventos`: clics del front en el mapa, sedes y líneas. Ver `docs/guia-front-metricas.md`.
- `/monitor` (con clave): tablero de uso y proceso (casos, turnos, reglas de primer nivel, Croma, Claude y tokens, voz, latencias).

## Contrato

1.12.0, retrocompatible: todo lo nuevo es opcional. `contracts/openapi.json` regenerado con `scripts/exportar_contrato.py`; detalle en `docs/contrato-api.md` (tabla de cambios). Guías para el front: `docs/guia-front-primer-nivel.md` y `docs/guia-front-metricas.md`.

## Verificación (13-dic-2026)

- `uv run pytest` desde `apps/api`: **587 passed, 0 failed** (main tenía 404).
- Front: `tsc -b` y `npm run build` sin errores.
- API y front locales (8040 y 5195) con turnos reales: saludo, saludo repetido, tema ajeno, tutela, abogado gratis, amenaza sin contexto y grupo armado responden como se espera; métricas públicas con supresión, `POST` de eventos (202) y `/monitor` (401 sin clave, 200 con clave y tablero).
- Navegador (Chromium headless): mensaje inicial correcto, micrófono apagado, saludo y tutela visibles, 0 errores de consola.
- **No verificado:** los turnos que pasan por Claude (extracción, redacción, Croma y la latencia nueva). La llave de Anthropic de pruebas no tiene crédito (`credit balance is too low`) y en producción el chat responde `llm_unavailable`. Al recargar, repetir esos turnos antes de llevar esta versión a `main`.

## Pendientes antes de `main`

1. Recargar crédito de Anthropic y repetir los turnos con IA (cuota, laboral, incapacidades, tutela, grupo armado con ruta, Croma).
2. Derecho: validar `conocimiento/mecanismos.yaml`, `acciones_propias.yaml`, las frases de `laboral.py`, las listas `proteccion` y `grupos_armados` de `triage.yaml`; resolver la contradicción de incapacidades (la taxonomía dice que la Supersalud no decide como juez el pago, el ejemplo de R2 dice que sí); confirmar la ventanilla de la Rama Judicial como canal para impugnar.
3. Front (equipo noomesk): implementar las guías (`motivo`, `info`, `fuentes`, `acciones`, audios de espera, eventos de métricas, `Sede.id`).
4. Retención (TTL) de la tabla de interacciones de métricas en ClickHouse.

## Correr en local

Scripts fuera del repo, en `%LOCALAPPDATA%\CiudadanIA\version\` (`api.sh` y `web.sh`; leen las llaves de `CiudadanIA-pruebas\.env` sin copiarlas): API en http://127.0.0.1:8040 y app en http://127.0.0.1:5195/chat.

## Puntos de restauración

| Rama | Commit | Estado |
|---|---|---|
| `checkpoint/2026-12-13-0540-api-1.8.0` | 7dd62cc | Antes de los despliegues de 1.9.0 |
| `checkpoint/2026-12-13-0708-api-1.9.0` | 75383fd | Último front y back de Edwin en 1.9.0 |
| `checkpoint/2026-12-13-0725-api-1.9.0-docs-desplegado` | 15a3a1a | Lo desplegado hoy en la API |
| `checkpoint/2026-12-13-0917-main-kevin-1.9.1` | 92e7e36 | Main con la ronda 2 de kevrojas1 |
