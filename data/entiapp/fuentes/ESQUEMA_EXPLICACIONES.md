# Textos para el ciudadano: "Tu situación" y "Por qué / Para qué" de cada puerta (ENTIAPP)

Lo que lee la persona antes y durante sus puertas. Sencillo, breve, intuitivo, y con la norma que lo respalda. No es asesoría legal: explica la vía.

## REGLA PRINCIPAL (Kevin, 12-dic): explicación conceptual e imparcial

La explicación de la situación NO califica la existencia de los hechos, su legalidad, su gravedad ni ninguna otra categoría que pueda llevar a una interpretación que se extralimite. Es una explicación imparcial y conceptual que parte de la conceptualización jurídica: nombra la figura en la que los hechos que cuenta la persona se PUEDEN enmarcar y explica en qué consiste esa figura según la norma.
- Ejemplo: la persona dice que su pareja le pega. La app dice: "Los actos violentos que describes se pueden enmarcar en lo que la ley llama violencia intrafamiliar." Nunca: "Lo que te pasa es violencia", "tu pareja cometió un delito", "es grave".
- titulo: "Lo que cuentas se puede enmarcar en [figura jurídica]" o "Lo que cuentas se relaciona con [figura]". Máximo 14 palabras. Nada de "te deben", "te están", "lo que te hicieron", "tienes razón".
- texto: qué es esa figura según la norma y qué prevé la ley (qué autoridad conoce, qué se puede pedir), en condicional o en impersonal ("la ley prevé", "se puede pedir"). Sin afirmar que los hechos ocurrieron ni que cumplen los requisitos.
- lo_que_puedes_lograr: lo que la norma permite solicitar ("solicitar una medida de protección"), nunca resultados prometidos.
- En puertas: por_que_aqui describe la función legal de la entidad ("la ley le asigna a la comisaría dictar medidas de protección"); para_que describe lo que se puede solicitar allí. Sin juicios sobre la otra parte.
- Prohibido además: "grave", "gravísimo", "ilegal", "legal", "abuso", "culpa", "inocente", "tienes derecho a que te paguen" (sí: "la ley prevé el pago de..."), "seguro", "vas a ganar".

## explicaciones_<bloque>.csv (UTF-8, comas), una fila por situación

id_situacion, titulo, texto, lo_que_puedes_lograr, norma, norma_fuente, norma_verificada

- titulo: una frase de máximo 12 palabras que nombra lo que le pasa en palabras de la calle. Ej.: "Se pueden divorciar en notaría." / "Lo que te pasa es violencia en la familia."
- texto: 1 o 2 frases (máximo 40 palabras) con el derecho que tiene o cómo funciona, sin jerga. Si hay que conciliar o no, dilo aquí en simple.
- lo_que_puedes_lograr: empieza en minúscula y completa "Lo que puedes lograr: ...". Máximo 15 palabras.
- norma: ley o decreto y artículos concretos ("Ley 1801 de 2016 arts. 77 y 80"). Toma solo normas que ya están en la tabla de situaciones (columna norma) o en la taxonomía. No inventes artículos.
- norma_fuente: el id de Croma o Función Pública que ya trae la tabla.
- norma_verificada: si = la tabla dice que se leyó (id de Croma o Función Pública sin "verificar"); no = en otro caso. Puedes leer la norma con las herramientas de Croma si están en tu entorno (prefijo mcp__fdd86365-da63-470a-a9c6-bf35136f0d47__: sidn_norm, funcion_publica_norm) para pasarla a "si"; nunca marques "si" sin haberla leído alguien.

## puertas_<bloque>.csv, una fila por paso de la ruta (columna pasos de la tabla)

id_situacion, orden, puerta, nombre_para_ciudadano, que_haces, por_que_aqui, para_que, norma, norma_fuente, norma_verificada

- orden y puerta: los de la columna pasos (si hay pasos alternativos con el mismo número, repite el orden).
- nombre_para_ciudadano: como lo dice la gente ("Comisaría de familia", "Tu EPS").
- que_haces: verbo + objeto, máximo 10 palabras ("Pide una medida de protección").
- por_que_aqui: por qué esa entidad y no otra, máximo 18 palabras ("es la autoridad que puede ordenar que se aleje de ti").
- para_que: qué consigue la persona, máximo 15 palabras.
- norma / norma_fuente / norma_verificada: igual que arriba, la que respalda esa puerta.

Reglas: español, comillas dobles rectas ("). Tutea. Nunca califiques conductas ni personas (prohibido "delito", "ilegal", "estafa", "culpable", "víctima de un delito"; sí "lo que pasó", "lo que hizo"). Nada de "debe" impositivo: "puedes". Sin plazos que la tabla no tenga. Valida con un script: columnas, largos máximos, norma_verificada válida, sin comillas curvas, sin palabras prohibidas, que toda situación del bloque tenga explicación y que cada paso de la tabla tenga fila.
