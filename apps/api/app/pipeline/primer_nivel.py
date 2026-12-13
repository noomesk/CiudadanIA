"""Capa de primer nivel de atención: qué hacer con cada mensaje ANTES de armar una ruta.

Cada turno registra la regla en el evento anonimizado (`primer_nivel` y `rules_applied` "primer_nivel:<regla>").

Reglas base (fase 2):
1. **Ruta solo con problema claro.** Sin un problema (saludo, "necesito ayuda", pruebas, ruido) NO hay ruta, ni
   tarjeta, ni Croma: una respuesta breve en tú que invita a contar qué pasó. Respaldo determinista + la extracción
   de Claude (`problema_claro`, `tipo_mensaje`) en mensajes cortos.
2. **Violencia contra la persona: siempre.** Gana sobre todo. Peligro en curso -> tarjeta de emergencia
   (`proteccion_urgente`). Violencia sin peligro en curso -> ruta sin preguntas y siempre con líneas (`proteccion`).
3. **Si la base no basta, ir a Croma** (`croma`, ver orchestrator).

Fase 3 (Edwin, 13-dic):
- Saludos robustos ("hol1", "Hola!", "holaa", con emojis o por voz): primera vez "Hola, ¿en qué te puedo ayudar?",
  después "Hola, sigo aquí para ayudarte." (`saludo`). Temas ajenos (clima, chistes…): respuesta breve que reconduce
  (`ajeno`).
- Mecanismos ("¿qué es una tutela?", derecho de petición, habeas data…): información, no ruta (`mecanismo`).
- "Necesito un abogado gratis" / "asesoría jurídica": es una necesidad en sí misma: tarjeta de ayuda gratuita
  (ASESORIA) con fuentes y sede (`abogado_gratis`).
- Grupos armados (vacunas, extorsión, amenazas, desplazamiento): ruta del caso + siempre líneas 123 y 165, sin
  cortar; con peligro en curso, primero las líneas y luego la ruta (`proteccion` con `armado=True`).
- Amenaza o acoso sin contexto ("me amenazan"): se pregunta quién y por qué, con las líneas a la vista
  (`amenaza_sin_contexto`).

Nada de derecho se decide aquí: solo si hay un relato que orientar, si hay que proteger primero o si basta informar.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml

from app.pipeline import contraparte, triage
from app.schemas.models import TriageResult
from app.utils.text import norm

Regla = Literal["proteccion_urgente", "proteccion", "amenaza_sin_contexto", "saludo", "ajeno", "mecanismo",
                "abogado_gratis", "vago", "sin_sentido", "vago_llm", "ajeno_llm", "relato"]

AVISO = "Te oriento sobre a dónde ir; no soy un abogado ni doy asesoría jurídica."
SALUDO_PRIMERO = "Hola, ¿en qué te puedo ayudar?"
SALUDO_OTRA_VEZ = "Hola, sigo aquí para ayudarte."
INVITACION = "Si quieres, cuéntame qué pasó y con quién, y te digo a dónde ir."

# Las preguntas en tú (trato por defecto).
PREGUNTA: dict[str, str] = {
    "saludo": SALUDO_PRIMERO,
    "vago": "¿Qué pasó y con quién tienes el problema? Cuéntamelo con tus palabras y te digo a dónde ir.",
    "vago_llm": "¿Qué pasó y con quién tienes el problema? Cuéntamelo con tus palabras y te digo a dónde ir.",
    "sin_sentido": "¿Me cuentas con tus palabras qué pasó y con quién tienes el problema?",
    "ajeno": ("Yo te oriento cuando tienes un problema con otra persona o con una entidad: a dónde ir, qué llevar y "
              "dónde queda. Si tienes uno, cuéntame qué pasó."),
    "ajeno_llm": ("Yo te oriento cuando tienes un problema con otra persona o con una entidad: a dónde ir, qué llevar y "
                  "dónde queda. Si tienes uno, cuéntame qué pasó."),
    "amenaza_sin_contexto": ("Si estás en peligro ahora, llama a la línea 123. Para orientarte bien: ¿quién te hace esto "
                             "y qué pasó antes (una deuda, un lindero, una herencia, un despido u otra cosa)?"),
}
CONTRAPARTE_Q = "¿Qué relación tiene esa persona contigo?"

# ---------------------------------------------------------------- Normalización robusta (tipeo, emojis, voz)
_LEET = str.maketrans({"1": "i", "0": "o", "3": "e", "4": "a", "@": "a", "$": "s"})


def suave(palabra: str) -> str:
    """Forma "fonética" para comparar con errores de tipeo: holaaa=hola=ola, kiero=quiero, nesesito=necesito."""
    w = norm(palabra).translate(_LEET) if not palabra.isdigit() else palabra
    w = re.sub(r"(.)\1+", r"\1", w)                   # holaaa -> hola, buenass -> buenas
    w = w.replace("qu", "k").replace("h", "")
    w = re.sub(r"c(?=[ei])", "s", w).replace("z", "s").replace("c", "k").replace("v", "b").replace("y", "i")
    return w


def _palabras(texto: str) -> list[str]:
    """Palabras normalizadas; los emojis y signos se descartan (llegan por voz o desde el teclado del celular)."""
    return re.findall(r"[a-zñ0-9@$]+", norm(texto))


def _set(texto: str) -> set[str]:
    return {suave(w) for w in texto.split()}


# Saludos, cortesía y relleno: un mensaje hecho solo de esto no cuenta nada.
_SALUDO = _set("""hola holi ola buenas buenos buen dia dias tardes noches saludos hey ey que tal como estas esta va
gracias ok okay listo si no bueno prueba probando test hello hi alo quiubo quibo qhubo q mas pues usted tu sumerce
doctor doctora senor senora senorita por favor porfa porfavor y a de la el lo los las me mi le un una en con para es se
sabe nada nose idk saludito saluditos ahi alguien hay k ase ace hace hacer quiubas""")
_SOLO_SALUDO = _set("""hola holi ola buenas buenos buen dia dias tardes noches saludos hey ey quiubo quibo qhubo hello hi
alo saludito saluditos que tal como estas esta va mas pues quiubas""")
# Pedir ayuda sin decir para qué ("necesito un abogado urgente", "tengo un problema").
_PEDIR = _set("""ayuda ayudame ayudeme ayudar ayudarme ayudas ayudan colaborar colaboran colaboracion colaborame necesito
necesita necesitamos quiero quisiera queria quiere tengo tenemos tiene hay pregunta preguntica preguntita preguntar consulta
consultar consultica duda dudas inquietud inquietudes asesoria asesor asesorar asesorarme orientacion orientar orientarme
informacion info abogado abogada abogados urgente urgencia urgentemente rapido ya problema problemas problemita
inconveniente lio caso situacion asunto tema algo legal legales juridica juridico juridicos favor puede pueden podria
podrian alguien hablar saber sobre gratis gratuito gratuita ser poder hacer uno muy grave serio importante""")
# Palabras de pregunta alrededor de un mecanismo ("¿qué es y para qué sirve una tutela?").
_PREGUNTAR = _set("""que es son como cual cuales para sirve sirven funciona funcionan cuando donde presento presentar pongo
poner hago hacer interpongo interponer meto meter radico radicar escribo escribir redacto redactar se puede puedo debo
necesito requisitos pasos explicame explica explicar significa quiere decir cuanto demora tarda vale cuesta gratis abogado
con sin una un el la de del ante me mi y o por favor quiero saber informacion sobre acerca tengo derecho
usar uso utilizar utilizo aplica aplicar sirva debe deben puede pueden lo le en""")
# Temas ajenos: solo cuando el mensaje es corto y no trae a nadie que afecte a la persona.
_AJENO = re.compile(r"\b(cuentame un chiste|un chiste|chistes|el clima|que clima|como esta el clima|va a llover|esta lloviendo|"
                    r"pronostico del tiempo|horoscopo|receta de|quien gano el partido|partido de futbol|resultado del partido|"
                    r"capital de|cuanto es \d|como te llamas|quien eres|que eres|eres un robot|eres humano|cantame|"
                    r"adivinanza|tarea de matematicas|bitcoin|la loteria|numero de la loteria|que hora es)\b")
# Risas, teclas al azar o números sueltos.
_RUIDO = re.compile(r"^(?:(?:ja|je|ji|ha|jsj|xd|lol|aja)+|[^aeiou0-9@$]+|(?:asd|qwe|zxc|wer|sdf)\w*|\d+)$")


@lru_cache(maxsize=1)
def mecanismos() -> dict:
    return yaml.safe_load((Path(__file__).resolve().parents[1] / "conocimiento" / "mecanismos.yaml").read_text(encoding="utf-8"))


@dataclass
class Decision:
    regla: Regla
    pregunta: str | None = None         # reglas sin ruta: lo que se le dice a la persona (termina invitando al relato)
    triage: TriageResult | None = None   # proteccion_urgente: el triage que corta
    lineas: TriageResult | None = None   # proteccion / amenaza_sin_contexto: las líneas que siempre se muestran
    señales: list[str] = field(default_factory=list)
    rol: str | None = None               # rol de la contraparte que se vio en el relato (sin LLM)
    mecanismo: str | None = None         # mecanismo: la clave en mecanismos.yaml
    armado: bool = False                 # grupo armado: ruta + líneas 123 y 165, sin cortar

    @property
    def sin_ruta(self) -> bool:
        return self.pregunta is not None

    @property
    def proteger(self) -> bool:
        return self.regla in ("proteccion_urgente", "proteccion", "amenaza_sin_contexto")


def _negado(t: str, inicio: int) -> bool:
    """'no me amenaza', 'nunca me pegaba', 'ya no me pega': la señal está negada justo antes."""
    antes = t[max(0, inicio - 12):inicio]
    return bool(re.search(r"\b(no|nunca|jamas|ni)\s+(\w+\s+)?$", antes))


def señales_proteccion(texto: str, rules: dict | None = None) -> TriageResult | None:
    """Regla 2 sin peligro en curso: violencia contra la persona. Líneas para la tarjeta (triggered=False)."""
    rules = rules or triage.load_triage_rules()
    t = f" {' '.join(_palabras(texto))} "
    for frase in rules.get("proteccion_excepto", []):
        t = re.sub(rf"(?<=\s){re.escape(norm(frase))}\w*(?=\s)", " ", t)  # "amenaza con demandarme" también
    ids, reasons = [], []
    for linea, frases in (rules.get("proteccion") or {}).items():
        for frase in frases:
            for m in re.finditer(rf"(?<=\s){re.escape(norm(frase))}(?=\s)", t):
                if not _negado(t, m.start()):
                    reasons.append(f"proteccion:{frase}")
                    if linea not in ids:
                        ids.append(linea)
                    break
    return _lineas(ids, reasons, rules) if ids else None


def _lineas(ids: list[str], reasons: list[str], rules: dict | None = None) -> TriageResult:
    rules = rules or triage.load_triage_rules()
    por_id = {line["id"]: line for line in rules["lines"]}
    ids = [i for i in ids if i in por_id]
    if "riesgo_vida" not in ids:
        ids.append("riesgo_vida")  # la 123 siempre: es la línea de emergencias
    return TriageResult(triggered=False, reasons=reasons, lineas=[triage._linea(por_id[i]) for i in ids],
                        enfoques=[por_id[i]["enfoque"] for i in ids if por_id[i].get("enfoque")],
                        source="app/rules/triage.yaml#proteccion")


def _sin_problema(palabras: list[str]) -> Regla | None:
    """Regla 1, respaldo determinista. None si hay al menos una palabra que puede ser un hecho."""
    if not palabras or all(_RUIDO.match(w) for w in palabras):
        return "sin_sentido"
    utiles = [suave(w) for w in palabras if not _RUIDO.match(w)]
    if len(utiles) > 14:
        return None  # un mensaje largo ya cuenta algo, aunque empiece con "hola, necesito ayuda"
    if all(w in _SALUDO for w in utiles):
        return "saludo"
    if all(w in _SALUDO or w in _PEDIR for w in utiles):
        return "vago"
    return None


def _solo(palabras: list[str], frases: list[str], extra: set[str]) -> bool:
    """El mensaje es solo la frase (p. ej. "tutela") más palabras de pregunta o relleno: no trae un caso.
    Compara en forma "suave": "nesesito abogado gratis" o "ke es una tutela" también cuentan."""
    toks = [suave(w) for w in palabras]
    hallada = False
    for f in sorted(frases, key=len, reverse=True):
        ft = [suave(w) for w in _palabras(f)]
        k = 0
        while k + len(ft) <= len(toks):
            if toks[k:k + len(ft)] == ft:
                toks[k:k + len(ft)] = []
                hallada = True
            else:
                k += 1
    return hallada and len(toks) <= 12 and all(w in extra for w in toks)


def mecanismo_de(texto: str) -> str | None:
    t = _palabras(texto)
    for clave, m in mecanismos()["mecanismos"].items():
        if _solo(t, m["frases"], _PREGUNTAR | _SALUDO | _PEDIR):
            return clave
    return None


def pide_abogado_gratis(texto: str) -> bool:
    return _solo(_palabras(texto), mecanismos()["abogado_gratis"]["frases"], _SALUDO | _PEDIR | _PREGUNTAR)


def _armado(texto: str, rules: dict | None = None) -> bool:
    rules = rules or triage.load_triage_rules()
    t = f" {' '.join(_palabras(texto))} "
    return contraparte.detectar_rol(texto) == "grupo_armado" or any(
        f" {norm(f)} " in t for f in (rules.get("proteccion") or {}).get("grupos_armados", []))


def decidir(relato: str, answers: list[str] | None = None, con_documento: bool = False) -> Decision:
    """Qué hacer con este turno. `answers` cuenta: "hola" + "No sé" sigue sin problema; "hola" + "me despidieron" no."""
    texto = " ".join([relato, *(answers or [])])
    rol = contraparte.detectar_rol(texto)
    rules = triage.load_triage_rules()
    tri = triage.run(texto)
    lineas = señales_proteccion(texto, rules)
    if _armado(texto, rules):
        # Grupo armado: nunca se corta. Con peligro en curso, sus líneas van primero; luego la ruta del caso.
        ids = [l.numero for l in tri.lineas]
        todas = _lineas(["riesgo_vida", "grupos_armados"], tri.reasons + (lineas.reasons if lineas else []), rules)
        if tri.triggered:
            todas = unir_lineas(tri.model_copy(update={"triggered": False}), todas)
        todas = unir_lineas(todas, lineas)
        return Decision("proteccion", lineas=todas, señales=todas.reasons + ([f"lineas:{','.join(ids)}"] if ids else []),
                        rol="grupo_armado", armado=True)
    if tri.triggered:
        return Decision("proteccion_urgente", triage=tri, señales=tri.reasons, rol=rol)
    if lineas:
        palabras = _palabras(texto)
        # Solo amenazas o acoso sueltos ("me amenazan", "me acosa"): "violencia intrafamiliar" ya dice el contexto.
        sueltas = all(re.search(r"amenaz|acos|hostig|persig|intimid|amedrent", r) for r in lineas.reasons)
        if rol is None and not answers and len(palabras) <= 10 and sueltas:
            return Decision("amenaza_sin_contexto", pregunta=PREGUNTA["amenaza_sin_contexto"], lineas=lineas,
                            señales=lineas.reasons)
        return Decision("proteccion", lineas=lineas, señales=lineas.reasons, rol=rol)
    if con_documento:
        return Decision("relato", rol=rol)  # una foto de un documento (citación, notificación) ya es un hecho que orientar
    if pide_abogado_gratis(texto):
        return Decision("abogado_gratis", rol=rol)
    if mec := mecanismo_de(texto):
        return Decision("mecanismo", pregunta=informacion_mecanismo(mec), mecanismo=mec)
    palabras = _palabras(texto)
    if rol is None and len(palabras) <= 12 and _AJENO.search(" ".join(palabras)):
        return Decision("ajeno", pregunta=PREGUNTA["ajeno"])
    if regla := _sin_problema(palabras):
        if regla == "saludo" and not any(suave(w) in _SOLO_SALUDO for w in palabras):
            regla = "vago" if any(suave(w) in _PEDIR for w in palabras) else "saludo"
        return Decision(regla, pregunta=PREGUNTA[regla])
    return Decision("relato", rol=rol)


def segun_llm(tipo_mensaje: str | None, problema_claro: bool | None, relato: str,
              answers: list[str] | None = None) -> Decision | None:
    """Regla 1 con Claude, solo en mensajes cortos (hasta 25 palabras): un relato largo trae hechos aunque el modelo
    dude. `tipo_mensaje` ajeno -> se reconduce; mecanismo o abogado gratis -> se informa; sin problema -> se pregunta."""
    if len(_palabras(" ".join([relato, *(answers or [])]))) > 25:
        return None
    if tipo_mensaje == "ajeno":
        return Decision("ajeno_llm", pregunta=PREGUNTA["ajeno_llm"])
    if tipo_mensaje == "saludo":
        return Decision("saludo", pregunta=PREGUNTA["saludo"])
    if problema_claro is False or tipo_mensaje == "sin_problema":
        return Decision("vago_llm", pregunta=PREGUNTA["vago_llm"])
    return None


# Compatibilidad con la fase 2
def vago_segun_llm(problema_claro: bool | None, relato: str, answers: list[str] | None = None) -> Decision | None:
    return segun_llm(None, problema_claro, relato, answers)


def informacion_mecanismo(clave: str) -> str:
    """Texto de información sobre un mecanismo (sin ruta). El aviso de que no es asesoría lo agrega quien responde."""
    return f"{mecanismos()['mecanismos'][clave]['texto'].strip()} {INVITACION}"


def fuentes_de(claves: list[str]) -> list[dict]:
    f = mecanismos()["fuentes"]
    return [{"titulo": f[c]["titulo"], "url": f[c]["url"], "tipo": "norma"} for c in claves if c in f]


def unir_lineas(a: TriageResult | None, b: TriageResult | None) -> TriageResult | None:
    """Las líneas de la regla 2 más las que ya traía la tarjeta (avisos o tema), sin repetir. Las de `a` van primero."""
    if a is None or b is None:
        return a or b
    numeros = {line.numero for line in a.lineas}
    return a.model_copy(update={
        "lineas": a.lineas + [line for line in b.lineas if line.numero not in numeros],
        "reasons": list(dict.fromkeys(a.reasons + b.reasons)),
        "enfoques": list(dict.fromkeys(a.enfoques + b.enfoques)),
    })


def necesita_croma(tipo: str, submateria_id: str) -> bool:
    """Regla 3: problema claro sin cobertura en la base (lo más cercano, o fuera de la taxonomía sin caso verificado)."""
    return tipo == "mas_cercano" and submateria_id not in ("ASESORIA", "EMERGENCIA")


# ---------------------------------------------------------------- Datos para métricas (un solo lugar)
# Campos que la capa agrega al evento anonimizado del turno (verify_log.log_event -> safe_event). Son categorías, nunca
# texto de la persona: `primer_nivel` (la regla), `contraparte_rol` (el rol, nunca un nombre), `croma` (usado,
# sin_respuesta o no_disponible) y `acciones` (tipos de acción de pantalla sugeridos). Las métricas los cuentan.
CAMPOS_EVENTO = ("primer_nivel", "contraparte_rol", "croma", "acciones")


def campos_evento(regla: str | None = None, contraparte_rol: str | None = None, croma: str | None = None,
                  acciones: list | None = None) -> dict:
    out: dict = {}
    if regla:
        out["primer_nivel"] = regla
    if contraparte_rol and contraparte_rol in contraparte.ROLES:
        out["contraparte_rol"] = contraparte_rol
    if croma:
        out["croma"] = croma
    if acciones is not None:
        out["acciones"] = [a.tipo for a in acciones]
    return out
