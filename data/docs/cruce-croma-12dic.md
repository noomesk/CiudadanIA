# Cruce con Croma · 12-dic-2026

Tres cruces hechos con Croma (API de datos de gobierno) sobre las 71 submaterias de la taxonomía. Los archivos crudos están en `kit/justicia/croma/` y lo esencial ya está dentro de `taxonomia.json` (bloque `croma.por_submateria`) y de `taxonomia_submaterias.csv` (columnas `tramite_suit`, `tramite_suit_url`, `tramite_suit_coincidencia`, `tramite_en_linea`, `tutelas_corte_2025_2026`, `sentencias_ancla`).

## 1. Normas (SIDN y Función Pública)

- 92 citas revisadas: 62 confirmadas tal cual, 27 corregidas en la taxonomía, 3 con la vigencia sin confirmar por las herramientas (Código Civil y Decreto 999 de 1988).
- Correcciones principales:
  - Decreto 1352 de 2013 → Decreto 1072 de 2015, Libro 2, Parte 2, Título 5, Capítulo 1 (juntas de calificación).
  - Ley 2450 de 2025 sale de propiedad horizontal; queda en ruido (modifica el art. 33 de la Ley 1801).
  - Insolvencia: arts. 531 y ss. del CGP modificados por la Ley 2445 de 2025.
  - Víctimas: Ley 1448 art. 155, modificado por la Ley 2343 de 2023; la ventana extra para declarar ya cerró.
  - Migrantes: se suma el Decreto 1209 de 2024; el registro del PPT para adultos ya cerró.
  - Ley 906 art. 74 modificado por la Ley 1826 de 2017; la conciliación penal ahora remite a la Ley 2220 de 2022.
  - Disciplinario con la Ley 2094 de 2021; ambiental con la Ley 2387 de 2024; telecomunicaciones con la Resolución CRC 5111 de 2017.
- Para Sharon: el Decreto 902 de 1988 (sucesión notarial) no apareció en las herramientas; se dejó citado como compilado en el Decreto 1069 de 2015. Revisar también el Decreto Legislativo 1423 de 2026 (sismo), que trae medidas transitorias de arriendo y propiedad horizontal.
- Archivo: `croma/verificacion_normas_croma.csv`.

## 2. Trámites oficiales (SUIT)

- 53 de 71 submaterias quedaron con un trámite oficial: 17 coincidencias exactas y el resto parciales. 18 no tienen trámite en el SUIT (Fiscalía, denuncia ante la Policía, quejas ante Supersalud y Superfinanciera, Procuraduría y personerías, insolvencia, centros de conciliación, consultorios).
- Hallazgos útiles para la orientación:
  - El duplicado de cédula cuesta $67.350, pero es gratis para víctimas en el RUV, personas en el Sisbén y otros grupos.
  - En línea: protección de la UNP, conciliación de Supersociedades, SIC Facilita (responde en 15 días hábiles), Agencia Nacional de Tierras por WhatsApp, agendamiento de la Comisaría de Familia de Bogotá.
  - Renta Ciudadana: el hogar queda suspendido si no firma a tiempo el acta de compromiso, que se firma en línea.
  - Reclamo de estrato en Bogotá: silencio administrativo positivo a los 2 meses.
- Archivo: `croma/submaterias_suit.csv` (91 filas).

## 3. Tutelas de la Corte Constitucional (2025-2026)

- 599 sentencias T revisadas (361 de 2025 y 238 de 2026, hasta la T-409/26 del 7-dic). 515 caen en alguna submateria.
- Top 5: salud negada o demorada 93 (15,5 %), pensión 77 (12,9 %), estabilidad reforzada 50 (8,3 %), educación y colegio 48 (8,0 %), violencia en la familia 21 (3,5 %).
- 86 sentencias ancla para 48 submaterias, con enlace a la relatoría.
- Cifras para el video:
  - Casi 3 de cada 10 tutelas que revisó la Corte son por salud o pensión (170 de 599).
  - En 1 de cada 4 (140 de 599) la decisión llegó cuando el problema ya se había resuelto o el daño ya estaba hecho ("carencia actual de objeto"; conteo por texto).
  - 50 tutelas de personas despedidas estando protegidas; T-489/25: sin autorización del inspector de trabajo, el despido de una trabajadora embarazada no produce efecto.
- Advertencias: son las sentencias que la Corte escoge para revisar, no todas las tutelas del país; la clasificación por submateria es del equipo.
- Archivos: `croma/tutelas_por_submateria.csv`, `croma/tutelas_anclas.csv`, `croma/tutelas_resumen.md`.

La herramienta orienta a la vía; no es asesoría legal ni califica si algo es legal o ilegal.
