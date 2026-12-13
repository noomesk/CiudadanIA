"""Taxonomía de ENTIAPP: filtro 1 = rama del derecho, filtro 2 = submateria, salida = entidades.

Sale de las rutas verificadas (rutas.csv), las propuestas (rutas_propuestas.csv) y las categorías
oficiales de LegalApp (MinJusticia). Criterio: orientar a la vía, nunca calificar legal o ilegal.

Escribe: taxonomia_ramas.csv, taxonomia_submaterias.csv, enfoques_diferenciales.csv,
reglas_desempate.csv y json/taxonomia.json.
"""
import csv, json, collections, os

AQUI = os.path.dirname(os.path.abspath(__file__))

# Entidades: las 20 de la matriz (con dirección en el directorio) + otras con canal nacional.
ENT = {
    "COM": ("Comisaría de familia", "directorio"), "ICBF": ("Defensoría de familia (ICBF)", "directorio"),
    "INS": ("Inspección de policía", "directorio"), "PER": ("Personería", "directorio"),
    "CJ": ("Casa de justicia o centro de convivencia", "directorio"), "CC": ("Centro de conciliación", "directorio"),
    "CEQ": ("Conciliador en equidad", "directorio"), "CJU": ("Consultorio jurídico", "directorio"),
    "NOT": ("Notaría", "directorio"), "JFA": ("Juzgado de familia (o municipal donde no hay)", "directorio"),
    "JCM": ("Juzgado civil o promiscuo municipal", "directorio"), "JLA": ("Juzgado laboral", "directorio"),
    "ITR": ("Inspección de trabajo (MinTrabajo)", "directorio"), "FIS": ("Fiscalía", "directorio"),
    "DEF": ("Defensoría del Pueblo", "directorio"), "PRO": ("Procuraduría", "directorio"),
    "SIC": ("Superintendencia de Industria y Comercio", "directorio"),
    "SFC": ("Superfinanciera y defensor del consumidor financiero", "directorio"),
    "SSP": ("Superintendencia de Servicios Públicos", "directorio"), "SNS": ("Superintendencia de Salud", "directorio"),
    # Sin dirección propia en el directorio: se da el canal nacional o la alcaldía.
    "POL": ("Policía Nacional (Línea 123, CAI, CAI Virtual)", "canal nacional"),
    "ALC": ("Alcaldía (secretaría que corresponda)", "alcaldía del directorio"),
    "TTO": ("Secretaría u organismo de tránsito", "alcaldía del directorio"),
    "SIS": ("Oficina del Sisbén", "alcaldía del directorio"),
    "SSM": ("Secretaría de salud", "alcaldía del directorio"),
    "REG": ("Registraduría", "canal nacional"),
    "UV": ("Unidad para las Víctimas", "canal nacional"),
    "URT": ("Unidad de Restitución de Tierras", "canal nacional"),
    "ANT": ("Agencia Nacional de Tierras", "canal nacional"),
    "UBPD": ("Unidad de Búsqueda de Personas dadas por Desaparecidas", "canal nacional"),
    "UNP": ("Unidad Nacional de Protección", "canal nacional"),
    "JCI": ("Junta de calificación de invalidez", "canal nacional"),
    "MIG": ("Migración Colombia", "canal nacional"),
    "CAR": ("Corporación autónoma regional o autoridad ambiental", "canal nacional"),
    "AUT": ("Autoridad étnica (cabildo, consejo comunitario)", "en el territorio"),
    "JAD": ("Juzgado administrativo", "canal nacional"),
    "JEP": ("Juzgado de ejecución de penas", "canal nacional"),
    "CCV": ("Comité de convivencia (empresa o conjunto)", "en el lugar"),
    "SED": ("Secretaría de educación", "alcaldía del directorio"),
    "COLP": ("Colpensiones o fondo privado de pensiones", "canal nacional"),
}

# ---------------------------------------------------------------- Filtro 1: ramas
# id, nombre, qué cubre, qué NO cubre (va a otra rama), palabras clave, categorías LegalApp, categorías DANE
RAMAS = [
    ("FAM", "Familia", "Cuota de los hijos, custodia y visitas, violencia en la familia, separación, unión libre, herencias, paternidad, niños en riesgo, personas mayores y apoyos para personas con discapacidad.",
     "Deudas entre familiares que no son de alimentos (CIV). Arriendo entre familiares (CIV).",
     "hijos; niños; cuota; alimentos; papá; mamá; pareja; esposo; esposa; separarnos; divorcio; unión libre; herencia; murió; custodia; visitas; me pega; paternidad; ADN; abuelo; abandonado",
     "Familia", "Familiares"),
    ("LAB", "Laboral", "Despido, liquidación, sueldo, contrato, afiliación del trabajador, acoso en el trabajo, accidente o enfermedad de trabajo y estabilidad reforzada (embarazo, salud, sindicato).",
     "La EPS que niega un servicio (SSO). La pensión ya causada (SSO). Contratos de obra entre particulares sin subordinación (CIV).",
     "trabajo; jefe; patrón; empresa; me echaron; despido; liquidación; sueldo; salario; prima; vacaciones; horas extra; contrato; acoso laboral; ARL; accidente de trabajo; embarazada y me echaron",
     "Laboral", "Trabajo o empleo"),
    ("SSO", "Salud y seguridad social", "Servicios de salud negados o demorados, afiliación y Sisbén, pensiones, incapacidades y calificación de invalidez.",
     "Despido o sueldo (LAB). Mala atención como posible delito (PEN).",
     "EPS; medicamento; cita; cirugía; autorización; Sisbén; afiliación; pensión; Colpensiones; fondo de pensiones; incapacidad; invalidez; calificación",
     "Laboral (Pensión); Constitucional", "Salud, pensión y riesgos laborales"),
    ("CIV", "Civil", "Arriendo, deudas entre personas, insolvencia, contratos y servicios entre particulares, daños causados por otro, propiedad de inmuebles y propiedad horizontal.",
     "Compras a un comerciante (COM). Vecino que perturba la posesión o hace ruido (POL). Tierra rural o despojo (AGR).",
     "arriendo; arrendador; inquilino; depósito; me deben; préstamo; pagaré; letra; no puedo pagar; deudas; contrato; obra mal hecha; daños; humedad; escritura; lote; conjunto; administración; cuota de administración",
     "Civil", "Vivienda y vecinos; Deudas y dinero"),
    ("COM", "Consumidor y comercial", "Garantías y compras, bancos, créditos y seguros, celular e internet, datos personales y centrales de riesgo, fraude en cuenta o tarjeta, conflictos de un negocio propio.",
     "Compra a otro particular que no es comerciante (CIV). Servicios de agua, luz o gas (SPD).",
     "garantía; compré; tienda; producto; devolución; retracto; banco; crédito; tarjeta; seguro; cobro; celular; internet; operador; Datacrédito; reporte; mis datos; compra que no hice; socio; cheque",
     "Comercial", "Consumo de un producto, bien o servicio"),
    ("PEN", "Penal", "Hechos que la persona quiere denunciar: robo, estafa, amenazas, lesiones, violencia sexual, injuria o calumnia, delitos informáticos, choques con heridos, y también cuando la persona es la investigada.",
     "Violencia dentro de la familia: primero la comisaría y en paralelo la denuncia (FAM). La herramienta no dice si algo es delito: lo evalúa la Fiscalía.",
     "me robaron; atraco; estafa; me amenazaron; me golpeó un desconocido; denuncia; abuso; violación; hackearon; calumnia; me están difamando; me capturaron; me citó la Fiscalía; choque con heridos",
     "Penal", "Afectaciones derivadas de delitos"),
    ("POL", "Policivo y convivencia", "Ruido, mascotas, basuras, riñas, perturbación de la posesión, espacio público, construcciones del vecino y animales.",
     "Daños materiales que se cobran en plata (CIV). Amenazas o lesiones (PEN).",
     "vecino; ruido; música; perro; mascotas; basura; fiesta; cerca; me tapó el paso; se metió en mi lote; andén; invadieron; obra; construcción; pelea; riña; maltrato animal",
     "Policivo", "Vivienda y vecinos; Propiedad, uso y tenencia de la tierra"),
    ("ADM", "Administrativo (relación con el Estado)", "Entidades que no responden, comparendos, multas e impuestos, identidad y registro civil, migrantes, quejas contra servidores públicos, daños causados por el Estado y programas sociales.",
     "Salud (SSO), servicios públicos domiciliarios (SPD) y víctimas (VIC) tienen su propia rama.",
     "alcaldía; entidad; no me responden; derecho de petición; comparendo; fotomulta; multa; impuesto; predial; cédula; registro civil; papeles; PPT; migrante; funcionario; servidor público; subsidio; Renta Ciudadana",
     "Administrativo; Tributario; Disciplinario", "Relación con el Estado"),
    ("SPD", "Servicios públicos domiciliarios", "Facturas de agua, luz, gas o aseo, cortes y fallas del servicio, conexión y estrato.",
     "Celular, internet y televisión (COM).",
     "factura; recibo; agua; luz; energía; gas; aseo; acueducto; me cortaron; reconexión; estrato; medidor",
     "Administrativo; Comercial (consumidor)", "Prestación de un servicio público domiciliario"),
    ("CON", "Constitucional y derechos", "Discriminación, derechos fundamentales en riesgo inmediato (tutela) y derechos colectivos del barrio.",
     "Si hay una vía propia más rápida (EPS, Superintendencia), se da esa y la tutela queda como respaldo.",
     "discriminación; racismo; me discriminaron; orientación sexual; discapacidad; tutela; derecho fundamental; urgente; vida; acción popular; derechos colectivos",
     "Constitucional; Enfoque Diferencial", "Trato discriminatorio"),
    ("VIC", "Víctimas del conflicto armado", "Registro como víctima, ayuda y reparación, desaparición y amenazas a líderes.",
     "Despojo de tierras (AGR).",
     "conflicto armado; desplazado; desplazamiento; víctima; grupo armado; guerrilla; paramilitares; RUV; reparación; desaparecido; líder social amenazado",
     "Enfoque Diferencial (Víctimas)", "Conflicto armado u orden público"),
    ("AGR", "Agrario y tierras", "Despojo y restitución de tierras, títulos de predios rurales y baldíos, linderos y servidumbres rurales.",
     "Lote urbano (CIV o POL).",
     "finca; vereda; predio rural; baldío; título; me quitaron la tierra; restitución; lindero; servidumbre; camino; agua de la finca",
     "Agrario", "Propiedad, uso y tenencia de la tierra"),
    ("AMB", "Ambiental", "Contaminación, tala, quemas, rellenos o minería en el entorno.",
     "Ruido del vecino (POL). Basuras del vecino (POL).",
     "contaminación; tala; árboles; quema; río; humedal; minería; relleno; olores de fábrica; vertimiento",
     "Ambiental", "Entorno y espacio público"),
    ("PNT", "Personas privadas de la libertad", "Derechos de la persona presa o detenida y de su familia.",
     "La defensa en el proceso penal (PEN07).",
     "cárcel; preso; INPEC; detenido; condena; libertad condicional; visita en la cárcel",
     "Penitenciario", "Afectaciones derivadas de delitos"),
]

# ---------------------------------------------------------------- Filtro 2: submaterias
# Campos: id, rama, nombre, ejemplos (palabras de la gente), ruta, paso_previo, primera, otras, juez,
#         conciliacion, nota_conciliacion, norma, remitir_si, estado
# estado: verificada (ruta en rutas.csv) | propuesta (rutas_propuestas.csv) | nueva (por verificar con la abogada)
S = []
def sub(*a): S.append(a)

# FAMILIA
sub("FAM01","FAM","Cuota de alimentos","El papá no paga la cuota; quiero que le suban la cuota; fijar cuota","R01","",
    "COM ICBF","CC CEQ CJU CJ FIS","JFA","requisito","Conciliar antes de demandar. Si hay incumplimiento, la persona puede además poner la denuncia; la Fiscalía la evalúa.",
    "Ley 1098 de 2006 arts. 24 y 111; Ley 2220 de 2022 art. 69","Hay violencia: va primero FAM03.","verificada")
sub("FAM02","FAM","Custodia y visitas","No me dejan ver a mis hijos; quién se queda con los niños","R02","",
    "COM ICBF","CC CEQ CJU CJ","JFA","requisito","Conciliar antes de demandar, salvo violencia.",
    "Ley 1098 de 2006; Ley 2220 de 2022 art. 69","Hay violencia o el niño está en riesgo.","verificada")
sub("FAM03","FAM","Violencia en la familia","Mi pareja me pega, me amenaza o me humilla; un familiar me maltrata","R03","Línea 155 (mujeres), 141 (niños), 123 (urgencia)",
    "COM FIS","POL CJ PER DEF CJU","JFA","no se concilia","No se ofrece conciliación sobre la violencia. La comisaría da la medida de protección.",
    "Ley 294 de 1996; Ley 1257 de 2008; Ley 1542 de 2012; Ley 2126 de 2021","Siempre: riesgo para la vida va a 123 primero.","verificada")
sub("FAM04","FAM","Separación y divorcio","Nos queremos separar o divorciar; repartir lo del matrimonio","R19","",
    "NOT","CC CJU CJ","JFA","opcional","De mutuo acuerdo: notaría. Sin acuerdo: se puede conciliar alimentos, custodia y bienes antes del juez.",
    "Ley 25 de 1992; Ley 1564 de 2012 art. 22 num. 1","Hay violencia (FAM03) o hijos sin acuerdo (FAM01, FAM02).","verificada")
sub("FAM05","FAM","Unión marital de hecho","Vivimos juntos años y nos separamos; quiero que reconozcan la unión libre; repartir lo que compramos","nueva","",
    "NOT CC","CJU CEQ CJ","JFA","requisito","Declarar o terminar la unión y repartir bienes: notaría o conciliación si hay acuerdo; si no, el juez.",
    "Ley 54 de 1990; Ley 979 de 2005; Ley 2220 de 2022 art. 69","Pasaron más de 1 año desde la separación (plazo para pedir los bienes).","nueva")
sub("FAM06","FAM","Herencias y sucesiones","Murió mi papá y hay que repartir; los hermanos no se ponen de acuerdo con la casa","R20","",
    "NOT","CC CJU","JFA JCM","opcional","Con acuerdo de todos: notaría. Sin acuerdo: juez de familia (mayor cuantía) o juez municipal (menor y mínima cuantía).",
    "Decreto 902 de 1988 (compilado en el Decreto 1069 de 2015); Ley 1564 de 2012 arts. 17 num. 2, 18 num. 4, 22 num. 9 y 487","Hay menores herederos o deudas grandes.","verificada")
sub("FAM07","FAM","Paternidad y filiación","El papá no quiere reconocer al niño; prueba de ADN; no es mi hijo","nueva","",
    "ICBF","NOT REG CJU COM","JFA","opcional","El defensor de familia puede citar al presunto padre para reconocimiento voluntario; si no, se demanda y el ICBF puede presentar la demanda.",
    "Ley 75 de 1968; Ley 721 de 2001; Ley 1098 de 2006","Impugnar una paternidad ya registrada: remitir a consultorio jurídico.","nueva")
sub("FAM08","FAM","Niños en riesgo","Un niño está abandonado; le pegan a un niño del barrio; un niño trabaja en la calle","nueva","Línea 141 del ICBF",
    "ICBF","COM POL PER FIS","JFA","no se concilia","El defensor de familia abre el proceso de restablecimiento de derechos.",
    "Ley 1098 de 2006 arts. 50 a 52 y 96","Siempre que haya riesgo para el niño.","nueva")
sub("FAM09","FAM","Persona mayor en abandono o maltrato","Mi mamá mayor está abandonada; los hijos no responden por el abuelo","R28","",
    "COM","PER CJ CC ICBF ALC","JFA","opcional","Alimentos para la persona mayor: se pueden conciliar. Maltrato: medida de protección, no se concilia.",
    "Ley 1850 de 2017; Ley 1251 de 2008","Riesgo para la vida o la salud.","propuesta")
sub("FAM10","FAM","Apoyos para persona con discapacidad","Mi hijo con discapacidad cumplió 18 y necesita ayuda para firmar; interdicción","nueva","",
    "NOT CC","CJU PER DEF","JFA","no aplica","Acuerdo de apoyos ante notaría o centro de conciliación; si no se puede, adjudicación judicial de apoyos.",
    "Ley 1996 de 2019","La persona no puede expresar su voluntad de ninguna forma.","nueva")

# LABORAL
sub("LAB01","LAB","Despido, liquidación y sueldo","Me echaron y no me pagaron la liquidación; no me pagan el sueldo; prima y vacaciones","R12","Pedir por escrito al empleador",
    "ITR","CC CJU CJ","JLA","opcional","La conciliación ante el inspector es gratuita; no es requisito para demandar.",
    "Código Sustantivo del Trabajo; Ley 2220 de 2022","Pasaron cerca de 3 años desde el hecho (prescripción).","verificada")
sub("LAB02","LAB","Acoso laboral","Mi jefe me humilla; me cargan de trabajo para que renuncie","R12","Queja al comité de convivencia laboral",
    "CCV ITR","PER DEF CJU","JLA","opcional","Primero el comité de convivencia de la empresa; el inspector de trabajo puede tomar medidas preventivas.",
    "Ley 1010 de 2006 arts. 9 y 12","Hay agresión física o sexual (PEN03).","verificada")
sub("LAB03","LAB","Contrato y afiliación del trabajador","Trabajo sin contrato; no me afilian a salud ni pensión; no me pagan horas extra","R12","",
    "ITR","CC CJU CJ","JLA","opcional","Igual que LAB01.","Código Sustantivo del Trabajo; Ley 100 de 1993","","verificada")
sub("LAB04","LAB","Accidente o enfermedad de trabajo","Me accidenté trabajando; la ARL no me responde; enfermedad por el trabajo","nueva","Reclamo escrito a la ARL",
    "ITR","JCI SFC CJU PER","JLA","opcional","La calificación de origen la hace la ARL o EPS y se apela ante la junta de calificación.",
    "Ley 1562 de 2012; Decreto 1072 de 2015","Incapacidad larga o pérdida de capacidad.","nueva")
sub("LAB05","LAB","Estabilidad reforzada","Me echaron estando embarazada; me echaron por estar enfermo; por estar en el sindicato","nueva","",
    "ITR","JCM PER DEF CJU","JLA","opcional","Si la situación es urgente se puede pedir tutela; el juez municipal la recibe.",
    "Código Sustantivo del Trabajo arts. 239 a 241; Ley 361 de 1997 art. 26; Decreto 2591 de 1991","Siempre conviene asesoría: remitir a consultorio jurídico.","nueva")

# SALUD Y SEGURIDAD SOCIAL
sub("SSO01","SSO","Servicios de salud negados o demorados","La EPS no me autoriza un medicamento, una cita o una cirugía","R11","Petición escrita a la EPS",
    "SNS","JCM PER DEF CJU SSM","JCM","no aplica","La Supersalud tiene función jurisdiccional; si hay urgencia, tutela.",
    "Ley 1751 de 2015; Ley 1122 de 2007 art. 41 (modificado por la Ley 1949 de 2019 art. 6); Decreto 2591 de 1991","Riesgo para la vida: tutela de inmediato.","verificada")
sub("SSO02","SSO","Afiliación y Sisbén","No tengo EPS; me desafiliaron; me sacaron del Sisbén o el puntaje está mal","R29","",
    "SIS SSM","PER SNS DEF","JCM","no aplica","","Ley 100 de 1993; Ley 1438 de 2011","","propuesta")
sub("SSO03","SSO","Pensión","Me negaron la pensión; Colpensiones no responde; pensión de sobreviviente","nueva","Petición escrita al fondo o a Colpensiones",
    "SFC","PER DEF CJU","JLA","opcional","Fondos privados: defensor del consumidor financiero y Superfinanciera. Colpensiones: petición y luego juez.",
    "Ley 100 de 1993; Ley 1755 de 2015","Siempre conviene asesoría: remitir a consultorio jurídico.","nueva")
sub("SSO04","SSO","Incapacidades","No me pagan las incapacidades","nueva","Reclamo a la EPS (o a la ARL si es de origen laboral)",
    "SNS","ITR PER CJU","JLA","no aplica","","Ley 100 de 1993; Decreto 1427 de 2022","","nueva")
sub("SSO05","SSO","Calificación de invalidez","No estoy de acuerdo con mi porcentaje de pérdida de capacidad","nueva","",
    "JCI","PER CJU","JLA","no aplica","La primera calificación la hace la EPS, ARL o fondo; se apela ante la junta regional y luego la nacional.",
    "Decreto 1072 de 2015, Libro 2, Parte 2, Título 5, Capítulo 1 (arts. 2.2.5.1.1 y ss.)","Hay plazos cortos para apelar: remitir a consultorio jurídico.","nueva")

# CIVIL
sub("CIV01","CIV","Arriendo","El arrendador no me devuelve el depósito; el inquilino no paga; me quieren sacar de la casa","R04","",
    "CC CEQ CJU","CJ INS NOT","JCM","requisito","Conciliar antes de demandar la restitución o el pago.",
    "Ley 820 de 2003; Ley 1564 de 2012 art. 384; Ley 2220 de 2022","Desalojo con fecha ya fijada.","verificada")
sub("CIV02","CIV","Me deben plata","Me deben plata y no me pagan; préstamo; trabajo hecho y no pagado","R05","Cobro por escrito",
    "CC CEQ CJU","CJ NOT","JCM","requisito","Conciliar antes de demandar (salvo procesos ejecutivos con título).",
    "Ley 1564 de 2012 arts. 419 a 421 (monitorio); Ley 2220 de 2022","","verificada")
sub("CIV03","CIV","No puedo pagar mis deudas","Debo mucho y ya no puedo pagar a nadie","R06","",
    "CC NOT","CJU","JCM","no aplica","Trámite de insolvencia de persona natural no comerciante.",
    "Ley 1564 de 2012 arts. 531 y siguientes (modificados por la Ley 2445 de 2025)","La persona tiene un negocio: confirmar en el centro de conciliación qué régimen aplica.","verificada")
sub("CIV04","CIV","Contratos y servicios entre particulares","El maestro de obra me dejó la obra mal; le compré un carro a un particular; no cumplió lo pactado","nueva","Reclamo por escrito",
    "CC CEQ CJU","CJ","JCM","requisito","Si quien vendió es un comerciante, va a COM01.",
    "Código Civil; Ley 1564 de 2012; Ley 2220 de 2022","","nueva")
sub("CIV05","CIV","Daños causados por otro","Me chocaron y solo hubo daños; el vecino me dañó la pared con humedad","R21","",
    "CC CEQ CJU","TTO CJ","JCM","requisito","Choque solo con daños: conciliación (centro o tránsito según el municipio).",
    "Código Civil art. 2341; Ley 2220 de 2022","Hubo heridos (PEN07).","verificada")
sub("CIV06","CIV","Propiedad de un inmueble urbano","No tengo escritura de la casa; quiero la casa por prescripción; dividir una casa entre dueños","nueva","",
    "CJU NOT","CC ALC","JCM","opcional","",
    "Código Civil; Ley 1564 de 2012 arts. 375 y 406; Ley 1561 de 2012","Siempre conviene asesoría: remitir a consultorio jurídico.","nueva")
sub("CIV07","CIV","Propiedad horizontal","Problemas con la administración del conjunto; no pago administración; el consejo no rinde cuentas","nueva","Petición escrita a la administración",
    "CCV CC","INS CEQ CJU","JCM","opcional","Comité de convivencia del conjunto; si es ruido o mascotas, va a POL01.",
    "Ley 675 de 2001","","verificada")

# CONSUMIDOR Y COMERCIAL
sub("COM01","COM","Garantía y compras","Compré algo que salió malo; no me responden la garantía; compra por internet; me arrepentí","R07","Reclamo directo y por escrito al vendedor",
    "SIC","CC CJU JCM PER","JCM","no aplica","La SIC resuelve con función jurisdiccional; también el juez municipal.",
    "Ley 1480 de 2011 (arts. 7, 47 y 58)","","verificada")
sub("COM02","COM","Bancos, créditos y seguros","El banco me cobró de más; problema con un crédito o un seguro","R08","Reclamo al banco",
    "SFC","SIC CJU PER","JCM","no aplica","Defensor del consumidor financiero de la entidad y Superfinanciera.",
    "Ley 1328 de 2009","","verificada")
sub("COM03","COM","Celular, internet y televisión","La empresa de celular me cobra algo que no pedí; me cortaron el internet","R10","PQR al operador",
    "SIC","PER CJU","JCM","no aplica","Si el operador no responde a tiempo, la SIC.",
    "Ley 1341 de 2009; Resolución CRC 5111 de 2017 (compilada en la Resolución CRC 5050 de 2016)","","verificada")
sub("COM04","COM","Datos personales y centrales de riesgo","Me reportaron en Datacrédito sin avisarme; usan mis datos sin permiso","R26","Reclamo escrito a quien reportó o a la central",
    "SIC","JCM PER CJU","JCM","no aplica","Si no hay respuesta, queja ante la SIC; si hay urgencia, tutela.",
    "Ley 1266 de 2008; Ley 1581 de 2012; Ley 2157 de 2021","","propuesta")
sub("COM05","COM","Fraude en cuenta o tarjeta","Me sacaron plata de la cuenta por internet; aparece una compra que no hice","R24","Llamar al banco para bloquear y reclamar por escrito",
    "SFC FIS","POL SIC CJU","JCM","no aplica","Reclamo al banco y, en paralelo, denuncia; la Fiscalía la evalúa.",
    "Ley 1328 de 2009; Ley 1273 de 2009","","propuesta")
sub("COM06","COM","Negocio propio","Problema con mi socio; me pagaron con un cheque sin fondos; un cliente no me paga una factura","nueva","",
    "CC","CJU JCM","JCM","requisito","Conflictos comerciales: conciliación; títulos valores: proceso ejecutivo.",
    "Código de Comercio; Ley 1564 de 2012; Ley 2220 de 2022","Siempre conviene asesoría: remitir a consultorio jurídico.","nueva")

# PENAL
sub("PEN01","PEN","Robo y estafa","Me robaron; me atracaron; me estafaron","R15","",
    "FIS","POL CJ PER CJU","","depende","Hurto simple o estafa de menor cuantía: la Fiscalía puede citar primero a conciliar. Hurto calificado (con violencia): va directo a denuncia, sin conciliación.",
    "Ley 906 de 2004 art. 74 (modificado por la Ley 1826 de 2017 art. 5) y art. 522; Ley 2220 de 2022","","verificada")
sub("PEN02","PEN","Amenazas y lesiones","Me amenazaron; me golpearon en la calle","R15","Línea 123 si hay peligro",
    "FIS","POL CJ PER DEF","","depende","Lesiones leves: puede haber conciliación previa en la Fiscalía; amenazas van directo a denuncia.",
    "Ley 906 de 2004 art. 74 (modificado por la Ley 1826 de 2017 art. 5) y art. 522; Ley 2220 de 2022","Amenaza de muerte: 123 y protección.","verificada")
sub("PEN03","PEN","Violencia sexual","Abusaron de mí; abusaron de un niño","nueva","Urgencias de salud (atención gratuita) y Línea 155 o 141",
    "FIS","ICBF COM POL DEF PER","","no se concilia","",
    "Ley 1719 de 2014; Ley 1257 de 2008; Ley 1098 de 2006","Siempre: atención en salud y acompañamiento.","nueva")
sub("PEN04","PEN","Injuria y calumnia","Me están difamando en el barrio o en redes; dicen mentiras de mí","R27","",
    "CC CEQ FIS","CJU JCM","","requisito","Conciliación previa antes de la querella (centro, conciliador en equidad o fiscal). Para retirar una publicación: tutela.",
    "Ley 906 de 2004 art. 74 (modificado por la Ley 1826 de 2017 art. 5) y art. 522; Ley 2220 de 2022; Decreto 2591 de 1991","","propuesta")
sub("PEN05","PEN","Delitos informáticos y suplantación","Me hackearon la cuenta; abrieron un crédito a mi nombre; me suplantan en redes","R24","",
    "FIS POL","SFC SIC CJU","","no aplica","Denuncia en línea o en el CAI Virtual de la Policía.",
    "Ley 1273 de 2009","","propuesta")
sub("PEN06","PEN","Me investigan o me capturaron","Me citó la Fiscalía; capturaron a mi hijo; me llegó una citación como indiciado","nueva","",
    "DEF","CJU PER","","no aplica","La Defensoría del Pueblo asigna defensor público gratuito.",
    "Ley 941 de 2005; Ley 906 de 2004","Siempre: remitir a defensor público.","nueva")
sub("PEN07","PEN","Choque con heridos","Me atropellaron; choque con heridos","nueva","Línea 123; reclamar el SOAT en el hospital",
    "FIS","TTO CC CJU","","depende","Lesiones culposas: puede haber conciliación previa en la Fiscalía.",
    "Ley 906 de 2004 art. 74 (modificado por la Ley 1826 de 2017 art. 5) y art. 522; Ley 2220 de 2022; Ley 769 de 2002","Muerte o heridas graves.","nueva")

# POLICIVO
sub("POL01","POL","Ruido, mascotas y basuras","El vecino pone música a todo volumen; el perro del vecino; basuras","R13","Hablar con el vecino o el comité de convivencia",
    "INS","CEQ CJ CC POL CCV","","opcional","Mediación del conciliador en equidad o la casa de justicia.",
    "Ley 1801 de 2016 art. 33 (modificado por la Ley 2450 de 2025 art. 18) y arts. 116 a 124","","verificada")
sub("POL02","POL","Perturbación de la posesión","El vecino se metió en mi lote; me corrió la cerca; me tapó el paso","R14","",
    "INS","CEQ CC CJU","JCM","opcional","Querella policiva; la discusión de quién es el dueño va ante el juez.",
    "Ley 1801 de 2016 arts. 77 y 79","","verificada")
sub("POL03","POL","Espacio público y obras","Invadieron el andén o el parque; un hueco; una obra que me afectó","R22","Petición escrita a la alcaldía",
    "INS ALC","PER CJU","JAD","no aplica","",
    "Ley 1801 de 2016 art. 140; Ley 1755 de 2015","Daño a una persona o su casa por la obra (ADM06).","propuesta")
sub("POL04","POL","Construcciones del vecino","El vecino construye sin licencia; la obra me tapó la luz o me dañó la casa","nueva","",
    "INS ALC","CC CJU PER","JCM","opcional","",
    "Ley 1801 de 2016 art. 135","","nueva")
sub("POL05","POL","Animales","Maltratan a un animal; perro peligroso sin bozal","nueva","",
    "INS POL","FIS ALC PER","","no aplica","Si el maltrato es grave, la persona puede denunciar; la Fiscalía lo evalúa.",
    "Ley 1801 de 2016 arts. 116 a 134; Ley 1774 de 2016","","nueva")
sub("POL06","POL","Riñas y seguridad del barrio","Peleas en la cuadra; consumo en el parque; problemas de convivencia","nueva","Línea 123 si hay peligro",
    "POL INS","CEQ CJ PER","","opcional","","Ley 1801 de 2016","","nueva")

# ADMINISTRATIVO
sub("ADM01","ADM","Entidad que no responde o negó algo","Una entidad pública no me responde o me negó algo","R17","Derecho de petición (15 días hábiles)",
    "PER","CJU DEF PRO JCM","JAD","no aplica","Sin respuesta a tiempo: tutela ante el juez municipal.",
    "Ley 1755 de 2015; Decreto 2591 de 1991","","verificada")
sub("ADM02","ADM","Comparendos, multas e impuestos","Me llegó una fotomulta injusta; me cobran un impuesto que no debo","R25","Comparendo: audiencia en tránsito; impuesto: petición a hacienda",
    "TTO ALC","PER CJU","JAD","no aplica","","Ley 769 de 2002; Ley 1801 de 2016; Ley 1755 de 2015","Plazos cortos para pedir la audiencia.","propuesta")
sub("ADM03","ADM","Identidad y registro civil","Mi registro civil o mi cédula tienen un error; no tengo papeles","R30","",
    "REG NOT","PER DEF","JFA","no aplica","Errores de digitación: notaría o registraduría; cambios de fondo: juez.",
    "Decreto 1260 de 1970; Decreto 999 de 1988","","propuesta")
sub("ADM04","ADM","Migrantes","Soy venezolano y no tengo papeles; PPT; quiero la nacionalidad para mi hijo","nueva","",
    "MIG","DEF PER CJU REG","","no aplica","Las demás puertas (comisaría, Fiscalía, EPS) atienden sin importar el estatus migratorio.",
    "Decreto 216 de 2021; Decreto 1209 de 2024","El registro del PPT para adultos ya cerró: Migración Colombia confirma qué vía aplica hoy.","nueva")
sub("ADM05","ADM","Queja contra un servidor público","Un funcionario me trató mal; un policía abusó; un funcionario pidió plata","nueva","",
    "PER PRO","DEF FIS","","no aplica","Queja disciplinaria; si la persona quiere denunciar un posible delito, la Fiscalía lo evalúa.",
    "Ley 1952 de 2019 (modificada por la Ley 2094 de 2021)","","nueva")
sub("ADM06","ADM","Daño causado por el Estado","Una obra pública me dañó la casa; un error de una entidad me causó un perjuicio","nueva","",
    "PRO","PER CJU","JAD","requisito","Conciliación ante la Procuraduría antes de demandar.",
    "Ley 1437 de 2011 arts. 140 y 164; Ley 2220 de 2022","Siempre: hay plazo de 2 años; remitir a consultorio jurídico.","nueva")
sub("ADM07","ADM","Subsidios y programas sociales","Me sacaron de Renta Ciudadana; no me llega Colombia Mayor","nueva","Petición a la entidad que lo maneja",
    "ALC","PER DEF","JCM","no aplica","Sin respuesta: tutela.","Ley 1755 de 2015","","nueva")

# SERVICIOS PÚBLICOS
sub("SPD01","SPD","Factura alta","Me llegó la factura del agua, la luz o el gas muy cara","R09","Reclamo a la empresa dentro de los 5 meses",
    "SSP","PER JCM PRO","JCM","no aplica","Reclamo, reposición y apelación ante la Superservicios.",
    "Ley 142 de 1994 arts. 152 a 159","","verificada")
sub("SPD02","SPD","Corte o mala calidad","Me cortaron el agua; la luz se va a cada rato","R23","Reclamo escrito pidiendo reconexión o descuento",
    "SSP","PER JCM","JCM","no aplica","Si afecta la vida o la salud (niños, enfermos): tutela.",
    "Ley 142 de 1994 arts. 137 y 140","","propuesta")
sub("SPD03","SPD","Estrato y conexión","Me subieron el estrato; no me quieren conectar el servicio","nueva","Estrato: reclamo ante la alcaldía",
    "ALC SSP","PER","JCM","no aplica","El estrato lo revisa la alcaldía (comité permanente de estratificación).",
    "Ley 142 de 1994 arts. 101 y 104","","nueva")

# CONSTITUCIONAL
sub("CON01","CON","Discriminación","Me discriminaron por mi color, mi origen, mi orientación o mi discapacidad","R18","",
    "FIS","PER DEF PRO ITR","JCM","no aplica","Denuncia y, en paralelo, tutela si hay que detener la situación.",
    "Ley 1482 de 2011; Decreto 2591 de 1991","","verificada")
sub("CON02","CON","Derecho fundamental en riesgo","Me están violando un derecho y es urgente; nadie me responde y es grave","nueva","",
    "PER","DEF CJU JCM","JCM","no aplica","La personería ayuda a redactar la tutela. Se usa cuando no hay otra vía o es urgente.",
    "Constitución art. 86; Decreto 2591 de 1991","","nueva")
sub("CON03","CON","Derechos colectivos del barrio","Contaminan el barrio; el parque está abandonado; riesgo para todos","nueva","",
    "PER DEF","CJU","JAD","no aplica","Acción popular.","Ley 472 de 1998","","nueva")

# VÍCTIMAS
sub("VIC01","VIC","Registro como víctima","Soy víctima del conflicto armado y no sé cómo registrarme","R16","",
    "PER DEF PRO","UV CJU","","no aplica","Declaración ante el Ministerio Público.",
    "Ley 1448 de 2011 art. 155 (modificado por la Ley 2343 de 2023 art. 3)","Hechos antiguos: la ventana extra para declarar ya cerró; la personería confirma el plazo.","verificada")
sub("VIC02","VIC","Ayuda, reparación e indemnización","Estoy en el RUV y no me han pagado; ayuda humanitaria","nueva","Petición a la Unidad para las Víctimas",
    "UV","PER DEF","JCM","no aplica","Sin respuesta: tutela.","Ley 1448 de 2011","","nueva")
sub("VIC03","VIC","Desaparición","Mi familiar está desaparecido","nueva","",
    "FIS UBPD","PER DEF","","no aplica","La búsqueda (UBPD) y la denuncia (Fiscalía) van en paralelo.",
    "Ley 589 de 2000; Decreto Ley 589 de 2017","Siempre.","nueva")
sub("VIC04","VIC","Amenazas a líderes","Soy líder social y me amenazaron","nueva","Línea 123",
    "FIS UNP","DEF PER","","no aplica","Denuncia y solicitud de protección.","Decreto 4065 de 2011 (creación de la UNP)","Siempre.","nueva")

# AGRARIO
sub("AGR01","AGR","Despojo y restitución","Me quitaron la tierra por el conflicto","R31","",
    "URT","PER DEF CJU","","no aplica","","Ley 1448 de 2011 título IV, capítulo III (arts. 72 y ss.)","Siempre.","propuesta")
sub("AGR02","AGR","Títulos y baldíos","No tengo papeles de mi finca; quiero que me adjudiquen el baldío","R31","",
    "ANT","PER CJU ALC","JCM","no aplica","","Decreto Ley 902 de 2017","","propuesta")
sub("AGR03","AGR","Linderos y servidumbres rurales","El vecino de la finca me cerró el camino o el agua","nueva","",
    "INS CEQ","CC CJU","JCM","opcional","Perturbación: inspección de policía; el reconocimiento de la servidumbre: juez.",
    "Ley 1801 de 2016 arts. 77, 79 y 80; Código Civil","","nueva")

# AMBIENTAL
sub("AMB01","AMB","Daño ambiental","Están talando; contaminan el río; minería o quemas cerca","nueva","",
    "CAR ALC","POL PER FIS","JAD","no aplica","Queja ante la autoridad ambiental; si la persona quiere denunciar, la Fiscalía lo evalúa.",
    "Ley 99 de 1993; Ley 1333 de 2009 (modificada por la Ley 2387 de 2024)","","nueva")

# PRIVADOS DE LA LIBERTAD
sub("PNT01","PNT","Derechos de la persona presa","Mi familiar en la cárcel no recibe atención; libertad condicional","nueva","",
    "DEF PER","JEP CJU","JEP","no aplica","Peticiones al juez de ejecución de penas; la Defensoría acompaña.",
    "Ley 65 de 1993","Siempre.","nueva")

# Agregadas tras cruzar con los casos de prueba que no tenían ruta
sub("CIV08","CIV","Me llegó una demanda","Me llegó una notificación de un juzgado; me están demandando por una deuda","nueva","No dejar pasar el plazo que dice la notificación",
    "CJU","CJ PER JCM","JCM","no aplica","Quien no puede pagar abogado puede pedir al juez amparo de pobreza.",
    "Ley 1564 de 2012 arts. 151 a 158","Siempre: hay plazos cortos; remitir a consultorio jurídico.","nueva")
sub("SSO06","SSO","Daño en la atención en salud","Operaron mal a mi papá; un error médico","nueva","Pedir copia de la historia clínica",
    "CJU","SNS PER PRO","JCM JAD","requisito","Hospital público: conciliación ante la Procuraduría; privado: centro de conciliación. Siempre con asesoría.",
    "Ley 2220 de 2022; Ley 1437 de 2011 art. 164 num. 2 lit. i)","Siempre: remitir a consultorio jurídico.","nueva")
sub("ADM08","ADM","Colegio y matoneo","A mi hijo le hacen matoneo en el colegio; el rector no hace nada; no me dan cupo","nueva","Queja escrita al colegio (comité de convivencia escolar)",
    "SED","ICBF PER COM","JCM","no aplica","Si hay agresión, suma el ICBF; si el colegio no actúa, la secretaría de educación.",
    "Ley 1620 de 2013; Ley 1098 de 2006","Lesiones o violencia sexual (PEN02, PEN03).","nueva")

# Puertas de asesoría gratuita (para "¿quién me ayuda gratis?")
ASESORIA = ["CJU", "DEF", "PER", "CJ"]

# ---------------------------------------------------------------- Enfoques (atributo transversal)
ENFOQUES = [
    ("MUJ","Mujer en violencia","Línea 155","COM FIS POL","Ley 1257 de 2008","Si la violencia es fuera de la familia, Fiscalía; las medidas las da el juez."),
    ("NNA","Niño, niña o adolescente","Línea 141","ICBF COM FIS","Ley 1098 de 2006","Todo caso con un niño en riesgo suma al ICBF."),
    ("MAY","Persona mayor","","COM PER","Ley 1850 de 2017","Prioridad en la atención."),
    ("DIS","Persona con discapacidad","","PER DEF NOT","Ley 1618 de 2013; Ley 1996 de 2019","Ajustes razonables en la atención; apoyos en FAM10."),
    ("ETN","Pueblo indígena, afro o rom","","AUT PER DEF","Constitución art. 246","Dentro del territorio, la autoridad propia puede tener la competencia: preguntar."),
    ("LGB","Persona LGBTIQ+","","FIS DEF PER","Ley 1482 de 2011","Mismas puertas; discriminación en CON01."),
    ("MIG","Persona migrante","","DEF PER MIG","Decreto 216 de 2021","Las puertas atienden sin importar el estatus."),
    ("VCA","Víctima del conflicto","","PER DEF UV","Ley 1448 de 2011","Atención prioritaria; ver VIC."),
]

# ---------------------------------------------------------------- Desempate entre ramas
DESEMPATE = [
    ("me echaron / me sacaron","¿Del trabajo o de la casa?","trabajo → LAB01; casa arrendada → CIV01; de la casa por la pareja → FAM03"),
    ("el vecino","¿Ruido o mascotas, el lote, un daño o el conjunto?","ruido → POL01; lote o cerca → POL02; humedad o daño → CIV05; conjunto → CIV07; construcción → POL04"),
    ("me pegan / me golpearon","¿Quién: pareja o familiar, o alguien de fuera?","familia → FAM03; desconocido → PEN02; en el trabajo → LAB02 y PEN02"),
    ("me sacaron plata","¿De la cuenta o la tarjeta, o se la llevaron en persona?","cuenta → COM05; en persona → PEN01"),
    ("no me pagan","¿Un sueldo, una deuda, la cuota de los hijos o una incapacidad?","sueldo → LAB01; deuda → CIV02; cuota → FAM01; incapacidad → SSO04; pensión → SSO03"),
    ("me cortaron","¿Agua, luz o gas, o celular e internet?","domiciliario → SPD02; telecomunicaciones → COM03"),
    ("compré","¿A una tienda o empresa, o a otra persona?","comerciante → COM01; particular → CIV04"),
    ("la tierra / el lote","¿Rural o urbano? ¿Hubo conflicto armado?","conflicto → AGR01; rural sin papeles → AGR02; urbano → POL02 o CIV06"),
    ("me están difamando","¿Quiere que retiren algo o que haya una sanción?","retirar publicación → tutela (CON02); querella → PEN04"),
    ("accidente","¿En el trabajo o de tránsito? ¿Hubo heridos?","trabajo → LAB04; tránsito con heridos → PEN07; solo daños → CIV05"),
    ("salud","¿Servicio negado, afiliación, incapacidad o pensión?","SSO01 / SSO02 / SSO04 / SSO03"),
]

# ---------------------------------------------------------------- Construcción
def codigos(s): return [c for c in s.split() if c]
for s in S:
    for c in codigos(s[6]) + codigos(s[7]) + codigos(s[8]):
        assert c in ENT, (s[0], c)

# Evidencia LegalApp por rama
MAPA_LA = {"Familia":"FAM","Laboral":"LAB","Civil":"CIV","Comercial":"COM","Penal":"PEN","Policivo":"POL",
           "Administrativo":"ADM","Tributario":"ADM","Disciplinario":"ADM","Constitucional":"CON",
           "Agrario":"AGR","Ambiental":"AMB","Penitenciario":"PNT"}
la = collections.Counter()
for r in csv.DictReader(open(os.path.join(AQUI, "legalapp_rutas.csv"), encoding="utf-8")):
    ramas = set()
    for cat in r["categoria"].split("|"):
        cat = cat.strip()
        if cat == "Laboral" and "Pensión" in r["subcategoria"]: ramas.add("SSO")
        elif cat == "Enfoque Diferencial" and "Víctimas" in r["subcategoria"]: ramas.add("VIC")
        elif cat in MAPA_LA: ramas.add(MAPA_LA[cat])
    for x in ramas: la[x] += 1

def nombres(cs): return "; ".join(ENT[c][0] for c in cs)

ramas_out = []
for rid, nom, cubre, nocubre, kw, cat_la, dane in RAMAS:
    subs = [s for s in S if s[1] == rid]
    prim = sorted({c for s in subs for c in codigos(s[6])})
    otras = sorted({c for s in subs for c in codigos(s[7]) + codigos(s[8])} - set(prim))
    nunca = [c for c in ENT if c not in prim and c not in otras and ENT[c][1] == "directorio"]
    ramas_out.append({
        "id_rama": rid, "rama": nom, "que_cubre": cubre, "va_a_otra_rama": nocubre, "palabras_clave": kw,
        "submaterias": " ".join(s[0] for s in subs), "n_submaterias": len(subs),
        "primera_puerta": nombres(prim), "otras_puertas": nombres(otras), "no_aplican": nombres(nunca),
        "legalapp_categoria": cat_la, "legalapp_n_rutas": la.get(rid, 0), "dane_categoria": dane,
    })

# Correcciones de la validación de requisitos (12-dic, verificadas con Croma; ver requisitos/validacion_*.csv)
# índices: 5 paso_previo, 6 primera, 7 otras, 9 conciliacion, 10 nota
CORR = {
 "FAM01": {6: "ICBF CC", 7: "COM CEQ CJU CJ FIS", 10: "Conciliar antes de demandar, salvo violencia intrafamiliar (la víctima puede ir directo al juez). La comisaría concilia alimentos solo donde no hay defensor de familia. Si hay incumplimiento, además se puede denunciar; la Fiscalía lo evalúa."},
 "FAM02": {6: "ICBF CC", 7: "COM CEQ CJU CJ", 10: "Conciliar antes de demandar, salvo violencia intrafamiliar (la víctima puede ir directo al juez). La comisaría concilia solo donde no hay defensor de familia."},
 "FAM04": {9: "depende", 10: "De mutuo acuerdo: notaría, sin conciliar (con abogado). Sin acuerdo: basta con que uno de los dos lo quiera (Ley 2442 de 2024) y va ante el juez de familia; la conciliación es requisito antes, salvo violencia intrafamiliar."},
 "FAM07": {9: "no se concilia", 10: "La filiación no se concilia; los alimentos del niño sí exigen conciliar (ver cuota de alimentos). El defensor de familia puede citar al presunto padre para que reconozca voluntariamente; si no, se demanda y el ICBF puede presentar la demanda."},
 "CIV01": {9: "depende", 10: "Para que te devuelvan el inmueble arrendado (restitución) o para cobrar con un título ejecutivo no tienes que conciliar. Para otros reclamos del contrato (por ejemplo, el depósito) sí es requisito."},
 "CIV02": {10: "Conciliar antes de demandar, salvo proceso ejecutivo (con título) y monitorio."},
 "CIV06": {9: "depende", 10: "Pertenencia (prescripción) y divisorio: sin conciliación previa. Otros reclamos sobre el inmueble ante el juez: la conciliación es requisito."},
 "CIV07": {9: "depende", 10: "Para impugnar actas o demandar ante el juez, la conciliación es requisito. El comité de convivencia es voluntario. Si es ruido o mascotas, va a POL01."},
 "LAB04": {5: "Si no estás de acuerdo con la calificación de origen o de pérdida de capacidad, dilo por escrito dentro de los 10 días siguientes; además, reclamo escrito a la ARL"},
 "SSO05": {5: "Decir por escrito que no estás de acuerdo con el dictamen dentro de los 10 días siguientes"},
 "SSO04": {10: "La Supersalud recibe la queja contra la EPS (vigilancia), pero no decide como juez el pago de incapacidades. Si quien no paga es el empleador: Inspección de trabajo. Para obligar el pago: juez laboral."},
 "ADM01": {9: "depende", 10: "Sin respuesta a tiempo: tutela ante el juez municipal (sin conciliar). Si vas a demandar la decisión ante el juez administrativo, la conciliación ante la Procuraduría es requisito."},
 "PEN01": {9: "requisito", 10: "Hurto simple o estafa de hasta 150 salarios mínimos: querella dentro de 6 meses y conciliación obligatoria; si no vas, se entiende que desistes. Hurto calificado (con violencia): denuncia directa, sin conciliación."},
 "PEN02": {10: "Lesiones leves: querella dentro de 6 meses y conciliación obligatoria; si no vas, se entiende que desistes. Amenazas: denuncia directa, sin conciliación."},
 "PEN04": {10: "Presenta la querella dentro de 6 meses y pasa por la conciliación obligatoria (fiscal, centro de conciliación o conciliador en equidad). Para retirar una publicación: pide primero la rectificación a quien publicó y, si no responde, tutela."},
 "PEN05": {9: "depende", 10: "Estafa o suplantación para engañar: querella dentro de 6 meses y conciliación. Acceso abusivo o robo de datos: denuncia directa, en línea o en el CAI Virtual de la Policía."},
 "PEN07": {10: "Lesiones culposas: querella dentro de 6 meses y conciliación obligatoria; si no vas, se entiende que desistes. Homicidio culposo: denuncia directa."},
 "AGR03": {10: "Perturbación: inspección de policía, sin conciliación previa obligatoria. Para que el juez reconozca la servidumbre, la conciliación es requisito."},
 "AMB01": {5: "Para la acción popular: solicitud escrita previa a la autoridad (15 días), salvo peligro inminente"},
}
# Revisión de vacíos (12-dic, tarde; ver investigacion/revision_vacios/). Pendiente de visto bueno de Sharon.
# Respaldo donde no hay la primera puerta: Ley 2220 de 2022 arts. 11 (civil), 12 (familia) y 13 (laboral), Croma SIDN N53253.
_RESP = {"civil": "Si en tu municipio no hay centro de conciliación, Defensoría del Pueblo, Procuraduría ni notaría, puedes conciliar ante la personería o el juez civil o promiscuo municipal.",
         "familia": "Si en tu municipio no hay defensor de familia, comisaría, centro de conciliación, Defensoría del Pueblo, Procuraduría ni notaría, puedes conciliar ante la personería o el juez civil o promiscuo municipal.",
         "laboral": "Si en tu municipio no hay inspector de trabajo, Defensoría del Pueblo ni Procuraduría, puedes conciliar ante la personería o el juez civil o promiscuo municipal."}
_base = {s[0]: s for s in S}
def _otras_mas(sid, *cods):
    actual = CORR.get(sid, {}).get(7, _base[sid][7]).split()
    return " ".join(actual + [c for c in cods if c not in actual])
def _nota_mas(sid, txt):
    actual = CORR.get(sid, {}).get(10, _base[sid][10]).strip()
    return (actual + " " + txt).strip() if txt not in actual else actual
for _sid, _tipo in [("FAM01","familia"),("FAM02","familia"),("CIV01","civil"),("CIV02","civil"),("CIV04","civil"),("CIV05","civil"),
                    ("LAB01","laboral"),("LAB03","laboral"),("LAB04","laboral"),("LAB05","laboral")]:
    CORR.setdefault(_sid, {})[7] = _otras_mas(_sid, "PER", "JCM")
    CORR[_sid][10] = _nota_mas(_sid, _RESP[_tipo])
# Laboral: solo se concilia lo que está en discusión (CST arts. 13 a 15, verificado en Croma, Función Pública 199983, 13-dic)
_IRRENUNCIABLE = ("En una conciliación laboral solo se puede negociar lo que está en discusión: el Código Sustantivo del Trabajo "
                  "(arts. 13, 14 y 15) dice que los derechos mínimos, ciertos e indiscutibles, como el salario mínimo o las "
                  "prestaciones ya causadas, son irrenunciables y no se pueden rebajar ni perdonar en un acuerdo.")
for _sid in ("LAB01", "LAB03", "LAB04", "LAB05"):
    CORR[_sid][10] = (CORR[_sid][10] + " " + _IRRENUNCIABLE).strip()
# Conciliar antes: depende (la ficha de requisitos ya lo explica)
CORR["PEN01"][9] = "depende"
CORR["CIV02"][9] = "depende"
# Pensión: reconoce Colpensiones o el fondo privado; la Superfinanciera vigila
CORR["SSO03"] = {6: "COLP", 7: "SFC PER DEF CJU",
    10: "Quien reconoce la pensión es Colpensiones o tu fondo privado: primero la petición escrita a ellos. Si es un fondo privado y no responde, defensor del consumidor financiero y Superfinanciera. Si la niegan, juez laboral."}
# Corrección del registro civil: juez civil municipal (CGP art. 18 num. 6, Croma SIDN N5838)
CORR["ADM03"] = {8: "JCM"}

for _n, _t in enumerate(S):
    if _t[0] in CORR:
        _l = list(_t)
        for _k, _v in CORR[_t[0]].items(): _l[_k] = _v
        S[_n] = tuple(_l)

subs_out = []
for (sid, rid, nom, ej, ruta, previo, prim, otras, juez, conc, nconc, norma, remitir, estado) in S:
    subs_out.append({
        "id_submateria": sid, "id_rama": rid, "submateria": nom, "ejemplos": ej, "ruta": ruta,
        "paso_previo": previo, "primera_puerta": nombres(codigos(prim)), "primera_puerta_codigos": prim,
        "otras_puertas": nombres(codigos(otras)), "otras_puertas_codigos": otras,
        "si_no_hay_acuerdo": nombres(codigos(juez)), "conciliacion_previa": conc, "nota": nconc,
        "norma_base": norma, "remitir_a_persona_si": remitir, "estado": estado,
        "verificar_con_abogada": "no" if estado == "verificada" else "sí",
    })

# Cruce con Croma (12-dic): trámites SUIT, tutelas de la Corte 2025-2026 y verificación de normas
CR = os.path.join(AQUI, "croma")
def _leer(n):
    f = os.path.join(CR, n)
    return list(csv.DictReader(open(f, encoding="utf-8"))) if os.path.exists(f) else []
_orden = {"exacta": 0, "parcial": 1, "ninguna": 2}
suit, tut, anc = collections.defaultdict(list), {}, collections.defaultdict(list)
for x in _leer("submaterias_suit.csv"):
    if x["coincidencia"] != "ninguna": suit[x["id_submateria"]].append(x)
for x in _leer("tutelas_por_submateria.csv"): tut[x["id_submateria"]] = int(x["total"] or 0)
for x in _leer("tutelas_anclas.csv"): anc[x["id_submateria"]].append(x)
for so in subs_out:
    t = sorted(suit.get(so["id_submateria"], []), key=lambda x: _orden[x["coincidencia"]])
    so["tramite_suit"] = t[0]["tramite_suit_nombre"] if t else ""
    so["tramite_suit_url"] = t[0]["url_oficial"] if t else ""
    so["tramite_suit_coincidencia"] = t[0]["coincidencia"] if t else "sin trámite en el SUIT"
    so["tramite_en_linea"] = t[0]["en_linea"] if t else ""
    so["tutelas_corte_2025_2026"] = tut.get(so["id_submateria"], 0)
    so["sentencias_ancla"] = " ".join(x["sentencia"] for x in anc.get(so["id_submateria"], []))
croma_json = {so["id_submateria"]: {
    "tramites_suit": [{k: x[k] for k in ("tramite_suit_nombre", "tramite_suit_id", "entidad", "tipo", "es_gratuito", "en_linea", "url_oficial", "requisitos_resumidos", "coincidencia", "nota")} for x in sorted(suit.get(so["id_submateria"], []), key=lambda x: _orden[x["coincidencia"]])],
    "tutelas_corte_2025_2026": tut.get(so["id_submateria"], 0),
    "sentencias_ancla": [{k: x[k] for k in ("sentencia", "fecha", "que_dice_util", "url")} for x in anc.get(so["id_submateria"], [])],
} for so in subs_out}

# Requisitos habilitantes por submateria (12-dic, a partir del documento de Ariel, verificados con Croma)
RQ_CAMPOS = ["requisito_previo", "constancia_que_prueba", "documentos_para_llevar", "plazo", "causas_de_inadmision", "abogado", "excepciones", "norma_requisito", "fuente", "verificado", "validacion"]
rq = {}
for g in "ABC":
    # se usa la versión validada (segunda revisión independiente con Croma); si no existe, la original
    f = os.path.join(AQUI, "requisitos", f"requisitos_{g}_validado.csv")
    if not os.path.exists(f): f = os.path.join(AQUI, "requisitos", f"requisitos_{g}.csv")
    if os.path.exists(f):
        for x in csv.DictReader(open(f, encoding="utf-8")): rq[x["id_submateria"].strip()] = x
for so in subs_out:
    x = rq.get(so["id_submateria"], {})
    for k in RQ_CAMPOS: so["req_" + k] = (x.get(k) or "").strip()
REQ_TRANSVERSALES = [
    ("Autoridad correcta", "Acudir a la puerta que corresponde por tema, lugar y cuantía; si no, la devuelven o la remiten y se pierde tiempo."),
    ("Paso previo cumplido", "Conciliación, reclamación directa, reclamación administrativa, querella o recurso, cuando la ley lo pide, con la constancia que lo prueba."),
    ("Plazo vivo", "Revisar que no se haya vencido el término (caducidad, prescripción, querella, recurso, reclamo de factura)."),
    ("Quién reclama y contra quién", "La persona afectada o quien la representa, y el nombre de la persona o entidad responsable."),
    ("Qué pide", "Una petición clara y concreta, coherente con lo que reclamó antes."),
    ("Hechos y pruebas", "Relato ordenado con fechas y los documentos que lo respaldan."),
    ("Canal digital y copia", "En demandas: indicar correo o canal digital de las partes y enviar copia al demandado al mismo tiempo (Ley 2213 de 2022 art. 6), salvo que se pidan medidas cautelares."),
    ("Abogado o no", "Saber si el trámite exige abogado; si sí, buscar asesoría gratuita en consultorio jurídico, Defensoría o personería."),
]

def escribir(nombre, filas):
    with open(os.path.join(AQUI, nombre), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys())); w.writeheader(); w.writerows(filas)

escribir("taxonomia_ramas.csv", ramas_out)
escribir("taxonomia_submaterias.csv", subs_out)
escribir("enfoques_diferenciales.csv", [dict(id=a, enfoque=b, linea=c, puertas_que_suma=nombres(codigos(d)), norma=e, nota=f) for a,b,c,d,e,f in ENFOQUES])
escribir("reglas_desempate.csv", [dict(si_el_relato_dice=a, pregunta=b, segun_respuesta=c) for a,b,c in DESEMPATE])

json.dump({
    "version": "2026-12-12",
    "criterio": "Orienta a la vía; no es asesoría legal ni califica si algo es legal o ilegal.",
    "como_se_usa": "1) Clasificar el relato en una rama (palabras_clave + reglas_desempate). 2) Elegir la submateria. 3) Sumar enfoque si aplica. 4) Dar paso previo, primera puerta del directorio, otras puertas y si no hay acuerdo.",
    "entidades": {k: {"nombre": v[0], "donde_esta_la_direccion": v[1]} for k, v in ENT.items()},
    "ramas": ramas_out, "submaterias": subs_out,
    "enfoques": [dict(id=a, enfoque=b, linea=c, puertas=codigos(d), norma=e, nota=f) for a,b,c,d,e,f in ENFOQUES],
    "asesoria_gratuita": [{"codigo": c, "nombre": ENT[c][0]} for c in ASESORIA],
    "desempate": [dict(si_el_relato_dice=a, pregunta=b, segun_respuesta=c) for a,b,c in DESEMPATE],
    "requisitos_transversales": [{"requisito": a, "que_revisar": b} for a, b in REQ_TRANSVERSALES],
    "requisitos_criterio": "Lo que la autoridad suele pedir para no devolver el trámite. Orienta; no es asesoría legal ni califica si algo es legal o ilegal.",
    "croma": {"fuente": "Croma (API de datos de gobierno): SUIT de Función Pública, relatoría de la Corte Constitucional, SIDN y Función Pública para normas; consultado el 12-dic-2026",
              "por_submateria": croma_json},
}, open(os.path.join(AQUI, "json", "taxonomia.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

est = collections.Counter(s[13] for s in S)
print(f"{len(RAMAS)} ramas, {len(S)} submaterias {dict(est)}, {len(ENT)} entidades, {len(ENFOQUES)} enfoques, {len(DESEMPATE)} reglas")
for r in ramas_out: print(f"  {r['id_rama']} {r['rama']}: {r['n_submaterias']} submaterias, LegalApp {r['legalapp_n_rutas']}")

# ---------------------------------------------------------------- Casos de prueba -> submaterias válidas
MANUAL = {"C24":"CIV07","C25":"FAM08","C27":"CIV08","C28":"SSO06","C30":"ASESORIA","C111":"CIV08","C112":"PEN06",
          "C113":"ADM04","C114":"SSO03","C115":"ADM03","C116":"ADM02","C117":"ADM08","C118":"FAM10","C119":"PNT01","C120":"ADM05"}
# Casos donde una submateria nueva también es correcta (además de la ruta original)
EXTRA = {"C104": ["PEN07"], "C71": ["CIV05"], "C29": ["PEN02"], "C110": ["LAB02"], "C86": ["LAB03"]}
por_ruta = collections.defaultdict(list)
for s_ in S:
    if s_[4].startswith("R"): por_ruta[s_[4]].append(s_[0])
filas = []
for f in ["casos_prueba.csv", "casos_prueba_ampliados.csv"]:
    for x in csv.DictReader(open(os.path.join(AQUI, f), encoding="utf-8")):
        rs = [t for t in x["ruta_esperada"].replace("/", " ").replace(",", " ").split() if t.startswith("R")]
        v = sorted({sid for r in rs for sid in por_ruta.get(r, [])}) or [MANUAL.get(x["id"], "SIN")]
        v = sorted(set(v) | set(EXTRA.get(x["id"], [])))
        ramas_v = sorted({sid[:3] for sid in v})
        filas.append({"id": x["id"], "relato": x["relato"], "ruta_esperada": x["ruta_esperada"],
                      "rama_esperada": " ".join(ramas_v), "submaterias_validas": " ".join(v)})
escribir("casos_taxonomia.csv", filas)
sin = [r["id"] for r in filas if "SIN" in r["submaterias_validas"]]
print(f"casos: {len(filas)} mapeados, sin submateria: {sin}")
