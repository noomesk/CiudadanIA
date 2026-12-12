# Tutelas de la Corte Constitucional 2025-2026 por submateria

**Fuente:** relatoría de la Corte Constitucional (corteconstitucional.gov.co/relatoria), consultada con Croma, herramienta `corte_constitucional_rulings_search`, filtros `type=T` y `year=2025` / `year=2026`. Datos con fecha de corte (`as_of`) 2026-12-12. La clasificación por submateria es nuestra: sale del tema, el resumen y la parte resolutiva de cada sentencia (primero por palabras clave y luego revisada a mano, una por una).

## Total revisado

- **599 sentencias T**: 361 de 2025 y 238 de 2026 (la más reciente es la T-409/26, del 7-dic-2026).
- Se asignaron 515 a alguna de nuestras submaterias. Las otras 84 quedaron en "otra": concursos de méritos y traslados de servidores públicos, consulta previa, moderación de contenidos en plataformas, tutelas contra fallos civiles o disciplinarios sin una submateria equivalente, entre otros temas.
- Archivos: `tutelas_por_submateria.csv` (conteo de las 71 submaterias más "otra") y `tutelas_anclas.csv` (86 sentencias ancla para 48 submaterias).

## Top 10 submaterias

| # | Submateria | 2025 | 2026 | Total | % de 599 |
|---|---|---|---|---|---|
| 1 | SSO01 Servicios de salud negados o demorados | 59 | 34 | 93 | 15,5 |
| 2 | SSO03 Pensión | 49 | 28 | 77 | 12,9 |
| 3 | LAB05 Estabilidad reforzada | 37 | 13 | 50 | 8,3 |
| 4 | ADM08 Colegio y matoneo (educación) | 24 | 24 | 48 | 8,0 |
| 5 | FAM03 Violencia en la familia | 16 | 5 | 21 | 3,5 |
| 6 | VIC04 Amenazas a líderes (UNP) | 11 | 9 | 20 | 3,3 |
| 7 | ADM04 Migrantes | 13 | 4 | 17 | 2,8 |
| 7 | ADM06 Daño causado por el Estado | 13 | 4 | 17 | 2,8 |
| 9 | CON01 Discriminación | 9 | 7 | 16 | 2,7 |
| 10 | PNT01 Derechos de la persona presa | 8 | 6 | 14 | 2,3 |

## 3 cifras para un video de 2 minutos

1. **Casi 3 de cada 10 tutelas que revisó la Corte son por salud o pensión**: 170 de 599 (28,4 %), es decir 93 de salud (SSO01) y 77 de pensión (SSO03).
   Fuente: Corte Constitucional, sentencias T de 2025 y 2026 en la relatoría, vía Croma (`corte_constitucional_rulings_search`, type=T, year=2025 y 2026, as_of 2026-12-12); clasificación propia en `tutelas_por_submateria.csv`.
2. **En 1 de cada 4 casos, cuando la Corte decidió ya era tarde o el problema ya se había resuelto**: 140 de 599 (23,4 %) mencionan "carencia actual de objeto" en el resumen o en la decisión. Esa figura cubre el hecho superado, el daño consumado y la situación sobreviniente.
   Fuente: la misma consulta. Es un conteo por texto de los campos `summary` y `decision`, y puede incluir casos donde la carencia fue solo parcial.
3. **50 tutelas (8,3 %) son de personas despedidas estando protegidas**: embarazo o lactancia, salud o prepensión (LAB05). En la T-489/25 la Corte declaró sin efecto despidos de trabajadoras embarazadas que no contaban con autorización del inspector de trabajo: la Inspección de Trabajo es la primera puerta.
   Fuente: la misma consulta; sentencia T-489/25 (https://www.corteconstitucional.gov.co/relatoria/2025/T-489-25.htm).

Dato de apoyo: 101 de las 599 (16,9 %) son tutelas contra providencias judiciales. En 67 el texto asocia la improcedencia (de la Corte o de los jueces de instancia) a la subsidiariedad, es decir, había otro camino.

## Advertencias

- Croma devuelve 361 sentencias T de 2025. Puede que no sean todas las que profirió la Corte ese año; las cifras valen sobre lo publicado en la relatoría que devuelve la herramienta.
- Cada sentencia se cuenta una sola vez, por su tema principal, aunque acumule varios expedientes.
- Las sentencias de revisión son una muestra que la Corte selecciona, no el total de tutelas del país.
