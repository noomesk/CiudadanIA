# Verificación jurídica 3 · 12-dic-2026

Verificador jurídico del equipo CiudadanIA. No repite lo de `verificacion_juridica_2_12dic.md`. Criterio: solo la vía correcta, nunca asesoría ni calificar conductas. No se editó ningún archivo del kit: los cambios quedan propuestos para que el equipo los aplique.

Fuentes: Croma (SIDN, Rama Judicial) con 16 de 25 llamadas, más búsqueda web y páginas oficiales (minsalud.gov.co, icbf.gov.co, policia.gov.co, corteconstitucional.gov.co, cancilleria.gov.co).

---

## 1. R16 · Ley 2343 de 2023, art. 3 (modifica el art. 155 de la Ley 1448)

**Veredicto: CONFIRMADO.** El texto sancionado fija 3 años e incluye el inciso de fuerza mayor.

- Plazo: "tres (3) años contados a partir de la ocurrencia del hecho respecto de quienes lo sean con posterioridad a la vigencia de la ley".
- Fuerza mayor: "En el evento de fuerza mayor que haya impedido a la víctima presentar la solicitud de registro en el término establecido en este artículo, se empezará a contar el mismo desde el momento en que cesen las circunstancias". La víctima informa del hecho al Ministerio Público.
- Art. 4, par. 1: los funcionarios tramitan las declaraciones extemporáneas por fuerza mayor o caso fortuito.
- URL: https://sidn.ramajudicial.gov.co/SIDN/NORMATIVA/TEXTOS_COMPLETOS/7_LEYES/LEYES%202023/Ley%202343%20de%202023.pdf (D.O. 52.623, 29-dic-2023)

**Cambio propuesto**
- `kit/justicia/rutas.csv`, R16, `verificar_con_abogada`: dejar vacío.
- R16, `verificacion_norma`: "Ley 1448 art. 155 mod. Ley 2343 de 2023 art. 3: 3 años desde el hecho; si hubo fuerza mayor, el plazo cuenta desde que cesa y se informa al Ministerio Público (texto sancionado, D.O. 52.623)".

## 2. R13 · Ley 2450 de 2025 y el art. 33 de la Ley 1801

**Veredicto: CONFIRMADO.** La Ley 2450 de 2025 (Ley contra el ruido, D.O. 53.049, 4-mar-2025), art. 18, modifica el art. 33 de la Ley 1801 y le agrega parágrafos (el texto vigente queda con los parágrafos 1 a 7). Reglamentada por el Decreto 1808 de 2026 (no leído).

Lo que importa para la ruta:
- Num. 1 a: ruido en fiestas y reuniones. La policía puede "desactivar temporalmente la fuente del ruido, en caso de que el residente se niegue".
- Par. 3: en propiedad horizontal y sectores residenciales, "se tendrán como plena prueba los testimonios, grabaciones, mediciones, entrevistas y actas desarrolladas por el comité de convivencia".
- Par. 4 y 5: la medición técnica basta en espacios públicos y semipúblicos, pero "Lo anterior no autoriza el ingreso a domicilio privado".
- Medida para el num. 1: Multa General tipo 4 y disolución de la reunión.
- Art. 21: agrega el num. 15 al art. 93 (ruido de actividades económicas en zonas residenciales o PH).
- URL: https://sidn.ramajudicial.gov.co/SIDN/NORMATIVA/TEXTOS_COMPLETOS/7_LEYES/LEYES%202025/Ley%202450%20de%202025.pdf

**Cambio propuesto**
- `rutas.csv`, R13, `verificar_con_abogada`: dejar vacío.
- R13, `norma_base`: "Ley 1801 de 2016 art. 33 (mod. Ley 2450 de 2025 art. 18); art. 93 num. 15 si el ruido viene de un negocio; Ley 675 de 2001 (comité de convivencia en PH)".
- R13, `verificacion_norma`: "Art. 33 mod. Ley 2450 de 2025 art. 18 (par. 1 a 7). Par. 3: en PH y zonas residenciales, grabaciones, testimonios y actas del comité de convivencia sirven de plena prueba".
- R13, `otras_puertas_gratuitas`: agregar al final "Si vive en propiedad horizontal: el comité de convivencia (sus actas y las grabaciones sirven de prueba ante la inspección)".
- Si el ruido viene de un establecimiento de comercio: la autoridad que lo revisa es la inspección de policía por el art. 93 num. 15 (nueva bifurcación o nota en `remitir_a_persona_si`).

## 3. R20 · ¿Exige el art. 69 num. 8 de la Ley 2220 conciliación previa en sucesiones?

**Veredicto: NO CONFIRMADO con fuente literal. Mantener la reserva.**

- Art. 69 (asuntos de familia conciliables) nombra "4. Rescisión de la partición en las sucesiones..." y cierra con "8. En todos aquellos que no estén expresamente exceptuados por la ley."
- La lectura del agente (la sucesión es un proceso liquidatorio, no declarativo, y el legislador solo nombró la rescisión de la partición) es razonable, pero ninguna norma leída excluye la sucesión de forma expresa, y el num. 8 es una cláusula abierta.
- URL: https://sidn.ramajudicial.gov.co/SIDN/NORMATIVA/TEXTOS_COMPLETOS/7_LEYES/LEYES%202022/Ley%202220%20de%202022.pdf

**Cambio propuesto**
- `rutas.csv`, R20, `verificar_con_abogada`: "Art. 69 Ley 2220: el num. 4 nombra solo la rescisión de la partición y el num. 8 es cláusula abierta. Falta que la abogada confirme si la conciliación es requisito para iniciar la sucesión (lectura del equipo: no, por ser proceso liquidatorio)".
- No cambiar `conciliacion_previa` hasta esa respuesta.

## 4. Líneas de ayuda (salud mental, 141, 155)

**Veredicto: CORREGIR la salud mental (106, no 192 op. 4). 141 y 155 confirmadas.**

- Salud mental: Minsalud, "Marque 106" y "Es gratuita, confidencial y funciona 24/7". La página no menciona el 192 opción 4. El directorio de salud mental de Minsalud (ago-2025) también nombra la Línea Nacional de Teleorientación en Salud Mental 106.
  - https://minsalud.gov.co/salud/publica/salud-mental/Paginas/linea-106.aspx
  - https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/VS/PP/ET/directorio-salud-mental-prevencion-suicidio-minsalud.pdf
- 141 ICBF: el ICBF la describe como "Línea gratuita nacional para protección, emergencia y orientación. Disponible las 24 horas". https://www.icbf.gov.co/canales
- 155: la Policía Nacional opera la línea de orientación a mujeres víctimas de violencia, gratuita y 24/7. Cancillería la describe como línea nacional gratuita 155, disponible 24/7. https://www.policia.gov.co/contenido/dia-internacional-no-violencia-contra-mujer-linea-155-orientacion-mujeres-victimas
- Fecha: las páginas de Minsalud y Policía no traen fecha visible. Se confirmó que existen y siguen publicadas el 12-dic-2026; no hay fuente oficial fechada en 2026.

**Cambio propuesto**
- `kit/justicia/casos_limite.csv`, L15, `respuesta_esperada`: "Línea 106 de salud mental (Minsalud, gratuita, 24/7) y 123; después R06 insolvencia".
- Buscar "192" en todo el kit (prompts, interfaz, plantillas) y cambiarlo por "Línea 106". En `rutas.csv` no aparece.
- 141 y 155: sin cambios. Si hay campo de fuente, usar las URL de arriba.

## 5. Cuota alimentaria con una de las partes en el exterior (L20)

**Veredicto: CORREGIR. El ICBF no es "autoridad central": es la institución intermediaria de la Convención de Nueva York de 1956, y el consulado sí es puerta.**

- Convención de Nueva York de 1956 (Ley 471 de 1998, Decreto 212 de 2000): el ICBF es la "institución intermediaria" y actúa por la Subdirección de Adopciones. https://www.icbf.gov.co/convencion-de-alimentos
- El Consejo de Estado (conflicto de competencias 2022-00275) describe el reparto: la autoridad remitente en Colombia es el Consejo Superior de la Judicatura. Cuando Colombia es el país demandante y el otro país no es parte de la Convención de Nueva York, se usa la Convención Interamericana de Montevideo de 1989. https://cancilleria.gov.co/sites/default/files/Normograma/docs/pdf/11001-03-06-000-2022-00275-00(c).pdf
- Consulado: el ICBF indica que si el niño vive en un país parte de la Convención de Nueva York, quien tiene la custodia puede acudir al Consulado de Colombia, y que para fijar la cuota se hace el trámite consular. Además, en Colombia se puede demandar, ejecutar o denunciar la inasistencia alimentaria. https://www.icbf.gov.co/que-debo-hacer-si-el-nino-nina-o-adolescente-que-necesita-alimentos-se-encuentra-fuera-del-pais-y-el
  - La página no abrió directamente; el contenido se tomó del extracto del buscador. Paso a paso consular no confirmado.

**Cambio propuesto**
- `casos_limite.csv`, L20, `respuesta_esperada`: "Consulado de Colombia en el país donde vive (trámite consular de alimentos) y el ICBF como institución intermediaria de la Convención de Nueva York de 1956; si el otro país no es parte, Convención Interamericana de Montevideo".
- L20, `por_que`: agregar "La autoridad que tramita depende del país: la vía es el consulado y el ICBF, no la comisaría del municipio".

## 6. Acoso laboral de servidores públicos y discriminación laboral (L37, R12)

**Veredicto: CORREGIR L37. El inspector de trabajo SÍ es puerta para cualquier víctima, servidores públicos incluidos (art. 9 num. 2). Lo que cambia para servidores públicos es quién revisa la falta disciplinaria.**

- Art. 9 num. 2: la víctima puede poner los hechos en conocimiento "del Inspector de Trabajo con competencia en el lugar de los hechos, de los Inspectores Municipales de Policía, de los Personeros Municipales o de la Defensoría del Pueblo". El num. 1 es el procedimiento interno (comité de convivencia) y el num. 3, el centro de conciliación.
- Art. 12: con empleador privado, el juez de trabajo. "Cuando la víctima del acoso laboral sea un servidor público, la competencia para conocer de la falta disciplinaria corresponde al Ministerio Público" (Procuraduría o personería) o a las salas disciplinarias.
- Art. 6: los servidores públicos son sujetos pasivos. Art. 11 num. 2: poder preferente del Ministerio Público.
- Discriminación laboral: es una de las modalidades de acoso del art. 2, así que entra por las mismas puertas del art. 9 (inspector de trabajo incluido). Texto literal del art. 2 no releído; la Ley 2365 de 2024 agregó un numeral al art. 9 (no leído).
- URL: https://sidn.ramajudicial.gov.co/SIDN/NORMATIVA/TEXTOS_COMPLETOS/7_LEYES/LEYES%202006/Ley%201010%20de%202006.pdf

**Cambio propuesto**
- `casos_limite.csv`, L37, `respuesta_esperada`: "Comité de convivencia laboral de la entidad; inspector de trabajo, personería o Defensoría (Ley 1010 art. 9 num. 2); la falta disciplinaria la revisa la Procuraduría o la personería (art. 12)".
- L37, `por_que`: "Para servidores públicos cambia quién revisa la falta disciplinaria (Ministerio Público), pero el inspector de trabajo sigue siendo una puerta (Ley 1010 art. 9 num. 2)".
- L37, `regla_de_producto`: sin cambio (preguntar si trabaja para el Estado sigue sirviendo para la parte disciplinaria).
- `rutas.csv`, R12, `remitir_a_persona_si`: donde mencione acoso laboral, agregar "Acoso o discriminación laboral: comité de convivencia, inspector de trabajo, personería o Defensoría (Ley 1010 art. 9); si es servidor público, la falta la revisa la Procuraduría o la personería (art. 12)".

## 7. Jurisdicción especial indígena (CP art. 246) en tierras entre comuneros (L22)

**Veredicto: CONFIRMADO con un dato nuevo que refuerza la ruta.**

- CP art. 246, citado en la C-463 de 2014: "Las autoridades de los pueblos indígenas podrán ejercer funciones jurisdiccionales dentro de su ámbito territorial".
- La C-463 de 2014 declaró INEXEQUIBLE el art. 11 de la Ley 89 de 1890, que mandaba los conflictos sobre uso de resguardos o linderos entre comuneros, o entre estos y el cabildo, al alcalde municipal. Con esa norma fuera, el alcalde ya no es la puerta para esos conflictos.
- Los choques de competencia entre la jurisdicción indígena y la ordinaria los dirime la judicatura (hoy la Corte Constitucional, por el Acto Legislativo 02 de 2015; antes el Consejo Superior de la Judicatura, como dice la T-002 de 2012). El cambio de 2015 no se verificó con fuente en esta ronda.
- URL: https://www.corteconstitucional.gov.co/relatoria/2014/C-463-14.htm

**Cambio propuesto**
- `casos_limite.csv`, L22, `respuesta_esperada`: "Autoridad tradicional o cabildo del resguardo (Constitución art. 246). No es el alcalde: la Corte retiró esa competencia (C-463 de 2014)".
- L22, `regla_de_producto`: agregar "Si una de las partes no es comunero o el predio está fuera del resguardo, remitir a una persona".

## 8. Rutas propuestas (`kit/justicia/rutas_propuestas.csv`)

### R23 · Servicios públicos (falla del servicio)
**Veredicto: CONFIRMADO el art. 137; art. 136 no leído literal.**
- Art. 137: la falla da derecho "a la resolución del contrato, o a su cumplimiento con las siguientes reparaciones". 137.1: si la falla dura 15 días continuos o más en un periodo, no se cobran cargos distintos del consumo; "El descuento en el cargo fijo opera de oficio". 137.3: indemnización mínima de un día de consumo por cada día de falla, salvo fuerza mayor. Art. 139: el mantenimiento con aviso no es falla.
- URL: https://sidn.ramajudicial.gov.co/SIDN/NORMATIVA/TEXTOS_COMPLETOS/7_LEYES/LEYES%201994/Ley%20142%20de%201994.pdf
- **Cambio**: `norma_base` → "Ley 142 de 1994 arts. 136 a 139 (falla del servicio: descuento de oficio si dura 15 días o más, art. 137.1) y 154 a 159 (reclamo, recursos y Superservicios)". `verificar_con_abogada` → "Leer el art. 136 literal". `conciliacion_previa` sigue "No".

### R25 · Comparendos de tránsito
**Veredicto: PARCIAL.**
- Fotodetección: Ley 1843 de 2017 art. 8, presentarse "dentro de los once (11) días hábiles siguientes a la entrega del comparendo". Art. 11 (art. 161 de la Ley 769): la acción caduca al año de los hechos, y los recursos no decididos en un año se entienden fallados a favor. https://sidn.ramajudicial.gov.co/SIDN/NORMATIVA/TEXTOS_COMPLETOS/7_LEYES/LEYES%202017/Ley%201843%20de%202017.pdf
- Prescripción: art. 159 de la Ley 769 (mod. Ley 1383 de 2010 art. 26), las sanciones "prescribirán en tres años contados a partir de la ocurrencia del hecho". https://sidn.ramajudicial.gov.co/SIDN/NORMATIVA/TEXTOS_COMPLETOS/7_LEYES/LEYES%202010/Ley%201383%20de%202010.pdf
- Comparendo presencial (art. 136): el texto vigente viene del Decreto Ley 019 de 2012 art. 205 (C-849 de 2012, fallo inhibitorio). Plazo literal NO confirmado: el texto de 2010 decía 5 días hábiles y ninguna fuente confirmó 11 días para el comparendo presencial.
- Exclusión de lo tributario en la conciliación: no verificada.
- **Cambio**: `verificar_con_abogada` → "Confirmar el plazo del art. 136 de la Ley 769 según el Decreto Ley 019 de 2012 art. 205 para el comparendo presencial. Confirmados: 11 días hábiles en fotodetección (Ley 1843 art. 8), caducidad de 1 año (art. 161) y prescripción de 3 años (art. 159)". En la ruta, decir "11 días hábiles" solo para fotomultas.

### R27 · Querella
**Veredicto: CONFIRMADO.**
- Ley 906 de 2004 art. 73: "La querella debe presentarse dentro de los seis (6) meses siguientes a la comisión del delito". Si hubo fuerza mayor o caso fortuito, se cuenta desde que desaparecen, con un máximo de 6 meses. No se encontró reforma posterior.
- URL: https://sidn.ramajudicial.gov.co/SIDN/NORMATIVA/TEXTOS_COMPLETOS/7_LEYES/LEYES%202004/Ley%20906%20de%202004.pdf
- **Cambio**: `verificar_con_abogada` → vacío. Texto de ruta: "La querella se presenta dentro de los 6 meses siguientes al hecho (Ley 906 art. 73)".

### R22 · Espacio público
**Veredicto: PARCIAL.**
- Ley 1801 art. 140: num. 4 "Ocupar el espacio público en violación de las normas vigentes" (Multa General tipo 1); num. 2, obras sin autorización; num. 3, dañar el mobiliario. La C-253 de 2019 retiró expresiones del num. 7. https://sidn.ramajudicial.gov.co/SIDN/NORMATIVA/TEXTOS_COMPLETOS/7_LEYES/LEYES%202016/Ley%201801%20de%202016.pdf
- No revisado: si las Leyes 2000 de 2019 y 2318 de 2023 tocan el art. 140, ni el art. 164 de la Ley 1437 (caducidad).
- **Cambio**: `verificar_con_abogada` → "Revisar si las Leyes 2000 de 2019 y 2318 de 2023 modifican el art. 140 de la Ley 1801; leer el art. 164 de la Ley 1437. Confirmado: art. 140 num. 4 (ocupación indebida)".

### R31 · Restitución de tierras
**Veredicto: PARCIAL (vigencia y periodo confirmados).**
- Ley 2078 de 2021 art. 2 (modifica el art. 208 de la Ley 1448): la ley "tendrá una vigencia hasta el 10 de junio de 2031". https://sidn.ramajudicial.gov.co/SIDN/NORMATIVA/TEXTOS_COMPLETOS/7_LEYES/LEYES%202021/Ley%202078%20de%202021.pdf
- Art. 75: tiene derecho quien fue despojado "entre el 1o de enero de 1991 y el término de vigencia de la Ley" (texto de fuente secundaria, consistente con la C-249 de 2017; texto oficial no abrió).
- Art. 76: la inscripción en el registro de tierras despojadas es "requisito de procedibilidad para iniciar la acción de restitución". Arts. 79 a 82: juez civil del circuito especializado; la Unidad de Restitución puede presentar la solicitud en nombre de la víctima.
- La Ley 2421 de 2024 cambió plazos del registro de víctimas (art. 155), no el de restitución. No se verificó si toca los arts. 72 a 76.
- **Cambio**: `norma_base` → "Ley 1448 de 2011 arts. 75, 76 y 79 a 82; vigencia hasta el 10-jun-2031 (Ley 2078 de 2021 art. 2)". `verificar_con_abogada` → "Confirmar si la Ley 2421 de 2024 modifica los arts. 72 a 76 de la Ley 1448". Texto de ruta: "La puerta es la Unidad de Restitución de Tierras: primero la inscripción del predio en el registro, que es requisito para ir al juez".

### R24, R28, R29
Sin revisar en esta ronda: se priorizaron R23, R25, R27, R22 y R31, como pedía el encargo.

---

## Lo que no se pudo confirmar

1. R20: si la sucesión exige conciliación previa (no hay excepción expresa; queda para la abogada).
2. R25: plazo vigente del art. 136 de la Ley 769 para el comparendo presencial (Decreto Ley 019 de 2012 art. 205); exclusión de lo tributario en la conciliación.
3. R23: texto literal del art. 136 de la Ley 142.
4. R22: art. 164 de la Ley 1437 y reformas al art. 140 de la Ley 1801.
5. R31: efecto de la Ley 2421 de 2024 en los arts. 72 a 76; texto oficial del art. 75 (tomado de fuente secundaria).
6. Alimentos en el exterior: paso a paso del trámite consular (la página del ICBF no abrió; se usó el extracto del buscador).
7. Líneas 106, 141 y 155: las páginas oficiales están vigentes pero sin fecha visible de 2025-2026.
8. Ley 1010: texto literal del art. 2 (discriminación) y numeral agregado por la Ley 2365 de 2024.
9. JEI: que los conflictos de competencia los dirime hoy la Corte Constitucional (Acto Legislativo 02 de 2015).
10. R24, R28 y R29 no se revisaron.

Croma: 16 de 25 llamadas.
