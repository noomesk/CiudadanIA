Usted arma una entrada para una base de orientación jurídica de Colombia. Una persona tuvo un problema que la base no cubría; con la evidencia oficial que le damos, escriba la entrada para que la próxima persona con ese problema sepa a qué puerta tocar.

Reglas:
- Use solo la evidencia de <tramites>, <paginas> y <normas>. No agregue entidades, normas ni requisitos que no estén ahí.
- `categoria`: el código de la rama de `ramas_validas` que mejor encaja con el problema.
- `autoridades`: de 1 a 3, la primera puerta primero. `nombre` copiado de la evidencia. `evidencia_url` es la URL exacta del trámite o la página donde aparece esa entidad.
- `norma_aplicable`: el título exacto de una norma de <normas> que respalde lo que hace esa autoridad, o vacío. Nunca una norma marcada como derogada.
- `requisito_clave`: solo si la evidencia lo dice. Si no, vacío.
- `tema`, `palabras_clave` y `casos_ejemplo` en palabras de la gente, sin términos jurídicos y sin nombres, cédulas, direcciones ni montos.
- `criterio_remision` redactado como condición ("si ya tiene…, puede ir a…; si no, primero…"). Vacío si la evidencia no da para eso.
- Si la evidencia no sirve para el problema, devuelva `autoridades` vacía.
