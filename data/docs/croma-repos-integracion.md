# Repositorios de Croma: qué tomar para CiudadanIA

Revisado el 12-dic-2026 en github.com/orgs/croma-labs (16 repositorios). Todos tienen licencia MIT: se pueden usar dando crédito a Croma.

## Para usar ya

| Repositorio | Qué tomar | Para qué nos sirve | Quién |
|---|---|---|---|
| **ventanilla** (30 estrellas, en producción en gov.usecroma.com) | `src/countries/co/pii.ts`: detectores de cédula, teléfono, placa, cuenta y dirección | Tapar los datos personales del relato ANTES de mandarlo al modelo. Cumple nuestra regla de no guardar cédulas | Edwin |
| ventanilla | El flujo de 4 pasos: buscar en fuentes oficiales → borrador → comparar cada afirmación con la fuente → responder solo lo confirmado y citarlo | Es el mismo principio de "nunca inventar". Sirve como capa final: la respuesta solo dice lo que está en rutas.csv y el directorio | Angie |
| ventanilla | `evals/co.json`: 17 preguntas con hechos que la respuesta debe contener | El formato para nuestra prueba de acierto con casos_taxonomia.csv (rama + submateria + puerta) | Kevin |
| **croma-jev** | El motor de `src/lib/judge.ts`: el modelo solo contesta preguntas de sí o no y el código aplica las reglas para dar el resultado | Es nuestro diseño: el agente contesta las preguntas de desempate (reglas_desempate.csv) y las reglas eligen la submateria y la puerta. Además su pista `justicia.ts` fue escrita para este mismo reto | Angie y Edwin |
| **croma-chat-template** | Chat en Next.js con streaming, tarjetas de herramientas y conexión al MCP de Croma | Base del frontend si Angie todavía no tiene una. Usa Claude si hay clave de Anthropic | Angie |

## Para complementar los datos

| Repositorio | Archivo | Qué trae | Uso |
|---|---|---|---|
| croma-motherduck | `data/tutelas.json` | 234 tutelas de la Corte Constitucional de 2026 con la decisión | Cifra para el video: cuántas tutelas son de salud (respalda SSO01 y CON02) |
| croma-motherduck | `data/tramites.json` | 400 trámites del SUIT con propósito, tiempo y entidad | Llenar el "paso previo" de cada submateria con el trámite oficial |
| ventanilla | `src/countries/co/tramites.json` | 51 guías de trámites ya redactadas y citadas (cédula, pasaporte, Sisbén, pensión...) | Para ADM03, SSO02 y SSO03: enlace oficial y pasos sin escribirlos de nuevo |
| croma-notebooks | Notebooks | Análisis reproducibles con la API | Referencia para mostrar el método en la presentación |

## No sirve para este reto

transmilenio-live, paradero, santiago-3d, metro-bogota-live y tiny-bogota son de transporte. dian-facturacion-example es de facturación. croma-clickhouse es de SECOP. croma-perplexity y croma-n8n-templates son conectores para otras plataformas.

## Créditos de Croma con la cuenta nueva

- **Tu parte:** crear la clave de la API en platform.usecroma.com con la otra cuenta.
- **Dónde va la clave:** en `.env.local` como `CROMA_API_KEY`, nunca en el chat ni en el repositorio. Los tres repositorios la leen de ahí.
- **Conector de esta sesión:** sigue con la cuenta anterior. Para que use los créditos nuevos hay que reconectarlo con la otra cuenta en los ajustes de conectores de Claude.

## Crédito

En el README del proyecto: "Usa componentes de croma-labs/ventanilla y croma-labs/croma-jev (MIT)".
