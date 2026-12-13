"""Rol de la contraparte y nombres propios (fase 3, punto 1).

No se juzga a nadie por su identidad, pero el rol de la otra persona frente a quien consulta cambia la ruta: no es lo
mismo que amenace la expareja (comisaría) que un cobrador (deuda) o un grupo armado (GAULA). `detectar_rol` lo saca
del relato con palabras claras; si no, lo dice la extracción de Claude (`contraparte_rol`).

Los nombres propios NO se guardan ni se registran: `quitar_nombres` los cambia por el rol ("el vecino") o por
"esa persona" ANTES de que el relato pase por cualquier paso (modelo, Croma, turnos guardados, curaduría).
"""
from __future__ import annotations

import re

from app.utils.text import norm

# rol -> frases (sin tildes) que lo nombran. El orden importa: lo más específico primero.
ROLES: dict[str, list[str]] = {
    "grupo_armado": ["guerrilla", "guerrilleros", "paramilitares", "paras", "grupo armado", "grupos armados", "disidencias",
                     "bacrim", "clan del golfo", "eln", "farc", "los armados", "banda criminal", "combo", "pandilla"],
    "empleador": ["jefe", "jefa", "patron", "patrona", "empleador", "empleadora", "mi empresa", "donde trabajo",
                  "donde trabajaba", "el supervisor", "la supervisora"],
    "cobrador": ["cobrador", "cobradores", "casa de cobranza", "gota a gota", "prestamista", "agencia de cobro"],
    "banco": ["banco", "entidad financiera", "tarjeta de credito", "cooperativa", "financiera", "fintech"],
    "eps": ["eps", "ips", "hospital", "clinica"],
    "entidad_publica": ["alcaldia", "gobernacion", "registraduria", "dian", "colpensiones", "icbf", "inspeccion",
                        "secretaria de", "la policia", "un policia", "el policia", "una entidad", "la entidad",
                        "el gobierno", "el municipio"],
    "empresa": ["empresa", "almacen", "tienda", "operador", "aerolinea", "constructora", "aseguradora", "el negocio"],
    "trabajador": ["empleada domestica", "mi empleado", "mi empleada", "el trabajador que contrate", "el maestro de obra"],
    "arrendador": ["arrendador", "arrendadora", "dueno del apartamento", "duena del apartamento", "dueno de la casa",
                   "duena de la casa", "casero", "casera", "la inmobiliaria"],
    "arrendatario": ["arrendatario", "arrendataria", "inquilino", "inquilina", "el que me arrienda"],
    "expareja": ["expareja", "ex pareja", "exesposo", "exesposa", "ex esposo", "ex esposa", "exmarido", "exmujer",
                 "exnovio", "exnovia", "ex novio", "ex novia", "excompanero", "excompanera", "mi ex ", "el papa de mi hij",
                 "la mama de mi hij", "el papa de mis hij", "la mama de mis hij", "el padre de mi hij", "la madre de mi hij"],
    "pareja": ["esposo", "esposa", "marido", "mi mujer", "novio", "novia", "companero sentimental", "companera sentimental",
               "mi pareja", "mi companero", "mi companera"],
    "madre": ["mi mama", "mi madre", "mi mami", "mi amá"],
    "padre": ["mi papa", "mi padre", "mi papi", "mi apa"],
    "hijo": ["mi hijo", "mi hija", "mis hijos", "mis hijas"],
    "familiar": ["hermano", "hermana", "tio", "tia", "primo", "prima", "abuelo", "abuela", "suegro", "suegra", "cunado",
                 "cunada", "sobrino", "sobrina", "padrastro", "madrastra", "familiar", "mi familia"],
    "vecino": ["vecino", "vecina", "vecinos", "el de al lado", "conjunto", "administrador del edificio", "la administracion"],
    "socio": ["socio", "socia", "socios"],
    "comprador_vendedor": ["el que me vendio", "la que me vendio", "el vendedor", "la vendedora", "el comprador",
                           "la compradora", "me vendieron"],
    "desconocido_calle": ["un desconocido", "una desconocida", "un ladron", "unos ladrones", "me robaron", "me atracaron"],
    "conocido": ["un amigo", "una amiga", "un conocido", "una conocida", "un companero de trabajo", "una companera de trabajo",
                 "companero de clase", "companera de clase"],
}

# Cómo se nombra el rol en un texto en lugar del nombre propio.
ROL_TEXTO: dict[str, str] = {
    "grupo_armado": "el grupo armado", "cobrador": "el cobrador", "banco": "el banco", "eps": "la EPS",
    "entidad_publica": "la entidad", "empresa": "la empresa", "empleador": "el empleador", "trabajador": "el trabajador",
    "arrendador": "el arrendador", "arrendatario": "el arrendatario", "expareja": "mi expareja", "pareja": "mi pareja",
    "madre": "mi mamá", "padre": "mi papá", "hijo": "mi hijo o hija", "familiar": "mi familiar", "vecino": "el vecino",
    "socio": "el socio", "comprador_vendedor": "esa persona", "desconocido_calle": "esa persona", "conocido": "esa persona",
}
ROLES_VALIDOS = list(ROLES) + ["otro", "desconocido", "ninguno"]


def detectar_rol(texto: str) -> str | None:
    """El rol de la contraparte si el relato lo dice con palabras claras; None si no. Si hay varios, el que aparece
    primero ("mi vecino me amenaza con llamar a la policía" -> vecino)."""
    t = f" {' '.join(re.findall(r'[a-zñ0-9]+', norm(texto)))} "
    mejor: tuple[int, str] | None = None
    for rol, frases in ROLES.items():
        for f in frases:
            f = norm(f).strip()
            fin = "" if f.endswith("hij") else r"(?![a-zñ])"
            if (m := re.search(rf"(?<![a-zñ]){re.escape(f)}{fin}", t)) and (mejor is None or m.start() < mejor[0]):
                mejor = (m.start(), rol)
    return mejor[1] if mejor else None


# ---------------------------------------------------------------- Nombres propios
# Nombres frecuentes en Colombia: se reconocen también en minúscula (la voz llega sin mayúsculas) y al inicio de frase.
# Quedan fuera los que también son palabras comunes (luz, paz, rosa, dolores, sol, cruz, angel, victoria, mercedes…):
# esos solo cuentan con mayúscula en medio de la frase.
NOMBRES = set("""
juan jose luis carlos jorge andres camilo david daniel diego felipe fernando francisco gabriel german gustavo hector
hernan ivan jaime javier jhon john jhonatan julian julio leonardo manuel mario mauricio miguel nelson nicolas oscar
pablo pedro rafael ramiro ricardo roberto rodrigo ruben sebastian sergio william wilson yesid alejandro alexander
alvaro arturo cristian edgar eduardo edwin fabio freddy gilberto guillermo harold henry hugo humberto jairo jesus
jhony libardo orlando omar raul samuel santiago esteban mateo matias simon tomas emiliano brayan kevin estiven steven
maria ana carmen claudia diana gloria laura luisa marcela martha monica nancy patricia paola sandra sara sofia teresa
valentina yolanda adriana alejandra andrea angela beatriz carolina catalina cecilia daniela elizabeth erika fernanda
gabriela isabel jenny jennifer johana juliana karen lina liliana lorena lucia luz magdalena manuela margarita marisol
mariana natalia nelly olga paula piedad rocio rosario ruth silvia stella tatiana viviana ximena yaneth yenny yuli
yurani yuliana zulma camila valeria isabella mariajose
""".split())
_COMUNES_EN_MINUSCULA = {"luz", "rocio", "piedad", "rosario", "santiago", "simon", "jesus", "angela", "stella", "olga",
                         "isabel", "ruth", "sara", "mario", "pablo"}
# Palabras con mayúscula que no son nombres de personas (entidades, lugares, días, meses…).
_NO_NOMBRE = set(norm("""
Colombia Bogotá Medellín Cali Barranquilla Cartagena Cúcuta Bucaramanga Pereira Manizales Ibagué Pasto Neiva Villavicencio
Santa Marta Montería Valledupar Sincelejo Popayán Tunja Armenia Quibdó Riohacha Florencia Yopal Mocoa Leticia Arauca
Antioquia Cundinamarca Valle Atlántico Bolívar Santander Nariño Cauca Huila Tolima Meta Boyacá Caldas Risaralda Quindío
Córdoba Sucre Cesar Magdalena Guajira Chocó Caquetá Casanare Putumayo Amazonas Vichada Guaviare Vaupés Guainía Soacha
Bello Itagüí Envigado Soledad Palmira Buenaventura Tumaco Apartadó Turbo Girardot Zipaquirá Facatativá Fusagasugá Chía
Dios Señor Virgen Navidad Semana Santa Lunes Martes Miércoles Jueves Viernes Sábado Domingo Enero Febrero Marzo Abril
Mayo Junio Julio Agosto Septiembre Octubre Noviembre Diciembre EPS IPS DIAN ICBF SIC Sisbén Fiscalía Policía Comisaría
Defensoría Personería Procuraduría Contraloría Registraduría Juzgado Corte Constitución Ley Decreto Código Gobierno Estado
Nación Ejército Gaula Alcaldía Gobernación Secretaría Notaría Inspección Superintendencia Colpensiones Porvenir Protección
Sura Sanitas Compensar Coomeva Famisanar Salud Total Nueva Bancolombia Davivienda Bogotá Occidente Popular AV Villas BBVA
Nequi Daviplata Claro Movistar Tigo WOM ETB Éxito Olímpica Falabella Rappi Uber Didi Avianca Ecopetrol Codensa Enel
Vanti EPM Emcali Acueducto Transmilenio SOAT RUNT SIMIT Whatsapp WhatsApp Facebook Instagram Google Internet Hola Buenas
Buenos Gracias Por Favor Ayuda Necesito Tengo Quiero Mi Me El La Los Las Un Una Yo Él Ella Ellos Usted Señora Señorita
Don Doña Doctor Doctora Sumercé Ya Hace Desde Hasta Pero Porque Cuando Donde Que Qué Cómo Cuál Hoy Ayer Mañana Ahora
""".lower()).split())
_SEÑAS = re.compile(r"\b(se llama|llamado|llamada|de nombre|el senor|la senora|don|dona|mi vecino|mi vecina|mi jefe|mi jefa|"
                    r"mi ex|mi expareja|mi esposo|mi esposa|mi novio|mi novia|el arrendador|la arrendadora)\s+$")
_PALABRA = re.compile(r"[A-Za-zÁÉÍÓÚÑÜáéíóúñü]+")


def _es_nombre(palabra: str, antes: str, inicio_frase: bool) -> bool:
    n = norm(palabra)
    if n in _NO_NOMBRE or len(n) < 3 or palabra.isupper():
        return False
    mayuscula = palabra[0].isupper()
    if n in NOMBRES and (mayuscula or n not in _COMUNES_EN_MINUSCULA):
        return True
    if not mayuscula:
        return False
    if _SEÑAS.search(norm(antes)):
        return True  # "se llama Wilmer", "mi vecino Yeferson"
    if inicio_frase:
        return False  # una palabra con mayúscula al inicio de frase casi siempre no es un nombre
    # En medio de la frase, con mayúscula y sin artículo o preposición de lugar delante: muy probablemente un nombre.
    return not re.search(r"\b(el|la|los|las|del|al|en|de|banco|eps|empresa|barrio|vereda|calle|carrera|municipio|"
                         r"conjunto|colegio|universidad|hospital|clinica)\s+$", norm(antes))


def quitar_nombres(texto: str, rol: str | None = None) -> str:
    """Cambia los nombres propios de personas por el rol o por "esa persona". El resto del texto queda igual."""
    if not texto:
        return texto
    reemplazo = ROL_TEXTO.get(rol or "", "esa persona")
    out, i, previo_nombre = [], 0, False
    for m in _PALABRA.finditer(texto):
        antes = texto[max(0, m.start() - 30):m.start()]
        inicio = not texto[:m.start()].strip() or bool(re.search(r"[.!?¿¡\n:]\s*$", texto[:m.start()]))
        if _es_nombre(m.group(0), antes, inicio):
            hueco = texto[i:m.start()]
            if previo_nombre and not hueco.strip():  # "Juan Carlos Pérez": un solo reemplazo
                i = m.end()
                continue
            # "mi vecino Juan" -> "mi vecino": el rol ya está dicho
            out.append(hueco)
            if not _SEÑAS.search(norm(antes)):
                out.append(reemplazo)
            elif out and out[-1].endswith(" "):
                out[-1] = out[-1][:-1]
            i, previo_nombre = m.end(), True
            continue
        previo_nombre = False
    out.append(texto[i:])
    limpio = "".join(out)
    # "Mi expareja se llama Wilmer y me amenaza" -> "Mi expareja me amenaza"
    limpio = re.sub(r",?\s*\b(se llama|llamad[oa]|de nombre)\b\s*,?\s*(y\s+)?", " ", limpio)
    return re.sub(r"[ \t]{2,}", " ", limpio).strip()


def tiene_nombres(texto: str) -> bool:
    return quitar_nombres(texto) != re.sub(r"[ \t]{2,}", " ", texto or "").strip()
