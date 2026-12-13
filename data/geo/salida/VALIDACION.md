# Validación de la matriz de puntos

Matriz: 25.511 sedes; 25.504 con coordenada.

## Chequeos automáticos

| Chequeo | Resultado | Detalle |
|---|---|---|
| Identificadores únicos | pasa | 0 repetidos |
| Todos los puntos dentro de Colombia | pasa | 0 fuera |
| Puntos reales validados dentro de su municipio | pasa | en_municipio: 20019, inferido_en_municipio: 5473, sin_validar: 9, sin_dato: 7, cerca_del_centro: 2, centroide: 1 |
| Sin conciliadores en equidad (personas naturales) | pasa | 0 filas |
| Cada punto tiene enlace de Google Maps | pasa | 0 sin enlace |
| Sin comillas tipográficas en los nombres | pasa | 0 filas |

## Calidad de la ubicación

| Ubicación | Sedes |
|---|---|
| Sede (fuente oficial) | 13.811 |
| Cuadra de la dirección (cruce de sus vías) | 5.941 |
| Aproximada: casco urbano del municipio | 3.837 |
| Misma dirección que otra sede ya ubicada | 1.152 |
| En el palacio municipal (punto de la alcaldía) | 236 |
| Aproximada: centro poblado (corregimiento) de la sede | 195 |
| Ubicada por el nombre en OpenStreetMap | 194 |
| Sede según LegalApp | 79 |
| Único edificio de esa entidad en OpenStreetMap dentro del municipio | 33 |
| Edificio de OpenStreetMap con el nombre de la sede | 25 |
| Sin coordenada | 7 |
| Aproximada: centro del municipio | 1 |

## Error de la geocodificación

Se compararon 5.688 sedes que tienen a la vez punto oficial y punto geocodificado.
Distancia mediana: 76 m; 75 % a menos de 269 m; 90 % a menos de 1.4 km.
4.330 a menos de 300 m y 5.028 a menos de 1 km.
El punto geocodificado es el cruce de las dos vías de la dirección: sirve para llegar a la cuadra, no a la puerta.

## Puertas de primer nivel

| Código | Entidad | Sedes | Con ubicación de la sede | % |
|---|---|---|---|---|
| COM | Comisaría de familia | 1.329 | 1.257 | 95 % |
| INS | Inspección de policía | 1.490 | 1.272 | 85 % |
| PER | Personería | 1.151 | 1.140 | 99 % |
| CJ | Casa de justicia o centro de convivencia | 306 | 192 | 63 % |
| CC | Centro de conciliación | 730 | 336 | 46 % |
| CJU | Consultorio jurídico | 162 | 132 | 81 % |
| ICBF | ICBF / Defensoría de familia | 578 | 358 | 62 % |
| ITR | Inspección de trabajo | 171 | 117 | 68 % |
| DEF | Defensoría del Pueblo | 188 | 140 | 74 % |
| FIS | Fiscalía | 1.557 | 1.497 | 96 % |
| MED | Medicina Legal | 305 | 274 | 90 % |
| UV | Unidad para las Víctimas | 611 | 352 | 58 % |
| REG | Registraduría | 1.266 | 833 | 66 % |
| JFA | Juzgado de familia | 411 | 382 | 93 % |
| JCM | Juzgado civil o promiscuo municipal | 2.493 | 2.370 | 95 % |
| ALC | Alcaldía | 1.215 | 1.205 | 99 % |
| POL | Policía Nacional | 2.887 | 2.240 | 78 % |

## Alertas para revisar

- 640 sedes con alerta en la columna `alerta`: El nombre sugiere otro municipio (367); El nombre menciona otro municipio (260); La fuente no dice en qué municipio está la sede (8); Sede tomada de OpenStreetMap (5).
- 4533 sedes comparten punto con otras 5 o más (palacios de justicia, casas de justicia, alcaldías): columna `sede_compartida`.
- 456 puntos descartados por caer fuera de su municipio o lejos de él (legalapp_sede:fuera: 270, sede_oficial:fuera: 147, geocodificado_direccion:fuera: 23, geocodificado_nombre:fuera: 11, sede_oficial:a: 2, cabecera_municipal:fuera: 3).
- `muestra_revision.csv`: 40 puntos al azar para que una persona los abra en Google Maps y marque si coinciden.

## Cobertura por municipio

Se revisan los 1.122 municipios y áreas no municipalizadas del DANE contra las 7 puertas que todo municipio debe tener: alcaldía, personería, comisaría de familia, inspección de policía, Policía Nacional, juzgado civil o promiscuo municipal y Registraduría. El detalle está en `cobertura_municipios.csv` (una fila por municipio) y en `alertas_cobertura.csv` (una fila por puerta que falta o que solo tiene ubicación aproximada).

| Estado del municipio | Municipios |
|---|---|
| completo | 688 |
| completo, con ubicaciones aproximadas | 411 |
| área no municipalizada | 18 |
| con faltantes | 5 |

| Puerta | Municipios sin sede en las fuentes | Municipios con sede solo aproximada |
|---|---|---|
| Alcaldía | 0 | 8 |
| Personería | 1 | 9 |
| Comisaría de familia | 1 | 35 |
| Inspección de policía | 2 | 49 |
| Policía Nacional | 2 | 175 |
| Juzgado civil o promiscuo municipal | 0 | 32 |
| Registraduría | 0 | 333 |

Un municipio sin sede en las fuentes no quiere decir que la entidad no exista allí: quiere decir que ni LegalApp ni las fuentes oficiales ni OpenStreetMap la traen. Esos casos se confirman con la entidad antes de recomendar la puerta.
Las áreas no municipalizadas (Amazonas, Guainía, Vaupés) no tienen alcaldía ni personería propias: las atiende el departamento.
