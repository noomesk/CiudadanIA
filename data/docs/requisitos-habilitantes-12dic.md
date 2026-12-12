# Requisitos habilitantes por submateria (12-dic-2026)

Reto "¿A qué puerta toco?" (MinJusticia). Objetivo: que la persona llegue a la puerta correcta con el paso previo hecho, los papeles completos y el plazo vivo, para que no le inadmitan o le devuelvan el trámite.

Criterio fijo: la herramienta orienta a la vía; no es asesoría legal y no califica nada como legal o ilegal.

## 1. Punto de partida: el documento de Ariel

`investigacion/ariel-requisitos-procedibilidad.pdf` (18 páginas). Es un buen mapa general por rama y trae 14 requisitos transversales, pero:

- **Numeración errada en casi todas las notas al pie.**
  - Ley 2220 de 2022: cita los arts. 11, 40, 41, 42, 54, 55, 56 y 64, que tratan de otros temas. Los correctos son los arts. 67 a 71 (conciliación como requisito en lo civil y de familia), 92 a 96 (Procuraduría) y 56 y 60 (suspensión y 3 meses).
  - Ley 906: cita los arts. 30 a 35 y 215. Los correctos son los arts. 69 a 74 y 522.
- **Norma derogada en lo laboral.** Cita el Código Procesal del Trabajo de 1948, que la Ley 2452 de 2025 derogó y reemplazó; la nueva ley rige desde el 2-abr-2026.
- **Sentencia mal atribuida.** Atribuye a la C-1292 la excepción de violencia intrafamiliar, que viene de la C-1195 de 2001; la base vigente es la Ley 1257 de 2008 art. 8 lit. k.
- **Ramas y asuntos que faltan:**
  - policía y convivencia, propiedad horizontal, víctimas, UNP, desaparición, servicios públicos, habeas data y telecomunicaciones;
  - el registro previo en restitución de tierras, el RESO y el retracto;
  - la Ley 2213 (canal digital y copia al demandado), el amparo de pobreza y los plazos de caducidad en lo administrativo.

Las 82 correcciones a Ariel están en `kit/justicia/requisitos/correcciones_ariel_{A,B,C}.csv`, cada una con su fuente.

## 2. Qué se construyó

Para las 71 submaterias hay una ficha "Antes de ir" con 10 campos:

- requisito previo, constancia que lo prueba y documentos para llevar;
- plazo y causas por las que lo devuelven;
- si se necesita abogado y excepciones;
- norma y fuente.

Además hay 8 requisitos transversales que revisa cualquier autoridad:

1. Autoridad correcta.
2. Paso previo cumplido.
3. Plazo vivo.
4. Quién reclama y contra quién.
5. Qué pide.
6. Hechos y pruebas.
7. Canal digital y copia.
8. Abogado o no.

Redacción: tres agentes, uno por grupo de ramas, cada uno con el texto vigente de cada artículo leído en Croma (SIDN, Función Pública y Corte Constitucional).

## 3. Capa de validación antes de publicar

**Capa 1: verificador independiente por grupo.** Es otro agente que no redactó nada. Recibió solo los archivos y el encargo de tumbar cada fila. Revisó:

- si el requisito existe y es obligatorio;
- cifras y plazos;
- riesgo de que la persona pierda su derecho;
- lenguaje;
- coherencia con la taxonomía.

| Grupo | Ramas | Filas | Ok | Corregidas | Retiradas | Hallazgos graves |
|---|---|---|---|---|---|---|
| A | Familia, civil, policía, privados de la libertad | 25 | 2 | 22 | 1 | 9 |
| B | Laboral, seguridad social, administrativo, servicios públicos, constitucional | 25 | 5 | 18 | 2 | 5 |
| C | Penal, consumo, víctimas, agrario, ambiental | 21 | 2 | 19 | 0 | 8 |
| Total | | 71 | 9 | 59 | 3 | 22 |

Errores graves que se corrigieron:

- **Plazos que faltaban o estaban mal:**
  - sociedad patrimonial: 1 año;
  - impugnación de paternidad: 140 días;
  - divorcio: se puede pedir en cualquier momento;
  - impugnación de actas de propiedad horizontal: 2 meses, contados desde la reunión para no arriesgarse;
  - reparación directa: 2 años desde el día siguiente al hecho.
- **Comparendos:** la cifra estaba mal. Se paga el 50 % dentro de 5 días o el 75 % dentro de 20 días, en los dos casos con el curso.
- **Juntas de calificación:** se decía que la entidad enviaba el caso a la junta por su cuenta. Ahora: presentar la inconformidad por escrito dentro de los 10 días.
- **Violencia intrafamiliar:** la víctima puede ir directo al juez sin conciliar. Faltaba en cuota de alimentos, custodia y sociedad patrimonial.
- **Violencia sexual:** la salud va primero. La atención es urgente y gratuita sin importar el tiempo pasado ni si hay denuncia. No pasa por querella ni conciliación.
- **Suplantación y fraude bancario:** si hubo engaño puede ser estafa querellable, con plazo de 6 meses. Antes decía "sin plazo".
- **Víctimas:**
  - la ventana para declarar tarde ya venció;
  - la ayuda humanitaria inmediata y la urgencia en salud no exigen estar en el registro.

Retiradas: PNT01 (peticiones de personas privadas de la libertad), ADM04 (migración) y ADM05 (queja disciplinaria). No hubo base suficiente. Quedan con "Confirmar con la autoridad o con un consultorio jurídico antes de ir."

Confirmado en Croma: la Ley 2452 de 2025 es el nuevo código procesal del trabajo, vigente desde el 2-abr-2026. Su art. 11 dice que la reclamación administrativa "en ningún caso" es requisito para demandar.

**Capa 2: revisión automática** (`kit/justicia/requisitos/revisar_requisitos.py`). Revisa:

- que estén las 71 filas, sin duplicados ni campos vacíos;
- que no haya palabras que califiquen conductas ("ilegal", "culpable", "vas a ganar");
- que no haya comillas curvas;
- que la conciliación de la ficha coincida con la de la taxonomía.

Además, 28 campos tenían frases internas ("no confirmado", "no leído en Croma", "SMMLV"). Se pasaron a lenguaje ciudadano: "confírmalo con la entidad o con un consultorio jurídico", "salarios mínimos".

Resultado final: 0 errores. Quedan 4 avisos esperados: las 3 retiradas y un falso positivo en FAM07, donde el texto está bien.

## 4. Correcciones que se aplicaron a la taxonomía

Las fichas validadas mostraron 19 errores de conciliación, paso previo o nota en la propia taxonomía. Se corrigieron en `construir_taxonomia.py` (bloque `CORR`):

- **Restitución de inmueble arrendado (CIV01):** no exige conciliar. Antes decía "requisito".
- **Divorcio sin acuerdo (FAM04), declarativos sobre inmuebles (CIV06) e impugnación de actas (CIV07):** la conciliación sí es requisito. Antes decía "opcional".
- **Paternidad (FAM07):** la filiación no se concilia; los alimentos sí.
- **Cuota de alimentos y custodia (FAM01 y FAM02):**
  - primera puerta: defensoría de familia o centro de conciliación;
  - la comisaría, solo donde no hay defensor;
  - excepción por violencia intrafamiliar.
- **Hurto, estafa, lesiones leves y culposas, injuria (PEN01, 02, 04 y 07):** la conciliación es obligatoria y no ir se toma como desistimiento. Plazo de querella: 6 meses.
- **Delitos informáticos y suplantación (PEN05):** "depende".
- **Entidad que no responde (ADM01):** si se demanda ante el juez administrativo, conciliar en la Procuraduría es requisito.
- **Accidente de trabajo y calificación de invalidez (LAB04 y SSO05):** paso previo de inconformidad escrita dentro de 10 días.
- **Incapacidades (SSO04):** la Supersalud no decide como juez el pago.
- **Daño ambiental (AMB01):** solicitud previa de 15 días para la acción popular.
- **Servidumbres (AGR03):** sin conciliación en la inspección; con conciliación ante el juez.

Después de corregir, la prueba de acierto con los 120 casos sigue igual:

| Medida | Acierto |
|---|---|
| Rama | 97,5 % |
| Submateria | 89,2 % |
| Puerta | 87,5 % |
| Puerta aceptable | 100 % |

## 5. Qué queda para Sharon

- Las 3 fichas retiradas: PNT01, ADM04 y ADM05.
- Las 29 fichas en "parcial". Les falta una norma secundaria, por ejemplo:
  - plazo de la CRC para facturas de telecomunicaciones;
  - reglas del Sisbén y de los programas de subsidios;
  - Ley 1952 sobre quejas disciplinarias;
  - Ley 1620 sobre convivencia escolar;
  - Código Civil sobre servidumbres.
- PEN07: el cobro del SOAT es un trámite aparte, que no se leyó en la fuente.

## 6. Dónde está cada cosa

- `kit/justicia/requisitos/requisitos_{A,B,C}_validado.csv`: fichas finales, que son las que usa la taxonomía.
- `kit/justicia/requisitos/validacion_{A,B,C}.csv`: 160 hallazgos de la capa 1, con su fuente.
- `kit/justicia/requisitos/revision_automatica.csv`: resultado de la capa 2.
- `kit/justicia/requisitos/requisitos_{A,B,C}.csv`: borradores antes de validar.
- `kit/justicia/json/taxonomia.json`: cada submateria trae `req_*` y hay dos claves nuevas, `requisitos_transversales` y `requisitos_criterio`.
- Página: pestaña "Antes de ir: requisitos" y caja amarilla en cada tarjeta. https://claude.ai/artifact/N9Wh1zRYvuAW9VQHyE8qsg
