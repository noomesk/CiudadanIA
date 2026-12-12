# Cobertura de rutas y rutas propuestas · 12-dic-2026

Equipo CiudadanIA · reto MinJusticia "¿A qué puerta toco?"
Archivo de rutas nuevas: `kit/justicia/rutas_propuestas.csv` (R22 a R31). `rutas.csv` no se tocó.

## 1. Cifras clave del DANE para el pitch

Fuente: DANE, ECSC 2024, capítulo de problemas, desacuerdos, conflictos o disputas (periodo 2022-2023). Boletín técnico del 20-nov-2025 (`datos/tracks/justicia/dane_necesidades_juridicas_2024_boletin.pdf`) y anexo (`dane_necesidades_juridicas_2024_anexo.xlsx`).

| Cifra | Dato | Dónde |
|---|---|---|
| Personas con al menos un problema | 14,0 % de los adultos = 5,31 millones (sube 1,6 pp frente a 2020-2021) | Boletín p. 3, cuadro 1 |
| Problemas reportados | 7,62 millones en dos años | Boletín p. 5; Anexo Cuadro 2 |
| Las 3 categorías más grandes | Delitos 40,5 %, salud y pensiones 14,8 %, servicios públicos 10,3 % | Boletín p. 5 |
| Afectación máxima | 36,1 % de los problemas se calificó 10 de 10 | Boletín p. 8 |
| No hizo nada | 48,9 % de los problemas; solo 36,7 % fue a una institución | Boletín p. 9 |
| No supo a dónde ir | 12,6 % de quienes no hicieron nada "no supo qué hacer, ante quién acudir o cómo"; 20,3 % dijo que tomaba demasiado tiempo o trámites | Boletín p. 10 |
| Solucionados | Solo 31,9 % (23,7 % en lo rural) | Boletín p. 14 |
| Entidad más visitada | Policía 21,7 %, empresas de servicios públicos 13,0 %, Fiscalía 10,6 %, EPS y Sisbén 7,4 % | Boletín p. 12, cuadro 2 |
| Sin asesoría | 83,8 % de los problemas se enfrentó sin ninguna asesoría; 8,6 % de ellos porque no sabía que existía | Anexo Cuadros 21 y 22 |
| Ciudades | Pasto 28,0 %, Villavicencio 23,3 %, Bogotá 23,0 % de adultos con problemas | Boletín p. 4 |

Frase para el pitch: "Cada dos años, 7,6 millones de problemas. La mitad no hace nada, y solo uno de cada tres se resuelve."

Contraste (HIIL 2024, 16 municipios, muchos PDET, n = 3.290 problemas; PDF p. 34, gráfica 5.9): vecinos 25 %, servicios estatales 14 %, delitos 14 %, tierras 10 %, empleo 9 %, familia 8 %. En la ruralidad pesan más tierras y vecinos que en el promedio nacional.

## 2. Qué parte de los problemas cubren hoy las 21 rutas

**Método.** Tomé las 105 tipologías del anexo DANE (Cuadros 3a a 3ñ, total nacional, hombres + mujeres = 7.617 mil problemas). Clasifiqué cada tipología contra `rutas.csv`:
- **Cubierta (1):** una ruta nombra el problema y la primera puerta sirve (p. ej. "demora en citas o autorizaciones" → R11).
- **Parcial (0,5):** existe una ruta cercana, pero no nombra el problema o la primera puerta no es la útil (p. ej. "me cortaron el servicio" frente a R09, que habla de la factura).
- **Sin cubrir (0).**

Cobertura = suma ponderada / 7.617 mil. Doy cotas: estricta (parcial = 0) y amplia (parcial = 1). Script: `investigacion/cobertura_rutas_12dic.py` con `investigacion/dane_tipologias_12dic.json` (la clasificación tipología por tipología está ahí).

| | Hoy (R01-R21) | Con R22-R31 |
|---|---|---|
| Estimación central | **80,8 %** | **92,6 %** |
| Cota estricta / amplia | 71,9 % / 89,8 % | 88,1 % / 97,0 % |
| Sin contar delitos (hurto y estafa inflan la cifra: son 2,4 millones) | 71,2 % | 88,5 % |

Lectura honesta: el 80 % se explica sobre todo porque una sola ruta (R15, hurto y estafa) cubre el 31 % de todos los problemas. Fuera de delitos, hoy cubrimos unos 7 de cada 10.

Limitaciones: es cobertura por tema, no prueba que el buscador entienda la frase de la persona; las tipologías con CVE mayor a 15 % son imprecisas (casi todas las pequeñas); el DANE mide problemas, no trámites (por eso documentos de identidad casi no aparece).

## 3. Huecos más grandes (miles de problemas sin cubrir)

| Hueco | Miles | Fuente | Decisión |
|---|---|---|---|
| Servicio cortado o mal prestado | 358,2 (hoy medio cubierto) | Cuadro 3c | R23 |
| Entorno y espacio público (huecos, andenes, obras, invasión) | 295,2 | Cuadro 3g | R22 |
| Ciberdelitos y fraude bancario | 172,9 (medio cubierto) | Cuadro 3n | R24 |
| Impuestos, multas y comparendos | 109,3 (medio cubierto) | Cuadro 3k | R25 |
| Afiliación a salud y Sisbén | 80,9 | Cuadro 3j | R29 |
| Contaminación y recursos comunitarios | 76,1 | Cuadro 3i | Siguiente ola (CVE 23-44 %) |
| Difamación, chismes, injuria | 78,6 | Cuadros 3f y 3n | R27 |
| Centrales de riesgo y datos personales | 71,3 | Cuadros 3e y 3b | R26 |
| Daños en la vivienda (humedad, constructora) | 46,7 | Cuadro 3f | Siguiente ola |
| Cuidado y maltrato de personas mayores | 37,5 | Cuadro 3a | R28 |
| Acoso laboral | 30,1 (medio cubierto por R12) | Cuadro 3d | Siguiente ola |
| Formalización de tierras y despojo | 21,5 (HIIL: 10 % en municipios PDET) | Cuadros 3h y 3ñ | R31 |
| Documentos de identidad | 2,1 en el DANE, pero 10,1 % de los procesos de casas de justicia | Casas de justicia 2024+ | R30 |

**Lo que los datos descartan por ahora.** Pensiones (pago de mesada 3,7 mil, acceso 4,5 mil, traslados 1,7 mil) y accidentes o riesgos laborales (9,3 mil, junto con aportes) son muy pequeños en la ECSC y con CVE de 50 a 90 %. Despojo de tierras es solo 2,1 mil a nivel nacional; entra en R31 por el peso que tiene en la ruralidad (HIIL) y no por la cifra nacional.

Otras fuentes revisadas:
- Casas de justicia (2,14 millones de procesos desde 2024): comisaría de familia 21,7 %, inspección de policía 14,9 %, Registraduría 10,1 %, personería 9,4 %, enlace de víctimas 8,7 %.
- Conciliación SICAAC 2024-2025 (355.131 solicitudes): obligaciones con los hijos 26,2 %, contratos 18,0 %, responsabilidad extracontractual 10,7 %, contrato de trabajo 7,3 %, unión marital 6,3 %, consumo 4,2 %. Todo eso ya lo cubren R01, R02, R05, R12, R19 y R21. Dato curioso: los acuerdos de apoyo para personas con discapacidad (Ley 1996 de 2019) ya son 1,9 %; podría ser una ruta futura.

## 4. Rutas propuestas (R22 a R31)

| ID | Problema en palabras de la gente | Primera puerta | ¿Concilia antes? | Por qué |
|---|---|---|---|---|
| R22 | Hueco, andén dañado u obra que me afectó / invadieron el andén | Petición a la alcaldía; inspección de policía si hay ocupación | Sí, solo para demandar reparación directa | 295 mil; ninguna ruta actual |
| R23 | Me cortaron el agua, la luz o el gas / el servicio llega mal | Reclamo escrito a la empresa | No | 358 mil; R09 solo nombra la factura |
| R24 | Me sacaron plata de la cuenta por internet / compra que no hice | El banco: bloqueo y reversión (5 días hábiles) | No | 173 mil; la puerta útil es el banco, no solo la Fiscalía |
| R25 | Comparendo o fotomulta injusta / cobro de multa o impuesto | Audiencia en tránsito; recurso ante hacienda | No para impugnar | 109 mil; 77 % de los problemas con el Estado |
| R26 | Me reportaron en Datacrédito / usan mis datos sin permiso | Reclamo a la fuente o la central (15 días hábiles) | No | 71 mil |
| R27 | Me están difamando, en el barrio o en redes | Conciliación (centro, equidad o fiscal) | Sí (querellable) | 79 mil |
| R28 | Mi papá o mamá mayor está abandonado o lo maltratan | Comisaría de familia | Solo para alimentos; nunca para maltrato | 37,5 mil; población que va a crecer |
| R29 | No tengo EPS / me sacaron del Sisbén | Oficina del Sisbén y secretaría de salud | No | 81 mil |
| R30 | Mi registro civil o cédula tiene un error / no tengo papeles | Notaría o registraduría donde se registró | No | 10,1 % de las casas de justicia |
| R31 | Me quitaron la tierra por el conflicto / finca sin papeles | Unidad de Restitución de Tierras; ANT | No | HIIL: 10 % en municipios PDET; equidad rural |

Cada fila del CSV trae otras puertas gratuitas, qué pasa si no hay acuerdo, norma base, cuándo remitir a una persona, columna del directorio, la evidencia de frecuencia y el estado de verificación.

## 5. Verificación de normas

13 llamadas a Croma (Gestor Normativo de Función Pública; sin SIDN). Artículos leídos en el texto:
- Ley 1266 de 2008 art. 16: reclamo en 15 días hábiles; silencio = aceptado (num. 8, Ley 2157 de 2021) → R26.
- Ley 1480 de 2011 art. 51: reversión del pago por fraude, queja dentro de 5 días hábiles → R24.
- Ley 2126 de 2021 art. 5: competencia de la comisaría, incluido el cuidador (lit. c) → R28.
- Decreto 1260 de 1970 art. 91: corrección de errores mecanográficos por el registrador; los demás, por escritura → R30.
- Existencia y objeto: Decreto 064 de 2020 (afiliación de oficio) → R29; Ley 1843 de 2017 (vía Concepto C.E. 2433 de 2020) → R25.

Reutilizadas de `rutas.csv` (ya verificadas vía SIDN): Ley 906 art. 522 (R15) → R27; Ley 142 arts. 152-153 (R09) → R23; Ley 2220 art. 92 (R17) → R22 y R25. Respaldo LegalApp: 308, 821, 255, 893, 890, 452, 824, 910, 256, 738, 1081, 207, 697, 480, 152.

Pendientes para la abogada (columna `verificar_con_abogada`): art. 140 de la Ley 1801; art. 164 de la Ley 1437; arts. 136-137 y 154-159 de la Ley 142; plazos de la Ley 769 (11 días hábiles, prescripción de 3 años); Ley 1850 de 2017; arts. 72-76 de la Ley 1448; la exclusión de lo tributario en la conciliación.

## 6. Siguiente ola (no entran ahora)

Contaminación y recursos comunitarios (76 mil, CVE alto); daños en la vivienda o la constructora (47 mil); acoso laboral (30 mil, Ley 1010 de 2006, LegalApp 352); paternidad (19 mil); acuerdos de apoyo para personas con discapacidad (1,9 % de la conciliación).
