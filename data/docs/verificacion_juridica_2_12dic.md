# Verificación jurídica 2 (pendientes de la abogada) - 12-dic-2026

Verificador: agente jurídico de CiudadanIA. Alcance: puntos 1 a 7 del encargo. No se editaron `kit/justicia/rutas.csv` ni la matriz: aquí solo se proponen cambios.
Llamadas a Croma: 21 de 30 (14 Función Pública, 6 SIDN, 1 Corte Constitucional). Además: búsqueda web y lectura de páginas oficiales (varios portales fallaron: secretariasenado, SUIN y normograma de Cancillería no cargaron).
Regla: cita literal máximo 30 palabras. Si algo no quedó confirmado en fuente, se dice.

## Resumen de hallazgos que cambian el producto

1. **La violencia intrafamiliar ya no es querellable ni conciliable en lo penal** desde la Ley 1542 de 2012. La amenaza (CP 347) tampoco aparece en el art. 74 vigente: es de oficio.
2. **R16 está mal calculado**: el plazo de 4 años "desde la promulgación" es el del texto original de la Ley 1448 (vencido en 2015). La Ley 2421 de 2024 solo cambió el parágrafo transitorio: ventana de 24 meses que **venció el 22-ago-2026**. Hoy rige el plazo de 3 años desde el hecho, más la excepción por fuerza mayor.
3. **Trabajo: hay un Código Procesal del Trabajo nuevo** (Ley 2452 de 2025, vigente desde el 2-abr-2026). Donde no hay juez laboral, conoce el juez **civil o promiscuo del circuito**, no el municipal. La celda Trabajo × "Juzgado civil o promiscuo municipal" debe pasar a "No aplica".
4. El Decreto 902 de 1988 está vigente (con Decreto 1729 de 1989). Exige herederos "plenamente capaces" y acuerdo de todos. En la sucesión como tal no hay conciliación previa obligatoria (sí en la rescisión de la partición).
5. Ley 142: la ruta es reclamo, respuesta en 15 días hábiles (si no, silencio positivo), reposición y apelación en subsidio dentro de 5 días, y la apelación la resuelve la Superservicios.

---

## Punto 1. Art. 74 Ley 906 de 2004 vigente: VIF (CP 229) y amenaza (CP 347)

| Pregunta | Veredicto | Cita literal | Fuente |
|---|---|---|---|
| ¿VIF querellable hoy? | **NO**. Es de oficio desde la Ley 1542 de 2012 (art. 2), declarada exequible en C-022 de 2015 | Ley 1542/2012 art. 2: "Suprímanse del numeral 2, del artículo 74 de la Ley 906 de 2004 [...] las expresiones: violencia intrafamiliar (C. P. artículo 229); e inasistencia alimentaria" | https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=48239 ; https://www.corteconstitucional.gov.co/relatoria/2015/c-022-15.htm |
| Texto vigente del art. 74 | La lista actual (Gestor Normativo, texto consolidado) **no incluye** ni el 229 (VIF), ni el 233 (inasistencia), ni el 347 (amenazas) | Art. 74 vigente, parágrafo: "No será necesario querella [...] en los cuales el sujeto pasivo sea menor de edad, inimputable o se refieran a presuntas conductas punibles de violencia contra la mujer." | https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=14787 (art. 74 y "Texto anterior" con las modificaciones de Ley 1142/2007 art. 4 y Ley 1453/2011 art. 108) |
| ¿Amenaza (CP 347) querellable? | **NO**. No figura en el art. 74 vigente ni en su texto anterior (Ley 1142/1453). Es de oficio, sin conciliación previa obligatoria | (Ausencia en la lista; ver texto vigente arriba) | Misma URL |
| ¿Se puede conciliar la VIF? | **No en lo penal**: la conciliación preprocesal del art. 522 solo es requisito "cuando se trate de delitos querellables", y la VIF dejó de serlo. La Ley 1959/2019 art. 5 además prohíbe convertirla en acción privada (verificado en la ronda anterior). Lo de "nunca se concilia" queda **respaldado por ley**, no solo como regla de producto | Art. 522 (ronda SIDN anterior): "se surtirá obligatoriamente y como requisito de procedibilidad [...] cuando se trate de delitos querellables" | SIDN Ley 906 (ver verificacion_normas_sidn_12dic.md) |
| Hurto simple y estafa | Siguen querellables hasta 150 SMMLV | "hurto simple cuya cuantía no exceda de ciento cincuenta (150) salarios mínimos mensuales legales vigentes" | FP i=14787 |

Notas:
- No pude identificar con certeza qué ley dio la redacción exacta actual del inciso 1 ("con excepción de: [...] C. P. artículo 193 [...]"); el Gestor Normativo no lo dice en el tramo leído. El contenido material (sin VIF ni amenazas) sí está confirmado.
- Novedad útil para R15: la Ley 2477 de 2025 (art. 4, nuevo art. 78A) permite extinguir la acción penal por reparación integral en delitos contra el patrimonio, salvo hurto con violencia y extorsión (FP i=260798).
- Lo que no verifiqué literalmente: la Ley 1257 de 2008 art. 8 lit. k (derecho a no ser confrontada con el agresor). Si se quiere citar, toca leerla antes.

**Cambios propuestos**
- R03 `verificar_con_abogada`: dejar vacío.
- R03 `verificacion_norma`: "Verificado: VIF no es querellable desde Ley 1542 de 2012 art. 2 (exequible C-022/15); sin querella no hay conciliación preprocesal (Ley 906 art. 522). Ley 2126 art. 20 (medida de protección); CP art. 229 con penas de Ley 1959/2019".
- R03 `norma_base`: agregar "Ley 1542 de 2012 art. 2".
- R15 `conciliacion_previa`: "Solo en delitos querellables (p. ej. hurto simple o estafa hasta 150 SMMLV, injuria, lesiones leves): conciliación ante fiscal o centro de conciliación. La amenaza NO es querellable: denuncia directa, sin conciliar".
- R15 `verificar_con_abogada`: dejar vacío. `verificacion_norma`: "Verificado con texto vigente (Gestor Normativo): art. 74 no incluye amenazas (CP 347) ni VIF; art. 522 conciliación solo en querellables".
- R15 `fuente_oficial`: agregar https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=14787

---

## Punto 2. Sucesión notarial

| Pregunta | Veredicto | Cita literal | Fuente |
|---|---|---|---|
| ¿Sigue vigente el Decreto 902 de 1988? | **SÍ** (expedido con facultades de la Ley 30 de 1987; art. 1 modificado por Decreto 1729 de 1989). No encontré derogatoria. Su art. 13 solo deroga lo contrario | Art. 1 (mod. D. 1729/89): "Podrán liquidarse ante notario publico las herencias de cualquier cuantía" | Normograma Colpensiones (Avance Jurídico): https://normativa.colpensiones.gov.co/colpensiones/docs/decreto_0902_1988.htm ; https://www.icbf.gov.co/cargues/avance/compilacion/docs/decreto_1729_1989.htm |
| Requisitos | Todos los herederos, legatarios y cónyuge deben ser capaces y estar de acuerdo; con abogado (salvo cuantías bajas); notario del último domicilio del causante | "siempre que los herederos, legatarios y el cónyuge sobreviviente [...] sean plenamente capaces [...] procedan de común acuerdo y lo soliciten por escrito mediante apoderado" | Misma |
| Respaldo legal actual | CGP art. 487 deja a salvo el trámite notarial (verificado en la ronda anterior) | "sin perjuicio del trámite notarial previsto en la ley" | SIDN Ley 1564 |
| ¿Está en el Decreto 1069 de 2015? | No lo confirmé. Por tener fuerza de ley no se compila en el decreto único reglamentario (inferencia, no verificada) | - | - |
| ¿Conciliación previa obligatoria en sucesiones? | **NO para abrir la sucesión** (ni ante notario ni en el juzgado): la Ley 2220 la exige en civil solo "en los procesos declarativos", y la sucesión es liquidatoria (además se emplaza a indeterminados). **SÍ para la rescisión de la partición** (art. 69 num. 4) | Ley 2220 art. 69 num. 4: "Rescisión de la partición en las sucesiones y en las liquidaciones de sociedad conyugal o de sociedad patrimonial" | https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=188766 |

Reserva para la abogada: el art. 69 num. 8 ("En todos aquellos que no estén expresamente exceptuados por la ley") es amplio. Mi lectura es que no alcanza el proceso liquidatorio de sucesión, pero es interpretación.

**Cambios propuestos (R20)**
- `conciliacion_previa`: "No para abrir la sucesión (es un trámite de liquidación). Sí, si después se pide anular o rescindir la partición (Ley 2220 art. 69 num. 4)".
- `norma_base`: "Decreto 902 de 1988 (mod. Decreto 1729 de 1989); Código General del Proceso arts. 487 y 522; Ley 2220 de 2022 art. 69 num. 4".
- `remitir_a_persona_si`: "Hay menores de edad o personas sin plena capacidad entre los herederos, o no hay acuerdo (la notaría exige herederos plenamente capaces y de común acuerdo)".
- `verificar_con_abogada`: "Confirmar lectura de Ley 2220 art. 69 num. 8 frente a la sucesión judicial".
- `verificacion_norma`: "Verificado: Decreto 902/1988 art. 1 (mod. D. 1729/1989) vigente: notaría si todos son plenamente capaces y están de acuerdo, con abogado; CGP art. 487".
- `fuente_oficial`: agregar las dos URL del normograma de arriba + FP i=188766.

---

## Punto 3. Ley 142 de 1994, arts. 154 a 159 (texto vigente en el Gestor Normativo)

| Artículo | Contenido | Cita literal | Fuente |
|---|---|---|---|
| 154 | Recursos contra negativa del contrato, suspensión, terminación, corte y facturación. Reposición en 5 días; no se reclaman facturas de más de 5 meses; sin abogado; apelación ante la Superservicios | "En ningún caso, proceden reclamaciones contra facturas que tuviesen más de cinco (5) meses de haber sido expedidas" / "La apelación se presentará ante la superintendencia." | https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=2752 |
| 154 (plazo) | Reposición contra la respuesta al reclamo de facturación | "debe interponerse dentro de los cinco (5) días siguientes a la fecha de conocimiento de la decisión" | Misma |
| 155 | No hay que pagar la factura en discusión para reclamar; no hay corte mientras se resuelve; sí hay que pagar lo no discutido | "Ninguna empresa de servicios públicos podrá exigir la cancelación de la factura como requisito para atender un recurso" / "deberá acreditar el pago de las sumas que no han sido objeto de recurso, o del promedio del consumo de los últimos cinco períodos" | Misma |
| 157 | La personería asesora gratis | "Las personerías municipales deberán asesorar a los suscriptores o usuarios que deseen presentar recursos" | Misma |
| 158 | 15 días hábiles para responder; silencio administrativo positivo | "dentro del término de quince (15) días hábiles [...] se entenderá que el recurso ha sido resuelto en forma favorable a él" | Misma |
| 159 (mod. Ley 689/2001 art. 20) | La apelación solo va en subsidio de la reposición | "El recurso de apelación sólo puede interponerse como subsidiario del de reposición ante la superintendencia." | Misma |

Ruta exacta para la herramienta:
1. Reclamo escrito o verbal a la empresa (Oficina de PQR, art. 153), dentro de los 5 meses siguientes a la expedición de la factura. Pagar lo no discutido (o el promedio de los últimos 5 períodos).
2. La empresa responde en 15 días hábiles. Si no responde, gana el usuario (silencio positivo, art. 158).
3. Si la respuesta es negativa: dentro de 5 días hábiles, recurso de reposición **y en subsidio apelación**, presentados ante la empresa (si no se pide la apelación junto con la reposición, se pierde).
4. La apelación la resuelve la Superintendencia de Servicios Públicos.
5. Después: demanda ante lo contencioso administrativo, con conciliación previa ante la Procuraduría (Ley 2220 art. 92, verificado en la ronda anterior). Esta etapa ya pide abogado.

Reserva: el Gestor Normativo muestra el art. 159 abreviado. En la versión de la Ley 689 de 2001 que conozco, la apelación se presenta ante la empresa, que remite el expediente a la Superservicios. No leí ese texto literal.

**Cambios propuestos (R09)**
- `primera_puerta`: "Reclamo a la empresa (Oficina de Peticiones, Quejas y Recursos) dentro de los 5 meses siguientes a la factura".
- `si_no_hay_acuerdo`: "Reposición y en subsidio apelación en 5 días hábiles; la apelación la decide la Superservicios; después juez contencioso con conciliación previa ante la Procuraduría".
- `conciliacion_previa`: "No para reclamar. Sí (ante la Procuraduría) solo si al final se demanda ante lo contencioso (Ley 2220 art. 92)".
- `norma_base`: "Ley 142 de 1994 arts. 152 a 159".
- `verificar_con_abogada`: dejar vacío.
- `verificacion_norma`: "Verificado: Ley 142 art. 154 (5 meses, 5 días, apelación ante Superservicios), 155 (no exigir pago de lo reclamado), 157 (personería asesora), 158 (15 días hábiles y silencio positivo), 159 (apelación subsidiaria)".
- `fuente_oficial`: https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=2752

---

## Punto 4. Víctimas: Ley 2421 de 2024 art. 77 (art. 155 Ley 1448)

| Pregunta | Veredicto | Cita literal | Fuente |
|---|---|---|---|
| Fecha de promulgación | **22 de agosto de 2024**, Diario Oficial 52.856 (SIDN y Gestor Normativo coinciden: expedición, publicación y vigencia el mismo día) | - | SIDN N71180: https://sidn.ramajudicial.gov.co/SIDN/NORMATIVA/TEXTOS_COMPLETOS/7_LEYES/LEYES%202024/Ley%202421%20de%202024.pdf ; https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=250056 |
| ¿Qué modifica el art. 77? | **Solo el parágrafo transitorio** del art. 155 | "Modifíquese el parágrafo Transitorio del artículo 155 de la Ley 1448 de 2011, modificado por el artículo por el artículo 3° de la Ley 2343 de 2023" | SIDN N71180, art. 77 |
| ¿Plazo de 4 años hasta 2028? | **NO (corregir R16)**. El inciso de "cuatro (4) años contados a partir de la promulgación de la presente ley" está dentro del art. 155 de la **Ley 1448**: "presente ley" es la Ley 1448 (10-jun-2011). Ese plazo venció en 2015. La Ley 2421 lo transcribe como contexto, pero su encabezado dice que solo modifica el parágrafo | Inciso: "en un término de cuatro (4) años contados a partir de la promulgación de la presente ley para quienes hayan sido victimizadas con anterioridad a ese momento, y de tres (3) años" | SIDN N71180, art. 77 |
| Plazo para hechos posteriores a 2011 | **3 años desde el hecho** (Ley 2343 de 2023 art. 3 pasó de 2 a 3 años; confirmado por el informe de conciliación, no leí el texto sancionado completo) | "tres (3) años contados a partir de la ocurrencia del hecho" | SIDN N71180 art. 77 ; Ley 2343: https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=227890 |
| Ventana transitoria (quien nunca declaró o fue rechazado por declarar tarde) | 24 meses desde la promulgación: **hasta el 22-ago-2026. YA VENCIÓ** (hoy 12-dic-2026). La Unidad para las Víctimas lo lee igual en su ABC | "podrán rendirla hasta dentro de los 24 meses siguientes a la promulgación de esta ley" | SIDN N71180 art. 77 ; ABC UARIV: https://www.unidadvictimas.gov.co/wp-content/uploads/2025/12/Abece-Ley-2421.pdf |
| ¿Qué queda hoy para hechos viejos? | La excepción por fuerza mayor o caso fortuito (art. 155 y art. 61 Ley 1448, que la Ley 2343 conserva). No leí el inciso literal en esta ronda | - | - |

**Cambios propuestos (R16)**
- `primera_puerta`: sin cambio (Ministerio Público: personería, Defensoría o Procuraduría).
- `remitir_a_persona_si`: "Amenaza actual (Defensoría y UNP) o el hecho pasó hace más de 3 años (habrá que explicar la fuerza mayor ante el Ministerio Público)".
- `verificar_con_abogada`: "Confirmar lectura: Ley 2421 art. 77 solo modificó el parágrafo transitorio (ventana vencida el 22-ago-2026); plazo general 3 años desde el hecho (Ley 2343/2023)".
- `verificacion_norma`: "Corregido: plazo general de 3 años desde el hecho (Ley 1448 art. 155, mod. Ley 2343/2023 art. 3); la ventana de 24 meses de la Ley 2421 art. 77 (promulgada el 22-ago-2024, D.O. 52.856) venció el 22-ago-2026; si pasó más tiempo, declarar igual alegando fuerza mayor".
- `norma_base`: "Ley 1448 de 2011 arts. 61 y 155 (mod. Ley 2343 de 2023 art. 3); Ley 2421 de 2024 art. 77".
- Texto al usuario: nunca decir "ya no puede". Decir: "Ve a la personería y declara. Si pasaron más de 3 años, explica qué te impidió hacerlo antes".

---

## Punto 5. Trabajo: juez competente y conciliación

| Pregunta | Veredicto | Cita literal | Fuente |
|---|---|---|---|
| ¿Sigue rigiendo el CPTSS art. 12 (mod. Ley 1395/2010 art. 46)? | **NO**. La Ley 2452 de 2025 expidió un **nuevo Código Procesal del Trabajo** y derogó los arts. 46 y 49 de la Ley 1395. Vigente un año después de publicada (D.O. 53.077 del 2-abr-2025), o sea **desde el 2-abr-2026**. Los procesos anteriores siguen con la norma vieja | Art. 330: "El presente código entrará en vigencia un (1) año después de su publicación." | SIDN N70612: https://sidn.ramajudicial.gov.co/SIDN/NORMATIVA/TEXTOS_COMPLETOS/7_LEYES/LEYES%202025/Ley%202452%20de%202025.pdf ; derogatoria anotada en SIDN N4742 (Ley 1395) |
| Juez por cuantía | Juez **laboral municipal** hasta 40 SMMLV; juez laboral del circuito por encima | Art. 13: "Los jueces laborales municipales conocen en primera instancia de los procesos de mínima cuantía cuyo monto no exceda del equivalente a cuarenta (40) veces el salario mínimo" | SIDN N70612 art. 13 |
| ¿Dónde no hay juez laboral? | **Juez civil o promiscuo del CIRCUITO** (no el municipal) | Art. 13: "En los lugares o municipios que no cuenten con jueces laborales del circuito, conocerán de estos asuntos [...] los jueces civiles del circuito o promiscuo del circuito." | SIDN N70612 arts. 10, 13 y 14 |
| Sin juez laboral municipal | Asume el laboral del circuito o, en su defecto, el civil o promiscuo del circuito | "asumirá la competencia de esos asuntos el juez laboral del circuito o en su defecto los jueces civiles del circuito o promiscuos del circuito" | SIDN N70612 art. 13 |
| ¿Conciliación prejudicial obligatoria? | **NO**. Doble fuente | Ley 2452 art. 19: "La conciliación en asuntos laborales no constituye requisito de procedibilidad." Ley 2220 art. 67 par. 1: "La conciliación en asuntos laborales no constituye requisito de procedibilidad." | SIDN N70612 ; FP i=188766 |
| Contra entidades públicas | La reclamación administrativa ya no es requisito de procedibilidad (art. 11) | "sin que en ningún caso sea requisito de procedibilidad" | SIDN N70612 art. 11 |
| ¿Ley 2213 de 2022? | Es sobre medios virtuales; no cambia la competencia (no verificado en esta ronda) | - | - |
| Control constitucional | C-352/26 (11-nov-2026) declaró exequible el art. 300 de la Ley 2452. No encontré fallo contra el art. 13 | - | https://www.corteconstitucional.gov.co/relatoria/2026/C-352-26.htm |

Aviso: el Gestor Normativo todavía muestra el art. 12 del Decreto 2158 de 1948 con un texto viejo (5 y 2 salarios mínimos). Está desactualizado: no lo citen.

**Cambios propuestos**
- R12 `si_no_hay_acuerdo`: "Juez laboral municipal (hasta 40 SMMLV) o laboral del circuito; donde no haya juez laboral, juez civil o promiscuo del circuito (Ley 2452 de 2025 art. 13)".
- R12 `conciliacion_previa`: "No: en laboral la conciliación no es requisito (Ley 2452 de 2025 art. 19; Ley 2220 art. 67 par. 1)".
- R12 `norma_base`: "Código Sustantivo del Trabajo; Ley 2452 de 2025 (Código Procesal del Trabajo) arts. 13 y 19; Ley 2220 de 2022 art. 67".
- R12 `fuente_oficial`: agregar la URL SIDN de la Ley 2452.
- Matriz, celda TRA × JCM: `rol` "No aplica", `codigo` "N", `condicion` "Donde no hay juez laboral conoce el juez civil o promiscuo del CIRCUITO, no el municipal (Ley 2452 de 2025 art. 13)", `base_normativa` "Ley 2452 de 2025 arts. 10, 13 y 14".
- Matriz, celda TRA × JLA: en `condicion` agregar "Laboral municipal hasta 40 SMMLV; si no hay juez laboral, civil o promiscuo del circuito", `base_normativa` "Ley 2452 de 2025 art. 13".
- Matriz, celda SAL × JCM (hoy "Aplica"): revisar. Para tutela sirve cualquier juez; para demandas de seguridad social rige lo mismo que en Trabajo (circuito). Proponer `condicion` "Solo para tutela; las demandas de seguridad social van al juez laboral o al civil o promiscuo del circuito".

---

## Punto 6. Cruces de la matriz en "alertas"

Códigos: P = Primera puerta, A = Aplica, O = Solo orienta, N = No aplica. Donde no cito norma literal es porque no gasté cuota en leerla: son recomendaciones razonadas para que la abogada las confirme.

| Cruce | ¿"No aplica" es correcto? | Propuesta | Razón |
|---|---|---|---|
| Vivienda y vecinos × Defensoría del Pueblo | Parcial | **O (Solo orienta)**. Condición: "Desalojos de familias vulnerables y defensa pública si no puede pagar abogado" | La Defensoría orienta y acompaña desalojos y presta defensoría pública. No decide conflictos de arriendo ni de vecinos (sin verificación literal) |
| Consumo × Fiscalía | No | **O**. Condición: "Solo si hubo estafa, fraude o suplantación (ver R15)" | La estafa es delito (querellable hasta 150 SMMLV, art. 74 vigente). R08 ya remite a Fiscalía en fraude: la matriz debe ser coherente |
| Servicios públicos × Centro de conciliación | **Sí, correcto** | Mantener N | La factura se discute con los recursos de la Ley 142 (arts. 154 a 159), no en un centro de conciliación. Excepción menor no modelada: daños a aparatos por falla del servicio (reclamo civil) |
| Servicios públicos × Procuraduría | No del todo | **A**. Condición: "Solo si, después de la Superservicios, se va a demandar ante el juez contencioso (conciliación previa)" | Ley 2220 art. 92 exige conciliación ante la Procuraduría para nulidad y restablecimiento (verificado en la ronda anterior). Es una puerta tardía pero real |
| Conflicto armado × Comisaría de familia | **Sí, correcto** | Mantener N | La declaración es ante el Ministerio Público (Ley 1448 art. 155). Si hay violencia en la familia, la ruta es la de Familiares |
| Conflicto armado × Fiscalía | No | **O**. Condición: "Denunciar el delito (desplazamiento, amenaza, desaparición) es un derecho, pero no es requisito para entrar al registro" | Los hechos victimizantes son delitos. El registro solo exige la declaración ante el Ministerio Público |
| Relación con el Estado × Fiscalía | No | **O**. Condición: "Si un funcionario pidió plata o cometió otro delito (cohecho, concusión, prevaricato)" | Casos de corrupción. Lo normal sigue siendo petición, tutela o contencioso |
| Trato discriminatorio × Inspección de trabajo | No | **A**. Condición: "Si la discriminación ocurre en el trabajo (acoso laboral por discriminación)" | Ley 1010 de 2006: la discriminación laboral es una modalidad de acoso y el inspector recibe la queja en el sector privado. El Decreto 1040 de 2026 (MinTrabajo) reglamenta la Ley 1010 (lo vi en el Gestor Normativo; no leí el texto). Confirmar artículos |
| Trato discriminatorio × Procuraduría | No | **A**. Condición: "Si quien discrimina es un servidor público (queja disciplinaria)" | Ley 1952 de 2019 (Código Disciplinario): la Procuraduría y las personerías conocen faltas de servidores. La personería ya está en A; la Procuraduría debería seguirla en ese supuesto (sin verificación literal) |

---

## Punto 7. Lectura rápida del resto de rutas (sospechas, sin gastar cuota)

| Ruta | Sospecha | Sugerencia |
|---|---|---|
| R18 discriminación | Confirmado ahora: CP 134A y 134B no están en el art. 74 vigente, así que son de oficio y no hay conciliación previa | `verificar_con_abogada`: vacío. `verificacion_norma`: agregar "no querellable: no figura en art. 74 vigente (Gestor Normativo)" |
| R12 | Ver punto 5 (juez nuevo) | - |
| R14 lote/cerca | La perturbación de la posesión también es delito querellable (CP 264, art. 74 vigente). Si la persona va por lo penal, aplica la conciliación previa | Agregar a `otras_puertas_gratuitas` o a `remitir_a_persona_si`: "Si hubo invasión con violencia: denuncia (delito querellable, se concilia antes)" |
| R21 choque solo daños | Categoría DANE "Afectaciones derivadas de delitos" dudosa: el daño culposo en un carro no es delito (el daño en bien ajeno es solo doloso; inferencia) | Revisar categoría (podría ir en "Deudas y dinero" o en una civil). La ruta en sí está bien |
| R07 garantía | "sin abogado" ante la SIC puede depender de la cuantía | Confirmar Ley 1480 art. 58 (no leído en esta ronda) |
| R19 divorcio | Coherente con Ley 2220 art. 69 (num. 7 y 8). Ojo: si hay violencia, no mandar a conciliar (ya remite a R03) | Sin cambio |
| R13 ruido | La Ley 2220 arts. 73 y 74 reescribió los arts. 231 y 232 de la Ley 1801: la conciliación ante la autoridad de policía procede en cualquier etapa (verificado en la lectura de la Ley 2220) | Agregar "Ley 2220 de 2022 arts. 73 y 74" a `norma_base`. Sigue pendiente lo de la Ley 2450/2025 |
| R15 | Agregar como dato: Ley 2477 de 2025 art. 4 (art. 78A Ley 906), reparación integral en delitos patrimoniales | Opcional en `verificacion_norma` |
| R01, R02, R04, R05, R06, R08, R10, R11, R17 | Sin errores evidentes de puerta ni de conciliación | - |

## Lo que no se pudo confirmar
- Qué ley dio la redacción exacta del inciso 1 actual del art. 74 de la Ley 906 (el contenido sí está confirmado).
- El texto literal sancionado de la Ley 2343 de 2023 art. 3 y el inciso de fuerza mayor del art. 155.
- El texto exacto del art. 159 de la Ley 142 según la Ley 689 de 2001 (dónde se presenta la apelación).
- Si el Decreto 902 de 1988 aparece compilado en algún decreto único (no debería, por tener fuerza de ley).
- Artículos exactos de la Ley 1010 de 2006, la Ley 1952 de 2019 y la Ley 1257 de 2008 citados en el punto 6.
