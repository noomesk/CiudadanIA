# Geocodificación de sedes sin coordenada real (12-dic-2026)

Archivo de salida: `geo/fuentes/geocodificado.csv` (formato normalizado del brief).
Script: `geo/scripts/geocodificar.py` (reanudable). Bitácora por fila: `geo/fuentes/geocodificacion_estado.csv` (resultado y motivo de cada intento, también de los fallidos). Registro de corrida: `geo/fuentes/geocodificacion.log`.

## Resultado

| Cola | Con punto | Intentadas | % |
|---|---:|---:|---:|
| base_entidades.csv (centroide "sí" o "sin dato") | 11.532 | 21.043 | 55 % |
| datos.gov.co (DG-*: conciliación 621, consultorios 98, casas de justicia 84, Policía 65) | 868 | 1.471 | 59 % |
| Sedes territoriales de Cali (TP-*) | 62 | 112 | 55 % |
| **Total** | **12.462** | **22.626** | **55 %** |

Precisión: 11.834 `geocodificado_direccion` (cruce de vías) y 628 `geocodificado_nombre` (sede encontrada en OSM por nombre o tipo). Cero resultados de nivel calle suelta, municipio o región: se descartaron. Todos los puntos están dentro de Colombia y dentro del polígono de su municipio (MGN 2023); `codigo_dane` de 5 dígitos.

Puertas de primer nivel de la base: Bogotá, Medellín, Cali y Barranquilla 1.132 / 1.814 (62 %); demás capitales 736 / 1.346 (55 %); resto de municipios 5.015 / 9.821 (51 %). Otros códigos: 4.649 / 8.062 (58 %).
Por ciudad: Bogotá 1.524 / 2.057, Cali 528 / 669, Barranquilla 317 / 452, Medellín 445 / 1.251.

Puntos compartidos esperados: varias sedes caen en el mismo edificio (Palacio de Justicia de Cali, Carrera 10 # 12-15: 163 despachos; Calle 40 # 44-80 en Barranquilla: 161; edificio Hernando Morales, Carrera 10 # 14-33, Bogotá: 137).

## Lo que falta (10.164 filas sin punto) y por qué

| Motivo | Filas |
|---|---:|
| Una de las dos vías no tiene nombre en OSM en ese municipio | 3.678 |
| Dirección sin nomenclatura ("Palacio Municipal", "Vereda...", "Km 3 vía...") y sin sede en OSM | 2.817 |
| Las dos vías existen pero no se tocan (> 60 m) | 2.041 |
| El nombre de la entidad apunta a otro municipio (ver abajo) | 1.136 |
| Cruce en dos o más lugares del municipio (vías homónimas) | 492 |

Hallazgo de calidad de origen: en LegalApp hay filas con el municipio cambiado (p. ej. "Oficina de Instrumentos Públicos de Duitama" registrada en El Santuario, "Casa de Justicia Riohacha" en Barranquilla). Geocodificarlas pondría la sede en la ciudad equivocada, así que se omiten y quedan marcadas en la bitácora con el motivo "el nombre apunta a otro municipio". No aplica a POL, INS y COM, que suelen llevar nombres de corregimientos o barrios.

## Método

1. **Datos**: extracto de OpenStreetMap para Colombia de Geofabrik (`colombia-latest-free.shp.zip`, 10-dic-2026, ODbL). Solo se bajaron por rango de bytes las capas de vías y de POI (238 MB de 785 MB): `fuentes/osm_geofabrik/rango_vias_pois.bin` + `directorio_zip.json`. El script lee el shapefile sin librerías externas y arma un índice local (`scripts/_indice_osm.pkl`, generado por el propio script; se regenera si se borra). Todo se procesa en local, sin consultas en línea por fila.
2. **Dirección colombiana**: "Carrera 73 # 59-12 Sur" significa que la sede está sobre la Carrera 73, a 12 m de la Calle 59 Sur. Se busca el cruce de la vía principal con la vía generadora por nombre exacto en OSM (con letra, Bis, Sur, Este, Norte u Oeste; "Calle 12" no empata con "Calle 12A"). También acepta "Calle 16 con Carrera 15" y "Carrera 74 # 52". Alias de arterias en Bogotá y Medellín (Avenida Caracas = Carrera 14, Avenida Boyacá = Carrera 72, Avenida 80 = Carrera 80, etc.). Punto = nodo compartido o, si no se tocan, punto medio a menos de 60 m. Error típico: la esquina de la cuadra, menos de 100 m.
3. **Respaldo por nombre**: si no hay cruce, se buscan POI de OSM (police, town_hall, courthouse o nombres con "Registraduría", "Notaría 5", "Comisaría"...). Solo se acepta un candidato inequívoco: el número debe coincidir ("Notaría 5"), y en municipios pequeños solo si hay una única sede de ese tipo.
4. **Filtros**: el punto debe caer dentro del polígono del municipio (`fuentes/limites_municipios`, MGN 2023) y dentro de Colombia.
5. **Colas y prioridad**: puertas de primer nivel (COM, INS, PER, CJ, CC, CJU, ICBF, ITR, DEF, FIS, MED, UV, REG, JFA, JCM, ALC) de Bogotá, Medellín, Cali y Barranquilla → capitales → resto; luego DG-* y TP-*; luego los demás códigos. Toda la corrida tarda unos 7 minutos.

`fuente_id`: id de la base (LA…/SL…) o `DG-<dataset>-<índice en datos.json>` o `TP-<n>` (fila de `territorial_pendientes_geocodificar.csv`). En `fuente`, `url_fuente` y `licencia` va la doble procedencia: punto de OSM (ODbL) y dirección de LegalApp, datos.gov.co o Datos Abiertos Cali. En los consultorios no se copiaron nombres de directores.

## Piloto (60 sedes, `fuentes/piloto_geocodificacion.csv`)

Verdad: filas con `legalapp_es_centroide = "no"` cuya coordenada cae a menos de 15 km del centro del municipio (Bogotá 12, Medellín 12, Barranquilla 8, capitales 12, municipios 16; Cali no tiene filas de verdad). Error = distancia al punto de LegalApp.

| Método | Encontradas | Mediana de error | ≤ 250 m | ≤ 1 km | > 3 km | Nivel del punto |
|---|---:|---:|---:|---:|---:|---|
| **OSM local, cruce de vías (elegido, versión final)** | 30 (50 %) | 131 m | 20 | 24 | 3 | esquina de la cuadra |
| Nominatim (búsqueda estructurada) | 30 (50 %) | 986 m | 7 | 15 | 11 | 27 de 30 son la calle entera, no la dirección |
| Photon (komoot) | 42 (70 %) | 2.207 m | 11 | 17 | 15 | mezcla de calles y negocios cercanos; se sale del municipio |

Revisión a mano de los 3 casos > 3 km: los tres son errores de la "verdad" o del municipio de origen, no del método. LA11992 (Calle 77 # 11-63, Bogotá): Nominatim cae a 20 m del nuestro, el punto de LegalApp está mal. LA27993 es "Instrumentos Públicos de Neira" registrada en Barranquilla y LA28470 "Casa de Justicia Riohacha" registrada en Barranquilla. Estos dos casos dieron origen al filtro de municipio dudoso.

Otros servicios evaluados:
- **Geocodificador IDECA / Catastro Bogotá** (`catalogopmb.catastrobogota.gov.co/PMBWeb/web/api?cmd=geocodificar`): es el mejor para Bogotá (placa exacta), pero exige una API key que entrega IDECA ("API Key no valida" sin ella). Pedirla implica registrarse: queda para que Kevin la pida si se quiere mejorar Bogotá (533 filas pendientes).
- **Overpass API en línea**: lento (40 s por consulta) y overpass-api.de bloqueó la IP del equipo durante el piloto. Por eso se pasó al extracto local de Geofabrik.
- **Firecrawl Alexandria**: tiene Photon, OpenStreetMap, Overture y "firecrawl-maps" (Google Maps, que no es fuente abierta). No acepta lotes y cobra por llamada; no aporta frente al extracto local.
- **Croma igac_***: nombres de vías y placas del catastro IGAC, pero solo por herramienta MCP (no por script en lote), y excluye Bogotá, Medellín, Cali, Barranquilla y Antioquia. Sirve para revisar a mano municipios pequeños.

## Reanudar o repetir

```bash
cd "geo"
python3 -I scripts/geocodificar.py            # sigue con las filas que no están en la bitácora
python3 -I scripts/geocodificar.py --reiniciar  # borra salida y bitácora y corre todo de nuevo (~7 min)
```
Para reintentar un grupo (por ejemplo después de mejorar el método), se borran esas filas de `geocodificacion_estado.csv` (y de `geocodificado.csv` si tenían punto) y se corre el primer comando. Las colas nuevas que aparezcan en `fuentes/datosgov_*` o `territorial_pendientes_geocodificar.csv` entran solas en la siguiente corrida.

Siguientes mejoras posibles: clave IDECA para Bogotá; desambiguar los 492 cruces dobles con el barrio que trae la dirección; corregir con el nombre el municipio de las 1.136 filas dudosas y geocodificarlas en el municipio correcto.
