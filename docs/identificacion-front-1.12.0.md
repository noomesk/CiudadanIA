# Identificación para el front · versión 1.12.0

Para el equipo de front (noomesk). Revisión del 13-dic-2026 sobre la rama `release/v1.12.0`: el front de esa rama contra el backend 1.12.0, con la app corriendo en local. Este documento no cambia código del front: dice qué falta conectar y qué ajustar.

## 1. Estado: el front actual no se rompe

- **Ramas de front:** `frontend`, `frontend-styles`, `fix-chat`, `mobile-responsive`, `chat` y `main` hasta f122926 (fuentes internas) ya están dentro de `release/v1.12.0`. Ninguna rama tiene trabajo de front fuera de la versión.
- **Compatibilidad:** `useOrientation` ignora los mensajes que no conoce (`default: return s`), así que `info` y `fuentes` no rompen nada. Todo lo nuevo del contrato es opcional.
- **Verificado en el navegador** (Chromium, API local 1.12.0): mensaje inicial "Escribe o da clic en el micrófono para empezar", micrófono apagado al entrar, saludo y explicación de la tutela visibles, 0 errores en la consola. `tsc -b` y `npm run build` pasan.
- **Único cambio de front en esta versión hecho fuera del equipo:** b0191e8, el micrófono no se activa solo al entrar (pedido explícito de Edwin).

## 2. Qué falta conectar (por prioridad)

Detalle y ejemplos JSON en `docs/guia-front-primer-nivel.md` (1.10.0 y 1.11.0) y `docs/guia-front-metricas.md` (1.12.0).

| # | Prioridad | Qué | Qué pasa hoy | Qué hacer |
|---|---|---|---|---|
| 1 | Alta | Mensaje `fuentes` (normas y sentencias que citó Croma) | Se ignora: la persona no ve las fuentes oficiales de la respuesta armada con Croma | Mostrarlas como enlaces debajo de la explicación (guía primer nivel §4) |
| 2 | Alta | `clarifying_question.motivo` | Todo sale como "Una pregunta más: …", también el saludo ("Una pregunta más: Hola, ¿en qué te puedo ayudar?") | Sin prefijo para `saludo`, `vago`, `ajeno`, `mecanismo`, `amenaza_sin_contexto` (guía §2) |
| 3 | Alta | `clarifying_question.emergencia` con `motivo: amenaza_sin_contexto` | La línea 123 solo aparece dentro del texto | Mostrar el aviso de líneas con botón de llamar, como en "¿Estás en peligro ahora?" (guía §2) |
| 4 | Alta | `accion_propia` (R4: impugnar una tutela, recurso…) | No se muestra: la persona ve la entidad pero no el plazo ni el enlace de radicación | Sección "Lo primero que debes hacer" antes de la primera puerta: acción y término, botón de radicación, acompañamiento (guía §7) |
| 5 | Alta | `naturaleza_laboral` (R1) | Con `conciliable: "no"` llega `conciliacion: null`; sin el campo la persona no ve por qué no se concilia | Mostrar `motivo` y `alternativa` en "¿Conciliar antes?" (guía §7) |
| 6 | Media | `acciones` (autonomía: ir a una pantalla, resaltar, abrir mapa, llamar, leer, detener…) | Se ignoran: el asistente no puede llevar a la persona a donde está el dato | Implementar la tabla de la guía §6; llamar nunca marca solo |
| 7 | Media | Mensaje `info` (tutela, derecho de petición…) | Se ve, porque la pregunta repite el texto, pero sin fuentes ni aviso | Mostrar `info` con `fuentes` y `aviso`, y no repetir la pregunta (guía §3) |
| 8 | Media | `Door.detalle` (R2: qué resuelve, qué no, requisitos, cómo se activa) | No se muestra | Debajo de cada puerta en "Otras opciones" (guía §7) |
| 9 | Media | Eventos de métricas (`POST /v1/metricas/eventos`) y `Sede.id` | Las métricas públicas del mapa (a qué sede va la gente) quedan vacías | `api/metricas.ts` y los puntos de la guía de métricas §2–§3; agregar `id?: string` a `Sede` |
| 10 | Baja | `status.audio_url`, `paso`, `progreso` (espera con audio) | La espera se lee generando audio (2,5–2,9 s) | Reproducir `API_URL + audio_url` (≈2 ms desde caché) y barra con `progreso` (guía §5) |

## 3. Accesibilidad de la app real

Escaneo de la app corriendo (`/` y `/chat`). Es una app pública para la ciudadanía: el contraste es lo primero.

| Prioridad | Hallazgo | Dónde buscarlo | Sugerencia |
|---|---|---|---|
| Alta | Texto blanco sobre el rojo de acento: 3,5–3,9:1 (pide 4,5:1) | Botones y etiquetas con fondo `#fa2a0e` / `#fb442b` (13 elementos) | Oscurecer el rojo de fondo (p. ej. hacia `#c41e0a`) o subir el texto a negrita grande |
| Alta | Texto rosado claro sobre rojo: 2,9–3,1:1 | `#fed4cf` y `#fedfdb` sobre `#fa2a0e` (11 elementos) | Usar blanco y un rojo más oscuro |
| Alta | Placeholder "Escribe aquí qué te pasó…" a 3,5:1 | `#828282` sobre `#2f2e2e` | Aclarar el placeholder (p. ej. `#a8a8a8`) |
| Media | Texto gris a 4,4:1 | `#6d6c6c` sobre `#ececec` (12 elementos) | Oscurecer un poco el gris (p. ej. `#5f5e5e`) |
| Media | Etiqueta "Asistente" a 10,88 px | Burbuja del chat | Llevarla a 11–12 px |
| Baja | Curva con rebote `cubic-bezier(0.68, -0.25, 0.27, 1.25)` (2 usos) | Animaciones | Revisar con `prefers-reduced-motion` |

Observaciones de estilo, sin impacto en accesibilidad (decisión del equipo de diseño): fuente Instrument Sans muy usada en la web, títulos en serif itálica a 60–72 px, etiqueta pequeña sobre cada título ("Paso 1", "Nuestro enfoque"), barra gruesa a un lado de `.orb-door` (`index.css` l. 142) y palabras solas en la última línea de algunos párrafos.

## 4. Maquetas (prioridad baja)

`docs/maqueta-entiapp-flujo.html` y `apps/web/public/ENTIAPP · Maqueta básica del flujo.html` son documentos de diseño: texto blanco sobre `#0a84ff` (3,6:1) y `#ff453a` (3,4:1), brillos de color con sombra sin desplazamiento, etiquetas a 10,5 px ("Asistente", "Tú", "Tu situación"), texto de 11,5 px e interlineado de 1,25. Conviene corregirlas solo si se siguen usando como referencia. Si la de `public/` no se usa en la app, se puede sacar de ahí, porque se publica con el sitio.

## 5. Siguiente revisión

Cuando el back se actualice o haya ramas de front nuevas: `git fetch`, revisar las ramas que tengan cambios en `apps/web` fuera de la versión y repetir este documento contra el contrato vigente.
