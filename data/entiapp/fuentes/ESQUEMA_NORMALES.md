# Situaciones normales parametrizadas (ENTIAPP) · contrato para programadores

Una situación normal = una submateria de la taxonomía (kit/justicia/taxonomia_submaterias.csv), id igual a id_submateria (FAM01, LAB03...). Lo que la app hace con ella queda TODO en datos: los programadores no escriben reglas a mano, leen estos archivos. Datos de diseño y prueba: no son asesoría legal.

## 1. situaciones_<g>.json · arreglo, un objeto por submateria

{
 "id": "FAM01", "tipo": "normal", "rama": "FAM",
 "nombre": "Cuota de alimentos",
 "frase_ciudadana": "El papá de mi hijo no me da la cuota",          // primera persona, máx 15 palabras
 "senales": ["no me da la cuota", "no pasa plata para el niño"],       // 4 a 8 frases que disparan la clasificación
 "no_confundir_con": [{"id": "FAM03", "si": "hay golpes o amenazas"}], // 1 a 3
 "urgencia": {"aplica": false, "lineas": [], "si": ""},              // si aplica: lineas de ["123","155","141","122","Línea 018000"...] y la señal
 "explicacion": {
   "titulo": "Lo que cuentas se relaciona con la cuota de alimentos.",  // REGLA: conceptual e imparcial, ver ESQUEMA_EXPLICACIONES.md
   "texto": "...", "lo_que_puedes_solicitar": "...",
   "norma": "Ley 1098 de 2006 art. 24", "norma_fuente": "SIDN N2676", "norma_verificada": true
 },
 "pregunta": null | {                                                // UNA pregunta cerrada, solo si cambia la ruta
   "id": "FAM01_P1", "texto": "¿Ya hay una cuota fijada por escrito?",
   "opciones": [ {"valor": "si", "etiqueta": "Sí", "variante": "FAM01_V2"},
                 {"valor": "no", "etiqueta": "No", "variante": "FAM01_V1"},
                 {"valor": "no_se", "etiqueta": "No sé", "variante": "FAM01_V1"} ]   // "no_se" SIEMPRE, va a la variante más segura
 },
 "variantes": [                                                      // al menos 1; la primera es la de por defecto
   {"id": "FAM01_V1", "nombre": "Fijar la cuota",
    "tipo_ruta": "una|alternativas|secuencia|paralelo|persona",
    "conciliar": "si|no|no_aplica", "remitir_a_persona": false,
    "pasos": [ {"orden": 1, "puerta": "ICBF", "alternativa": false,          // alternativa=true: opción del mismo orden ("También puedes")
                "nombre_ciudadano": "Defensoría de familia del ICBF",
                "que_haces": "Pide una conciliación de la cuota",         // máx 10 palabras
                "por_que_aqui": "la ley le asigna conciliar alimentos",   // función legal, máx 18 palabras
                "para_que": "fijar la cuota sin ir a juicio",              // máx 15 palabras, lo que se puede solicitar
                "norma": "Ley 1098 de 2006 art. 111", "norma_fuente": "SIDN N2676", "norma_verificada": true,
                "costo": "gratis|tarifa|depende", "abogado": "no|si|depende" } ],
    "vigilancia": ["SIC"],                                           // entidades que vigilan pero no deciden (opcional)
    "checklist": {"lleva": ["..."], "ten_en_cuenta": ["..."], "si_no_te_resuelven": "..."}   // de req_* de la taxonomía; nada inventado
   } ],
 "remitir_si": ["hay violencia: FAM03 primero"],
 "enfoques": ["NNA"],                                                // ids de enfoques de taxonomia.json (MUJ, NNA, MAY, DIS, ETN, MIG, LGB, VIC)
 "fuentes": ["taxonomia_submaterias.csv FAM01", "SIDN N53253"]
}

Códigos de puerta válidos: los 40 de taxonomia.json "entidades" más ADRES ARL ASE BAN CONS CPV CRI DCF EMP ENT EPS GAU GRD INPC IPS JPAZ JRT LIN MED MIN MLG ORIP PHA PNN SAL TEC UGPP. Si necesitas otro, NO lo inventes: usa el más cercano y anótalo en "fuentes" como "falta_codigo: ...".

Base obligatoria: la fila de la submateria en taxonomia_submaterias.csv (primera_puerta_codigos, otras_puertas_codigos, si_no_hay_acuerdo, conciliacion_previa, nota, norma_base, remitir_a_persona_si, req_*). No contradigas esa fila; si crees que está mal, escríbelo en tu informe, no en los datos.

## 2. casos_<g>.csv · banco de pruebas (el motor debe acertarlos todos)

id_caso, id_situacion, variante, relato, municipio_mencionado, senales, respuesta, id_variante, tipo_ruta, puerta_1, puertas_siguientes, conciliar, remitir_a_persona, urgencia, regla_id, por_que

- id_caso: FAM01-01, FAM01-02...  · 8 casos por situación como mínimo, 10 si es de mucho volumen (alimentos, despido, salud, arriendo, robo, ruido, servicios públicos, derecho de petición).
- variante (cubrir al menos 6 distintas por situación): tipico | jerga_regional | confuso_o_mal_escrito | ambiguo_necesita_pregunta | urgente | varios_temas | no_es_esta_situacion | enfoque_diferencial | municipio_sin_la_entidad | fuera_de_alcance
- relato: como se dice por voz, coloquial, con errores, regiones distintas (costeño, paisa, pastuso, llanero, santandereano, rolo, pacífico, boyacense). 1 a 4 frases. Inventado.
- respuesta: valor de la opción de la pregunta (si/no/no_se/...) o vacío si la situación no tiene pregunta.
- id_variante: la variante que resulta (debe coincidir con pregunta.opciones). tipo_ruta, puerta_1, puertas_siguientes (en el orden de los pasos, incluidas las alternativas), conciliar, remitir_a_persona (si|no) deben ser IGUALES a los de esa variante, salvo que una regla del bloque diga otra cosa (entonces cítala en regla_id).
- no_es_esta_situacion: id_situacion = la correcta (puede ser de otro grupo o compleja), y por_que dice de cuál parecía.
- urgencia: si|no.

## 3. reglas_<g>.csv · solo lo que NO cabe en la situación (excepciones transversales)

regla_id, tipo, si, entonces, excepto, norma, situaciones, n_casos, condicion_json, accion_json

- regla_id: N-<rama>-R01. tipo: urgencia | desempate | orden_de_puertas | conciliacion | remitir | enfoque_diferencial | territorial | varios_temas
- condicion_json (programable): {"situacion": ["FAM01"], "respuesta": "si", "senal_alguna": ["me pega"], "enfoque": "NNA", "municipio_sin": "ICBF"} (solo las claves que apliquen)
- accion_json: {"urgencia": true, "lineas": ["141"], "puerta_1": "COM", "agregar_despues_de": {"COM": ["ICBF"]}, "quitar": ["CC"], "remitir_a_persona": true, "conciliar": "no", "situacion": "FAM03"}
- n_casos: casos de tu CSV que la citan.

## Reglas de redacción (todas)
Español, comillas dobles rectas ("). Tutea. Explicación conceptual e imparcial: "Lo que cuentas se relaciona con / se puede enmarcar en ...". Prohibido: delito, ilegal, legal, estafa, culpable, culpa, grave, abuso, víctima de un delito, te deben, tienes razón, vas a ganar, seguro. Sin plazos ni normas que no estén en la taxonomía o que no hayas leído. norma_verificada=true solo si la taxonomía la da por leída (estado verificada / req_verificado sí) o la leíste tú con Croma.

## Validación
python3 validar_normales.py <g>   → debe decir OK. No entregues con errores.
