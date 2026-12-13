# ENTIAPP · Revisión de vacíos en los datos (12-dic-2026)

4 revisores independientes, en solo lectura: taxonomía y requisitos, ramas y submaterias, materias por entidad, directorio por municipio. No se cambió ningún dato. Los hallazgos graves se comprobaron a mano contra `taxonomia_submaterias.csv`.

| Revisión | Hallazgos | Bloquean la demo | Importantes | Mejoras | Detalle |
|---|---|---|---|---|---|
| Taxonomía y requisitos | 602 | 3 | 133 | 466 | `vacios_taxonomia.md` / `.csv` |
| Ramas y submaterias | 159 | 4 | — | — | `vacios_ramas_materias.md` / `.csv` |
| Materias por entidad | 78 | 6 | 31 | 41 | `vacios_materia_entidad.md` / `.csv` |
| Directorio por municipio | 5.761 | 13 | 1.138 | 4.610 | `vacios_directorio.md` / `.csv` |

## Aplicado (12-dic, noche; pendiente de visto bueno de Sharon)

En `kit/justicia/construir_taxonomia.py`, bloque "Revisión de vacíos". La taxonomía se regeneró, la matriz local se volvió a embeber y el acierto sigue igual (rama 97,5 %, submateria 89,2 %, puerta 87,5 %).

- **Punto 2:** PEN01 y CIV02 quedan en "depende". FAM06, FAM07, FAM09, AGR03, CIV07 y PEN05 siguen para revisión de Sharon.
- **Punto 3:** SSO03 tiene ahora como primera puerta a Colpensiones o el fondo privado (código nuevo COLP; el catálogo pasa a 40 entidades). La Superfinanciera pasa a las otras puertas.
- **Punto 4:** ADM03, si no hay acuerdo, va al juez civil o promiscuo municipal.
- **Punto 5:** sin cambio. Croma confirma la nota: la Ley 1949 de 2019 art. 6 (SIDN N39536) da a la Supersalud función de juez en los literales a) a f), y ninguno es el pago de incapacidades. La Supersalud queda como puerta de queja para que vigile a la EPS.
- **Punto 6:** las siglas no se renombraron, para no romper el backend a esta hora. La tabla de siglas repetidas y la regla de cruzar siempre con el campo quedaron en ENTREGA-EQUIPO-12dic.md, sección 10.
- **Punto 7:** PER y JCM quedan como respaldo en FAM01, FAM02, CIV01, CIV02, CIV04, CIV05, LAB01, LAB03, LAB04 y LAB05, con la frase para el ciudadano. Base: Ley 2220 de 2022 arts. 11, 12 y 13 (SIDN N53253), leídos en Croma.

Respaldo de los archivos anteriores: carpeta `antes_vacios` del scratchpad de la sesión.

## 1. Lo que bloquea la demo (arreglar antes de grabar)

1. **35 de 71 submaterias no tienen ruta (R01–R31): dicen "nueva".** Comprobado. Si el backend busca la puerta por `ruta_id`, esas 35 no devuelven nada. Arreglo: que el backend lea `primera_puerta_codigos` de la submateria y probar un relato por cada una. *Quién: Edwin.*
2. **Conciliar antes mal marcado en PEN01 y CIV02.** Comprobado: la columna dice "requisito" y la ficha de requisitos dice "Depende" (hurto con violencia y cobro con título ejecutivo van directo). Arreglo: pasar las dos a "depende". Revisar igual FAM06, FAM07, FAM09, AGR03, CIV07 y PEN05. *Quién: Sharon aprueba, datos aplica.*
3. **Pensión (SSO03) manda primero a la Superfinanciera.** Comprobado. Quien reconoce la pensión es Colpensiones o el fondo privado. Colpensiones tiene 152 sedes en `geo/base_entidades.csv` (código COLP), pero no está en el catálogo de 39 entidades. *Quién: Sharon + datos.*
4. **Corrección del registro civil (ADM03) manda al juez de familia.** Comprobado. Es el juez civil municipal (CGP art. 18 num. 6, Croma SIDN N5838). *Quién: Sharon.*
5. **Salud (SSO04) sigue con la Superintendencia de Salud como primera puerta,** aunque la nota corregida dice que la Supersalud no decide incapacidades como juez. *Quién: Sharon.*
6. **Códigos que chocan entre tablas:** CON es Consumo en la matriz y Constitucional en la taxonomía; COM es Comisaría y también la rama Consumidor; SSO es la rama Salud y, en `geo/`, la Superintendencia de Sociedades. Si la app cruza por código, mezcla materias. *Quién: Edwin y datos (renombrar con prefijo: R_ para ramas, E_ para entidades).*
7. **La primera puerta no existe en muchos municipios y la puerta de respaldo no está en los códigos.** Faltan ICBF y centro de conciliación en 790 municipios (FAM01, FAM02), centro y consultorio en 712 (CIV01, CIV02, CIV04, CIV05) e inspección de trabajo en 962 (laboral). La Ley 2220 arts. 11 a 13 (Croma SIDN N53253) da el respaldo: personero y juez civil o promiscuo municipal. Arreglo: agregar personería (PER) y juez municipal (JMU) como respaldo en esas submaterias. *Quién: Sharon aprueba, datos aplica.*
8. **Casos que confunden al clasificador:**
   - **Niño con violencia sexual en la casa.** Cabe en FAM03, FAM08 y PEN03, con puertas distintas; el agente ya falló el caso C98. Hace falta una regla fija: menor de 18 con violencia va a 141 y 123, más ICBF, Fiscalía y comisaría.
   - **Cerca o camino de una finca.** Cabe en POL02 y AGR03; falló en C16 y C72. Hay que fusionarlas o aceptar las dos.
9. **El acierto que irá al video está subestimado.** 10 etiquetas de casos son menos precisas que la respuesta del agente, y 7 de los 15 fallos de puerta son casos "remitir a una persona" mal calificados. Aceptar esas etiquetas sube el 89,2 % de submateria y el 87,5 % de puerta. *Quién: Sharon revisa la lista y datos recalcula.*
10. **Directorio.** Faltan dos municipios: San Andrés y Nuevo Belén de Bajirá. Hay 4 puertas sin ningún contacto: la comisaría de Riosucio y las personerías de Santa María (Huila), Providencia y Ricaurte (Nariño). Además, La Unión (Nariño) no tiene personería en ninguna fuente y hay 2 correos sin servidor. *Quién: sesión del mapa.*

## 2. Importante (si da el tiempo)

- **Verificación.** Solo 25 de 71 submaterias están "verificada"; 46 esperan visto bueno de Sharon. Fichas de requisitos: 39 en "sí", 29 en "parcial" y 3 en "no confirmado". Hay que decidir cuáles salen en la demo.
- **CIV03.** Su ficha está "no confirmado" y la Ley 2445 de 2025 no se ha leído; tiene 3 casos de prueba.
- **Filas retiradas.** Por PNT01, ADM04 y ADM05, la rama PNT se queda sin ficha útil; hoy esos casos van a "remitir a una persona".
- **Falta "si no hay acuerdo"** en 16 submaterias, 8 de ellas con casos de prueba.
- **Sin caso de prueba:** 33 submaterias. Diez se cierran reetiquetando 11 casos que esperan una submateria vieja.
- **Rama "ASESORIA".** El clasificador y el caso C30 la usan, pero no existe. El caso es "no tengo plata para un abogado". Propuesta: ASE01 transversal, que mande a consultorio jurídico y Defensoría del Pueblo.
- **Entidades competentes que faltan:**
  - LAB02: inspección de policía, conciliación y Procuraduría (Ley 1010 art. 9, SIDN N1864).
  - COM04: Superfinanciera cuando reporta un banco (Ley 1266 art. 17, SIDN N3924).
  - FAM03 y PEN03: ICBF cuando hay violencia sexual contra menores.
  - PEN01, PEN02 y PEN07: conciliación en los delitos querellables.
  - PNT01: INPEC. ADM04: Cancillería. COM06: Supersociedades.
- **Familia.** La matriz pone la comisaría como primera puerta en alimentos y custodia, y la taxonomía la deja como subsidiaria (Ley 2126 art. 5 par. 3, SIDN N52196). Manda la taxonomía; falta corregir la matriz.
- **Columna del juez de familia.** La matriz apunta a una columna con dato en 174 municipios; debe usar `puerta_familia_juzgado`, que lo tiene en 1.102.
- **Submaterias que más faltan, por demanda:**
  1. Tránsito separado de impuestos (DANE: 109,3 mil problemas).
  2. Desplazamiento forzado en los ejemplos de víctimas (265.778 atenciones en casas de justicia).
  3. Alimentos para padres mayores (SICAAC: 5.074).
  4. Pueblos indígenas, afro y rom (4.971 atenciones).
  5. Permiso de salida del país (SICAAC: 1.330).
  6. Acoso sexual fuera de la familia (Ley 2365 de 2024, SIDN N71062).
  7. Gota a gota y extorsión (GAULA, línea 165).
  8. Damnificados de emergencias.
  9. Queja contra un abogado o un juez.

## 3. Mejoras

- 42 submaterias tienen menos de 3 ejemplos, y 14 nombres de submateria y 6 de rama suenan a abogado. El CSV trae propuestas en lenguaje de la gente.
- CON02 y CON03 se pisan con ADM01, SSO01, AMB01 y POL03. Faltan reglas de desempate: casados o unión libre, corte del servicio por deuda o por falla, fraude o cuenta hackeada.
- 18 fichas traen siglas sin explicar. PEN01, PEN05, COM05 y ADM05 nombran la conducta: hay que reescribirlas solo con la vía, como pide la regla de no asesoría.
- 38 de 53 enlaces SUIT son coincidencia parcial.
- **Directorio:** 68 teléfonos inválidos, 483 correos en dominio personal y 138 direcciones inválidas o genéricas. Solo la comisaría trae horario. Las inspecciones vienen de LegalApp 2020.
- **`geo/` sabe más que el directorio:** tiene 130 centros de conciliación, 52 casas de justicia y 137 ICBF que el directorio no lista.

## 4. Lo que no es vacío (tranquilidad)

- Ningún municipio queda sin ninguna puerta: todos tienen al menos 3 de las 5 de último recurso (personería, alcaldía, juzgado municipal, comisaría e inspección) con contacto.
- Ninguna de las rutas R01 a R31 queda sin submateria.
- No hay comillas curvas en ningún archivo de cara al ciudadano.

## 5. Para Sharon (decisiones)

1. Aprobar "depende" en PEN01 y CIV02, y revisar las otras 6.
2. Cambiar la primera puerta de SSO03 (Colpensiones o fondo), SSO04 y ADM03.
3. Aprobar personería y juez municipal como puerta de respaldo donde no existe la primera.
4. Fusionar o no POL02 y AGR03, y aprobar la regla de menores con violencia sexual.
5. Aceptar o no las 10 etiquetas de casos.
6. Decidir qué submaterias sin verificar salen en la demo y cuáles nuevas entran antes de las 13:00.
7. Pendientes de rondas anteriores:
   - R20: el Decreto 902 de 1988 sigue sin aparecer en Croma.
   - R16 y R25.
   - R22, R23 y R31 con artículos sin leer.
   - R24, R28 y R29 sin revisar.

## Fuentes

Normas confirmadas en Croma: Ley 2220 de 2022 (SIDN N53253), CGP (N5838), Ley 2126 de 2021 (N52196), Ley 1010 de 2006 (N1864), Ley 1266 de 2008 (N3924), Ley 2365 de 2024 (N71062), Ley 1959 de 2019 (N39789) y Ley 1523 de 2012. Las demás normas propuestas quedaron marcadas "verificar" en los CSV.
