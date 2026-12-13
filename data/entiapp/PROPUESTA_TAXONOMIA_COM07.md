# Propuesta para la taxonomía de `apps/api`: COM07 y regla de alcance (13-dic-2026)

Responde al caso que detectó la curaduría: "quiero registrar la marca de mi emprendimiento de café" caía en Negocio propio (COM06) y recibía pasos de cobro de deudas y conciliación.

## 1. Regla de alcance (antes de clasificar)
Si el relato es un trámite sin conflicto ni derecho en juego, no se clasifica en ninguna submateria. Se responde con el mensaje de `alcance.json` y el enlace oficial del trámite:
- Registrar una marca: SIC, https://www.gov.co/ficha-tramites-y-servicios/T574 (Decreto 4886 de 2011 art. 1 num. 51).
- Patentar un invento: SIC, https://www.gov.co/ficha-tramites-y-servicios/T591.
- Inscribir una obra o un software: Dirección Nacional de Derecho de Autor, https://www.gov.co/ficha-tramites-y-servicios/T88 (Decreto 4835 de 2008 art. 1 num. 10).
- Crear una empresa: cámara de comercio.
Implementación de referencia: `Motor.alcance(relato)` en `motor_entiapp.py`.

## 2. Nueva submateria COM07 (solo si hay conflicto)
| campo | valor |
|---|---|
| id_submateria | COM07 |
| id_rama | COM |
| submateria | Uso de tu marca, invento u obra sin permiso |
| ejemplos | Otro negocio usa mi marca sin permiso; copiaron mi invento; usan mi canción o mi software sin permiso |
| primera_puerta_codigos | SIC (marca o invento) o DNDA (obra o software) |
| otras_puertas_codigos | CJU |
| conciliacion_previa | requisito, salvo que se pidan medidas cautelares |
| norma_base | Ley 1564 de 2012 art. 24 num. 3 lits. a y b; Decisión 486 de 2000 art. 154; Ley 23 de 1982 art. 9; Ley 2220 de 2022 arts. 67 y 68 |
| remitir_a_persona_si | Siempre |

Todas las normas están comprobadas en fuente oficial (SIDN N5838, Función Pública 66371, 66376 y 3431, PDF oficial de la Decisión 486 en comunidadandina.org). La ruta completa, con textos para el ciudadano, está en `situaciones.json` (COM07).
