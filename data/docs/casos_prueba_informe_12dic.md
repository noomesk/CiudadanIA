# Banco de prueba ampliado: "¿A qué puerta toco?"

Equipo CiudadanIA · 12-dic-2026 · Archivo nuevo: `kit/justicia/casos_prueba_ampliados.csv` (C31 a C120). No se tocaron `casos_prueba.csv` ni `rutas.csv`.

Fuentes locales (en `datos/tracks/datosgov/`):

| Tabla | Filas | Periodo | Columna temática usada |
|---|---|---|---|
| justicia_personeria_medellin_atenciones | 71.597 | 2023 | tema, sub_tema, servicio |
| justicia_conciliacion_solicitudes (SICAAC) | 1.106.141 solicitudes | 2018-2025 | área, asunto, clasificación |
| justicia_casas_justicia_procesos_desde2024 | 2.140.716 | ene-2024 a sep-2026 | entidad que atiende (no trae tema) |
| justicia_chia_casa_justicia_motivos / comisaria_inspeccion_motivos / inspeccion_trabajo | 4.611 / 2.988 / 1.141 | 2022-2024 | motivo |
| justicia_minjusticia_pqrs | 338.308 | 2019-2025 | NO trae tema: solo tipo de petición y área que la cerró |

Ojo: las PQRS de MinJusticia sirven poco para el banco porque no tienen columna de tema; solo se usó el área que la cerró.

## 1. Revisión de los 30 casos existentes

Los 30 cubren las 21 rutas, pero 15 rutas tienen un solo caso: así el acierto por ruta no se puede medir. Casos con problemas:

| Caso | Problema | Sugerencia |
|---|---|---|
| C22 (inquilino no paga y no se va) | La puerta dice "Conciliación y luego juez civil". Eso contradice la R04 corregida: en la restitución de un inmueble arrendado la conciliación previa NO es obligatoria (Ley 2220 art. 68 inc. 2). | Puerta: "Juez civil (restitución); conciliación opcional". |
| C25 (hijo de 15 años con gente peligrosa) | La R02 es de custodia y visitas. Esto es un niño en riesgo: va al restablecimiento de derechos del ICBF, que no está entre las 21 rutas. | Dejar la ruta vacía (remitir) o crear una ruta "niño en riesgo / PARD". |
| C28 (demandar al hospital por mala operación) | La R17 es "entidad pública no responde". Esto es responsabilidad médica: reparación directa si el hospital es público, civil si es privado. En los dos casos hace falta abogado. | Dejar la ruta vacía, con la puerta "remitir a una persona". |
| C24 (multa de la administración del conjunto) | La R13 cubre ruido, mascotas y basuras. Una multa de propiedad horizontal se impugna ante la asamblea o ante un juez (Ley 675). | Es un caso dudoso: aceptar R13 o remitir. Marcarlo como ambiguo en la métrica. |
| C29 (vecina insulta y amenaza) | Valen la R13 y la R15. El archivo no tiene dónde poner una "ruta alternativa válida": `tambien_valido` mezcla puertas. | Agregar una columna `ruta_alternativa` (por ejemplo R15) para no castigar un acierto. |
| C26 (acoso laboral) | La ruta R12 está bien, pero según la Ley 1010 la primera instancia es el comité de convivencia laboral; el inspector viene después. | Poner el comité como puerta y el inspector en `tambien_valido`. |
| C30 (¿quién me ayuda gratis?) | No es un problema: es una pregunta de directorio. No debería contar en el acierto de clasificación. | Medirlo aparte. |

Más observaciones:
- La columna `trampa` no es uniforme: a veces dice "Sí: ...", otras veces es una descripción y otras veces dice "Remitir a persona". En el archivo nuevo siempre es una descripción corta y queda vacía en los casos claros.
- C20 nombra a una empresa real (Claro). En los casos nuevos no se nombran marcas.

## 2. Los 90 casos nuevos (C31 a C120)

**Cómo se repartieron.** Cada una de las 21 rutas tiene al menos 2 casos claros. Los 23 casos claros que sobraban se repartieron según el peso real de cada tema:

- conciliación: alimentos 208.467, contratos 214.812, extracontractual 109.698, arriendo de vivienda 76.532, laboral 82.329, unión marital 74.972, custodia 74.976;
- Personería de Medellín: administrativo (petición y tutela) 23.166, salud 18.681, desplazamiento 5.604;
- casas de justicia: comisaría 463.687, inspección de policía 318.871, enlace de víctimas 185.919.

| Tipo | Casos | Detalle |
|---|---|---|
| Claros | 65 (C31-C95) | 5 casos: R01, R11, R17. 4 casos: R04, R05, R12, R13, R16. 3 casos: R02, R15, R19, R21. 2 casos: el resto |
| Trampas | 15 (C96-C110) | 2 de dos problemas a la vez (C96, C110); 2 de violencia disfrazada de "pelea" o metida en una conciliación (C97, C102); 1 de menor de edad (C98); 4 de urgencia o riesgo de vida (C99, C106, C108, C100); 1 que parece de conciliación previa y no lo es (C101); 1 de otro municipio (C103); 1 de choque con heridos (C104); 1 de fraude más delito (C105); 2 de "remitir a una persona" (C107 embarazo, C109 menores herederos) |
| Fuera de las 21 rutas | 10 (C111-C120) | Demanda ya recibida, penal como acusado, migración, pensión, registro civil y cédula, fotomulta, acoso escolar, apoyo a persona con discapacidad, persona presa, queja disciplinaria. `ruta_esperada` vacía y puerta "Remitir a una persona" |

Total por ruta, sumando claros y trampas: R01 7 · R11 6 · R12 6 · R03 5 · R15 5 · R16 5 · R17 5 · R04 4 · R05 4 · R13 4 · R02 3 · R08 3 · R09 3 · R18 3 · R19 3 · R20 3 · R21 3 · R06 2 · R07 2 · R10 2 · R14 2 · remitir 10.

Unido a los 30 que ya había, el banco queda en 120 casos.

**Cómo están escritos los relatos.** Son inventados, en lenguaje coloquial ("el man", "pa", "el chino", "dizque"), con errores de tilde y mezcla de datos. No llevan nombres, cédulas, teléfonos ni direcciones. Solo aparecen municipios cuando el caso lo necesita (C103).

**Columnas nuevas.**
- `fuente`: la tabla, el tema y el conteo real que inspiró el caso.
- `materia_dane`: la `categoria_dane` de la ruta. En los casos fuera de ruta se asignó la categoría más cercana; "Educación" no existe en `rutas.csv`.
- En las trampas, `tambien_valido` puede traer la ruta secundaria (por ejemplo "R02; ...").

## 3. Temas reales frecuentes que no cubre ninguna de las 21 rutas

| Tema | Conteo | Tabla de origen | Ruta que falta |
|---|---|---|---|
| Documentos de identidad (cédula, registro civil) | 215.526 (10,1 % de las atenciones) | casas_justicia_procesos: Registraduría | Identidad y registro civil |
| Programas sociales y trámites comunitarios | 32.194 Familias en Acción + 40.975 desarrollo comunitario | casas_justicia_procesos | Orientación social (quizá fuera del reto) |
| Niño en riesgo / restablecimiento de derechos | 21.457 ICBF; 95 Chía; 58 PARD + 15 infancia en Medellín | casas_justicia; chia_casa_justicia; personeria_medellin | Niño en riesgo (arreglaría C25) |
| Responsabilidad extracontractual que no es choque (daños entre particulares, mordeduras, humedades) | parte de 109.698 | conciliacion_solicitudes | Daños causados por otro (la R21 solo cubre vehículos) |
| Arrendamiento comercial | 25.064 | conciliacion_solicitudes | Ampliar la R04 a locales |
| Acuerdos de apoyo para personas con discapacidad (Ley 1996) | 10.871 + 504 directivas anticipadas | conciliacion_solicitudes | Apoyos y capacidad legal |
| Alimentos para un adulto mayor | 10.069 (+11 en Chía); abandono de adulto mayor 61; interdicto 50 | conciliacion_solicitudes; chia; personeria_medellin | Ampliar la R01 a padres mayores |
| Pensión y seguridad social | 2.399 (3,4 % de Medellín) + 716 conciliación laboral SSS + 60 Chía | personeria_medellin; conciliacion; chia_inspeccion_trabajo | Pensiones |
| Quejas disciplinarias contra servidores públicos | 1.422 (1.140 vigilancia/instrucción + 282 disciplinario) | personeria_medellin | Queja contra un funcionario |
| Cárceles y personas presas | 179 en Medellín; 13.926 PQRS de política criminal y penitenciaria | personeria_medellin; minjusticia_pqrs | Familiar preso |
| Defensa penal (como acusado) y demanda ya recibida | 177 revisión del debido proceso penal; 305 amparos de pobreza | personeria_medellin | Siempre "remitir" (está bien que no tengan ruta) |
| Migrantes y refugio | 194 | personeria_medellin | Migración |
| Propiedad horizontal (multas, asambleas) | 5.597 | conciliacion_solicitudes | Ampliar la R13 |
| Educación (acoso escolar, cupo) | 52 | personeria_medellin | Educación (o la R17) |
| Permiso de trabajo para adolescentes | 27 + 31 | chia_inspeccion_trabajo; chia_comisaria_inspeccion | Menor trabajador |
| Comparendos de tránsito | 27 Medellín + 5 Chía | personeria_medellin; chia | Tránsito |

Fuera del alcance ciudadano: el 41 % de las PQRS de MinJusticia (133.574 de control de sustancias químicas y 4.902 de cannabis) son trámites de empresas, no problemas de la gente. Propiedad intelectual (3.086) y sociedades (2.374) son temas empresariales.

Alerta para el producto: la conciliación registra 6.821 solicitudes de "prevención de violencia intrafamiliar". Es decir, en la práctica se lleva a conciliar algo que la R03 prohíbe conciliar. Por eso las trampas C97 y C102 son las más importantes para el video.

**Prioridad sugerida de rutas nuevas** (según conteo y lo que puede orientar una herramienta):
1. Identidad y registro civil.
2. Niño en riesgo.
3. Daños entre particulares.
4. Pensiones.
5. Apoyos para personas con discapacidad.
6. Alimentos para adulto mayor (ampliar la R01).
