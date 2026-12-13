# Decisiones de contenido tomadas en el paquete (13-dic-2026)

El paquete está cerrado: estas decisiones ya están aplicadas en los datos. Si alguien del equipo quiere cambiar una, se edita la fuente en `fuentes/` y se vuelve a correr `construir_paquete.py`.

## Rutas
1. Remitir a una persona siempre que la ruta termine en demanda ante un juez.
2. Prioridad a las personas mayores en todos los temas de familia.
3. Niñas, niños y adolescentes heridos, en violencia o con documentos retenidos: ICBF y Línea 141.
4. Urgencia = la app muestra una línea (155, 123, 141, 165, 106) antes de la ruta. En violencia intrafamiliar se muestra la 155 aunque no haya peligro en ese momento.
5. Conciliación "no" en laboral significa "no es requisito"; si es opcional, lo dice el checklist.
6. Incapacidades (SSO04): primera puerta el empleador o la EPS; la Supersalud queda como vigilancia, porque no decide el pago.
7. Servicios públicos (SPD01 a SPD03): primero el reclamo a la empresa (Ley 142 de 1994 art. 152 y siguientes); la Superservicios después.
8. Garantía (COM01): primero el reclamo directo al vendedor, luego la SIC.
9. Agresión física en el trabajo (LAB02): ruta penal de lesiones (PEN02), no la de violencia sexual.
10. Desaparición (VIC03): una pregunta separa la desaparición en el conflicto armado (Unidad de Búsqueda) de las demás (Fiscalía).
11. Renta Ciudadana y Colombia Mayor (ADM07): Prosperidad Social, no la alcaldía.
12. Violencia intrafamiliar en territorio indígena (TR16): primero la autoridad indígena (Ley 1257 de 2008 art. 16; Constitución art. 246); la comisaría queda como alternativa.
13. Cuota de alimentos ya fijada (FAM01): se cobra sin volver a conciliar.
14. Divorcio sin acuerdo: se intenta la conciliación antes del juez, salvo violencia, domicilio desconocido o medidas cautelares (Ley 2220 de 2022 arts. 67 y 69).

## Códigos de entidad
- Sin código propio, se usan los más cercanos: Supersociedades (EMP, BAN o CRI según el caso), comité escolar de convivencia (CCV).
- En complejas, "JPAZ" es la Jurisdicción Especial para la Paz; "JEP" en la taxonomía es el Juzgado de ejecución de penas.

## Textos
- La app nunca califica los hechos: PEN01 describe la conducta ("provecho por medio de engaño") sin nombrarla como delito.
- Dos relatos de prueba cambiaron "culpa" por otra palabra (CP10c, CP22d).

## Normas
Solo se muestran al ciudadano las normas con `norma_verificada: true`, comprobadas en fuente oficial (Función Pública, SUIN-Juriscol, SUIT). La fuente queda en `norma_fuente`. Resultado del 13-dic: 1.041 de 1.046 pasos verificados; 31 citas se corrigieron (por ejemplo, consultorios jurídicos pasan a la Ley 2113 de 2021). Quedan ocultas 5: el certificado de alcaldía y de personería para baldíos (TR10) y la división por escritura pública (Código Civil). Las que no se pudieron comprobar siguen ocultas; la ruta se muestra igual.
