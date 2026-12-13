# Validación de la matriz de puntos

Matriz: 25.208 sedes; 25.201 con coordenada.

## Chequeos automáticos

| Chequeo | Resultado | Detalle |
|---|---|---|
| Identificadores únicos | pasa | 0 repetidos |
| Todos los puntos dentro de Colombia | pasa | 0 fuera |
| Puntos reales validados dentro de su municipio | pasa | en_municipio: 19353, inferido_en_municipio: 5837, sin_validar: 9, sin_dato: 7, centroide: 1, cerca_del_centro: 1 |
| Sin conciliadores en equidad (personas naturales) | pasa | 0 filas |
| Cada punto tiene enlace de Google Maps | pasa | 0 sin enlace |
| Sin comillas tipográficas en los nombres | pasa | 0 filas |

## Calidad de la ubicación

| Ubicación | Sedes |
|---|---|
| Sede (fuente oficial) | 13.108 |
| Cuadra de la dirección (cruce de sus vías) | 5.922 |
| Aproximada: casco urbano del municipio | 4.470 |
| Misma dirección que otra sede ya ubicada | 976 |
| Ubicada por el nombre en OpenStreetMap | 221 |
| En el palacio municipal (punto de la alcaldía) | 212 |
| Aproximada: centro poblado (corregimiento) de la sede | 149 |
| Sede según LegalApp | 101 |
| Único edificio de esa entidad en OpenStreetMap dentro del municipio | 21 |
| Edificio de OpenStreetMap con el nombre de la sede | 20 |
| Sin coordenada | 7 |
| Aproximada: centro del municipio | 1 |

## Error de la geocodificación

Se compararon 5.297 sedes que tienen a la vez punto oficial y punto geocodificado.
Distancia mediana: 76 m; 75 % a menos de 265 m; 90 % a menos de 1.1 km.
4.044 a menos de 300 m y 4.722 a menos de 1 km.
El punto geocodificado es el cruce de las dos vías de la dirección: sirve para llegar a la cuadra, no a la puerta.

## Puertas de primer nivel

| Código | Entidad | Sedes | Con ubicación de la sede | % |
|---|---|---|---|---|
| COM | Comisaría de familia | 1.274 | 1.226 | 96 % |
| INS | Inspección de policía | 1.379 | 1.207 | 88 % |
| PER | Personería | 1.147 | 1.137 | 99 % |
| CJ | Casa de justicia o centro de convivencia | 313 | 139 | 44 % |
| CC | Centro de conciliación | 730 | 336 | 46 % |
| CJU | Consultorio jurídico | 162 | 132 | 81 % |
| ICBF | ICBF / Defensoría de familia | 937 | 304 | 32 % |
| ITR | Inspección de trabajo | 164 | 112 | 68 % |
| DEF | Defensoría del Pueblo | 162 | 112 | 69 % |
| FIS | Fiscalía | 1.557 | 1.497 | 96 % |
| MED | Medicina Legal | 305 | 274 | 90 % |
| UV | Unidad para las Víctimas | 351 | 165 | 47 % |
| REG | Registraduría | 1.247 | 832 | 67 % |
| JFA | Juzgado de familia | 400 | 369 | 92 % |
| JCM | Juzgado civil o promiscuo municipal | 2.470 | 2.368 | 96 % |
| ALC | Alcaldía | 1.212 | 1.202 | 99 % |
| POL | Policía Nacional | 2.911 | 2.308 | 79 % |

## Alertas para revisar

- 1433 sedes con alerta en la columna `alerta`: El nombre sugiere otro municipio (932); El nombre menciona otro municipio (482); Sede tomada de OpenStreetMap (11); La fuente no dice en qué municipio está la sede (8).
- 4387 sedes comparten punto con otras 5 o más (palacios de justicia, casas de justicia, alcaldías): columna `sede_compartida`.
- 459 puntos descartados por caer fuera de su municipio o lejos de él (legalapp_sede:fuera: 340, sede_oficial:fuera: 113, sede_oficial:a: 2, geocodificado_direccion:fuera: 2, cabecera_municipal:fuera: 2).
- `muestra_revision.csv`: 40 puntos al azar para que una persona los abra en Google Maps y marque si coinciden.

## Cobertura por municipio

Se revisan los 1.122 municipios y áreas no municipalizadas del DANE contra las 7 puertas que todo municipio debe tener: alcaldía, personería, comisaría de familia, inspección de policía, Policía Nacional, juzgado civil o promiscuo municipal y Registraduría. El detalle está en `cobertura_municipios.csv` (una fila por municipio) y en `alertas_cobertura.csv` (una fila por puerta que falta o que solo tiene ubicación aproximada).

| Estado del municipio | Municipios |
|---|---|
| completo | 654 |
| completo, con ubicaciones aproximadas | 364 |
| con faltantes | 86 |
| área no municipalizada | 18 |

| Puerta | Municipios sin sede en las fuentes | Municipios con sede solo aproximada |
|---|---|---|
| Alcaldía | 4 | 7 |
| Personería | 5 | 8 |
| Comisaría de familia | 9 | 36 |
| Inspección de policía | 83 | 24 |
| Policía Nacional | 3 | 172 |
| Juzgado civil o promiscuo municipal | 1 | 30 |
| Registraduría | 0 | 334 |

Un municipio sin sede en las fuentes no quiere decir que la entidad no exista allí: quiere decir que ni LegalApp ni las fuentes oficiales ni OpenStreetMap la traen. Esos casos se confirman con la entidad antes de recomendar la puerta.
Las áreas no municipalizadas (Amazonas, Guainía, Vaupés) no tienen alcaldía ni personería propias: las atiende el departamento.
