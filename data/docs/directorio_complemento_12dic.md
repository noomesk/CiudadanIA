# Complemento del directorio de puertas (12-dic-2026)

Equipo CiudadanIA · reto MinJusticia "¿A qué puerta toco?"

Este trabajo deja dos archivos nuevos en `kit/justicia/` y no modifica `directorio_puertas.csv`:

| Archivo | Qué es | Filas |
|---|---|---|
| `sedes_por_localidad.csv` | Sedes exactas por localidad o comuna (Bogotá, Medellín y Cali) | 234 |
| `verificacion_muestra_directorio.csv` | Contraste de 25 municipios con las páginas oficiales .gov.co | 75 (25 municipios × 3 campos) |

---

## Tarea A: sedes por localidad o comuna

### Columnas

`codigo_dane, ciudad, localidad_o_comuna, tipo, nombre, direccion, telefono, correo, horario, fuente_url, fecha_dato, nota`

Se agregó la columna `nota` al final con observaciones (modalidad 24 horas, correcciones, avisos de dato viejo). Los valores de `tipo` son `inspeccion_policia`, `comisaria_familia`, `casa_justicia` y `personeria_local`.

### Cifras

| Ciudad | Inspecciones | Comisarías | Casas de justicia | Personerías locales | Fecha del dato |
|---|---|---|---|---|---|
| Bogotá (11001) | 60 sedes, que agrupan 209 despachos | 37 | 17 | 29 | 2026 |
| Medellín (05001) | 46 | 26 | 5 | no aplica | 12-dic-2026 |
| Cali (76001) | no incluidas | 11 | 3 | no aplica | 2022, dato viejo |

En Bogotá las 20 localidades tienen comisaría, personería local y al menos una casa de justicia o inspección. **Sumapaz es la única localidad sin inspección de policía en la capa de la Secretaría de Gobierno.** Para ese caso la herramienta debe mandar a la comisaría de Sumapaz (Nazareth, de jueves a domingo) o a la personería local, que atiende en el Centro de Usme.

### Fuentes

**Bogotá**

- **Inspecciones de policía.** Secretaría Distrital de Gobierno, servicio ArcGIS `mapas.gobiernobogota.gov.co/.../inspeccionpolicia/MapServer/0`, publicado en datosabiertos.bogota.gov.co (actualizado el 15-ene-2026).
  - Los 209 despachos se agruparon por localidad, dirección y tipo: inspecciones locales (1A, 1B…), de atención prioritaria (AP y APL) y de atención al ciudadano (AC).
  - Quedan dos filas "Distrital": los 61 despachos AP del Edificio Liévano y el Centro de Traslado por Protección, que atiende 24 horas.
  - La capa no trae teléfono.
- **Comisarías de familia.** Secretaría Distrital de Integración Social, servicio `geovisor.sdis.gov.co/.../Oferta_de_Servicios_Sociales/MapServer/1` (actualizado el 17-nov-2026). Trae dirección, teléfono con extensiones, correo institucional, horario y modalidad (diurna, semipermanente o 24 horas).
- **Casas de justicia.** Secretaría de Seguridad, Convivencia y Justicia, servicio `oaiee.scj.gov.co/.../EquipamientoPMSDSCJ/MapServer/14` (fecha de corte 30-jun-2026).
- **Personerías locales.** Página oficial `personeriabogota.gov.co/puntos-de-atencion`, consultada el 12-dic-2026: 29 puntos con dirección, teléfono, extensiones y correo. Los correos venían ocultos por un script antispam y se decodificaron.

**Medellín**

- Directorio oficial de sedes de la Alcaldía, `medellin.gov.co/es/sedes/?_sft_tipo_sede=...`, para inspecciones, comisarías y casas de justicia. Trae dirección, comuna o corregimiento, barrio y teléfono. La página se actualizó el 11-dic-2026.
- Las comisarías traen el correo institucional (comisariafamiliaN@medellin.gov.co).
- MEData ya no responde como API CKAN (ahora es un sitio Drupal), así que no se usó.

**Cali (opcional)**

- datos.cali.gov.co (CKAN): conjuntos "Comisarías de familia" y "Casas de justicia", publicados en 2022 y con datos de alrededor de 2018-2020.
- El de inspecciones (2018) no trae comuna ni nombre de sede, por eso no se incluyó.

### Ajustes y límites

- **Privacidad.**
  - La capa de inspecciones de Bogotá trae el nombre de cada inspector. Ese campo se excluyó en la consulta y se borró el archivo crudo.
  - Medellín publica un correo con nombre de funcionaria para la Comisaría Centro Administrativo. No se incluyó, y se anotó así en la columna `nota`.
- **Correcciones a la fuente.**
  - La Casa de Justicia Tunjuelito venía con el código de localidad 07 (Bosa). Se corrigió a Tunjuelito por su nombre y dirección.
  - La Casa de Justicia Potosí (registrada en 2025, estado de proyecto 01) traía el teléfono mal. Se le puso el contacto general de la Secretaría de Seguridad y se pide verificar que ya esté atendiendo.
- **Jurisdicción frente a sede física.**
  - La Comisaría La Candelaria queda físicamente en Santa Fe. Se asignó a La Candelaria porque esa es la localidad que atiende.
  - La personería de Sumapaz atiende en Usme.
  - En Medellín la comuna es la de la sede física. Varias inspecciones especializadas (protección animal, consumidor, permanencia) están en la comuna 4 pero atienden toda la ciudad.
- **Horarios.**
  - Medellín no publica el horario por sede en inspecciones ni comisarías.
  - Bogotá distingue la modalidad: las comisarías semipermanentes atienden hasta las 11:00 p. m. y Engativá 1 y CAPIV atienden 24 horas.
- **Ciudades pendientes.** No hubo tiempo para Barranquilla, Cartagena y Bucaramanga. En datos.gov.co Barranquilla solo tiene estadísticas de servicios de inspección, no directorio.

---

## Tarea B: verificación de una muestra del directorio

### Método

- **Muestra.** Se tomaron 25 municipios con `random.Random(2026)`, sin Bogotá ni Medellín, uno por departamento (25 departamentos distintos).
- **Cuotas por categoría.**
  - ESP 2 (Cartagena y Cali)
  - Categoría 1: 2 (Manizales y Armenia)
  - Categoría 2: 2 (Soledad y Sincelejo)
  - Categoría 4: 2
  - Categoría 5: 3
  - Categoría 6: 14
  - El directorio no tiene municipios de categoría 3.
- **Campos contrastados (3 por municipio).**
  - Dirección de la personería.
  - Correo de la personería.
  - Dirección de la comisaría. El directorio no tiene columna de correo para la comisaría, así que solo se contrasta la dirección.
- **Qué cuenta como verificación.** Solo cuentan sitios .gov.co de la alcaldía o de la personería. LegalApp, Facebook y la prensa quedaron solo como pistas.
- **Ejecución.** Cinco agentes revisaron los municipios en paralelo, uno por lote de 5. Se revisaron a mano dos hallazgos, Cartagena y Sincelejo.

### Resultados

| Campo | Coincide | Distinta | No se pudo verificar | Tasa de coincidencia (sobre verificables) |
|---|---|---|---|---|
| Dirección de la personería | 12 | 11 | 2 | 52 % (12/23) |
| Correo de la personería | 7 | 17 | 1 | 29 % (7/24) |
| Dirección de la comisaría | 7 | 7 | 11 | 50 % (7/14) |
| **Total** | **26** | **35** | **14** | **43 % (26/61); 35 % sobre los 75 campos** |

- Solo Cali coincide en los 3 campos. 20 de los 25 municipios tienen al menos un dato distinto.
- En los municipios grandes (categorías ESP, 1 y 2) se pudieron verificar los 18 campos y la mitad coincide (9/18). En los de categoría 4 a 6 coincide el 30 % de los campos (17/57) y 14 no se pudieron verificar.

### Patrones de error

1. **Correos de la personería viejos o no institucionales.** El directorio trae hotmail o gmail, o nada, mientras la personería ya publica un correo @<municipio>.gov.co. Pasa en Chámeza, Guamal, Manizales, Soledad, Sincelejo, Pinchote, Apía, Orito, Granada y Santa Rosalía. Es el dato más débil del directorio.
2. **Datos de la alcaldía en lugar de los de la personería.** Se repiten la dirección o el correo de la alcaldía, una herencia del SIGEP. Pasa en Pinchote, Rioblanco, Guamal, Uribia, Paipa, Montelíbano y Santa Rosalía.
3. **Sedes que se trasladaron.**
   - La Personería de Cartagena ya no está en Calle del Candilejo, sino en Pie de la Popa, Calle 30 No. 20C-14 (confirmado en su sitio).
   - La de Armenia está en Carrera 14 No. 21-14.
   - La de Manizales está en Calle 21 No. 23-22, Edificio Atlas.
   - En Sincelejo cambia la placa: 22-55 en vez de 22-25.
4. **Comisarías sin ficha propia.** En 11 municipios pequeños la alcaldía no publica la dirección de la comisaría. El directorio usa la del palacio municipal, que es plausible pero no consta.

### Recomendación para la herramienta

- **Advertencia al usuario.** Mostrar "verifica antes de ir" y dar como primera opción el teléfono o el sitio web oficial.
- **Fuente del correo.** Para el correo de la personería, preferir el dominio .gov.co de la personería. Una regla simple, `personeria@<municipio>-<departamento>.gov.co`, acertó en varios municipios, pero hay que probarla antes de usarla.
- **Correcciones.** Corregir en una capa aparte (no en `directorio_puertas.csv`) los municipios que salieron "distinta" en `verificacion_muestra_directorio.csv`.

### Límites de la verificación

- Es una muestra de 25 municipios: indica el orden de magnitud, no da un error exacto del directorio.
- Algunas páginas oficiales son viejas (El Copey 2017, Solita 2022, Montelíbano 2021).
- En Simijaca y Paipa la misma alcaldía publica dos direcciones distintas para la comisaría.
- Los correos con nombre de persona se registraron como "[correo personal omitido]".
