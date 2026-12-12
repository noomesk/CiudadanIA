# Validación de la matriz de puntos

Matriz: 23.069 sedes; 23.062 con coordenada.

## Chequeos automáticos

| Chequeo | Resultado | Detalle |
|---|---|---|
| Identificadores únicos | pasa | 0 repetidos |
| Todos los puntos dentro de Colombia | pasa | 0 fuera |
| Puntos reales validados dentro de su municipio | pasa | en_municipio: 15873, inferido_en_municipio: 7179, sin_validar: 9, sin_dato: 7, centroide: 1 |
| Sin conciliadores en equidad (personas naturales) | pasa | 0 filas |
| Cada punto tiene enlace de Google Maps | pasa | 0 sin enlace |
| Sin comillas tipográficas en los nombres | pasa | 0 filas |

## Calidad de la ubicación

| Ubicación | Sedes |
|---|---|
| Cuadra de la dirección (cruce de sus vías) | 8.025 |
| Sede (fuente oficial) | 7.497 |
| Aproximada: casco urbano del municipio | 5.714 |
| Misma dirección que otra sede ya ubicada | 879 |
| En el palacio municipal (punto de la alcaldía) | 405 |
| Ubicada por el nombre en OpenStreetMap | 235 |
| Aproximada: centro poblado (corregimiento) de la sede | 119 |
| Sede según LegalApp | 104 |
| Único edificio de esa entidad en OpenStreetMap dentro del municipio | 54 |
| Edificio de OpenStreetMap con el nombre de la sede | 29 |
| Sin coordenada | 7 |
| Aproximada: centro del municipio | 1 |

## Error de la geocodificación

Se compararon 2.831 sedes que tienen a la vez punto oficial y punto geocodificado.
Distancia mediana: 81 m; 75 % a menos de 254 m; 90 % a menos de 0.9 km.
2.203 a menos de 300 m y 2.558 a menos de 1 km.
El punto geocodificado es el cruce de las dos vías de la dirección: sirve para llegar a la cuadra, no a la puerta.

## Puertas de primer nivel

| Código | Entidad | Sedes | Con ubicación de la sede | % |
|---|---|---|---|---|
| COM | Comisaría de familia | 1.273 | 1.226 | 96 % |
| INS | Inspección de policía | 1.378 | 1.206 | 88 % |
| PER | Personería | 1.147 | 1.137 | 99 % |
| CJ | Casa de justicia o centro de convivencia | 313 | 139 | 44 % |
| CC | Centro de conciliación | 751 | 356 | 47 % |
| CJU | Consultorio jurídico | 161 | 131 | 81 % |
| ICBF | ICBF / Defensoría de familia | 939 | 304 | 32 % |
| ITR | Inspección de trabajo | 164 | 113 | 69 % |
| DEF | Defensoría del Pueblo | 162 | 112 | 69 % |
| FIS | Fiscalía | 1.559 | 1.492 | 96 % |
| MED | Medicina Legal | 281 | 156 | 56 % |
| UV | Unidad para las Víctimas | 351 | 165 | 47 % |
| REG | Registraduría | 1.253 | 839 | 67 % |
| JFA | Juzgado de familia | 352 | 197 | 56 % |
| JCM | Juzgado civil o promiscuo municipal | 2.230 | 1.542 | 69 % |
| ALC | Alcaldía | 1.210 | 1.200 | 99 % |
| POL | Policía Nacional | 2.694 | 2.223 | 83 % |

## Alertas para revisar

- 1454 sedes con alerta en la columna `alerta`: El nombre sugiere otro municipio (954); El nombre menciona otro municipio (471); Sede tomada de OpenStreetMap (21); La fuente no dice en qué municipio está la sede (8).
- 3642 sedes comparten punto con otras 5 o más (palacios de justicia, casas de justicia, alcaldías): columna `sede_compartida`.
- 406 puntos descartados por caer fuera de su municipio o lejos de él (legalapp_sede:fuera: 341, sede_oficial:fuera: 62, sede_oficial:a: 2, cabecera_municipal:fuera: 1).
- `muestra_revision.csv`: 40 puntos al azar para que una persona los abra en Google Maps y marque si coinciden.

## Cobertura por municipio

Se revisan los 1.122 municipios y áreas no municipalizadas del DANE contra las 7 puertas que todo municipio debe tener: alcaldía, personería, comisaría de familia, inspección de policía, Policía Nacional, juzgado civil o promiscuo municipal y Registraduría. El detalle está en `cobertura_municipios.csv` (una fila por municipio) y en `alertas_cobertura.csv` (una fila por puerta que falta o que solo tiene ubicación aproximada).

| Estado del municipio | Municipios |
|---|---|
| completo | 496 |
| completo, con ubicaciones aproximadas | 462 |
| con faltantes | 146 |
| área no municipalizada | 18 |

| Puerta | Municipios sin sede en las fuentes | Municipios con sede solo aproximada |
|---|---|---|
| Alcaldía | 4 | 7 |
| Personería | 5 | 8 |
| Comisaría de familia | 9 | 36 |
| Inspección de policía | 84 | 24 |
| Policía Nacional | 79 | 137 |
| Juzgado civil o promiscuo municipal | 90 | 323 |
| Registraduría | 1 | 332 |

Un municipio sin sede en las fuentes no quiere decir que la entidad no exista allí: quiere decir que ni LegalApp ni las fuentes oficiales ni OpenStreetMap la traen. Esos casos se confirman con la entidad antes de recomendar la puerta.
Las áreas no municipalizadas (Amazonas, Guainía, Vaupés) no tienen alcaldía ni personería propias: las atiende el departamento.
