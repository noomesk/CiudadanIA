"""Capa de primer nivel de atención: qué hacer con cada mensaje ANTES de armar una ruta.

Reglas (las pidió Edwin el 13-dic; cada turno registra cuál aplicó en `rules_applied` del evento anonimizado, como
"primer_nivel:<regla>"; la regla 3 agrega "primer_nivel:croma", "croma_sin_respuesta" o "croma_no_disponible"):

1. **Ruta solo con problema claro.** Si la persona no cuenta un problema (saludo, "necesito ayuda", "necesito un
   abogado urgente", pruebas, texto sin sentido), NO hay ruta, ni tarjeta, ni Croma: solo una pregunta breve y
   amable para que cuente qué pasó (en tú). Respaldo determinista: el vocabulario de abajo. Encima, la extracción
   de Claude marca `problema_claro`; si dice que no y el mensaje es corto, tampoco hay ruta (`vago_llm`).
2. **Violencia contra la persona: siempre.** Tiene prioridad sobre la regla 1. Si el triage ve peligro en curso
   (`triggers` de app/rules/triage.yaml) corta y da la tarjeta de emergencia, como antes (`proteccion_urgente`).
   Si la persona cuenta violencia contra ella sin peligro en curso (amenazas, abuso, violencia intrafamiliar o sexual:
   `proteccion` de triage.yaml), la ruta sigue SIN preguntas de aclaración y la tarjeta trae siempre las líneas
   (`proteccion`). Si la IA no responde, se da la tarjeta de protección: no depende del LLM.
3. **Si la base no basta, ir a Croma.** Con un problema claro pero sin cobertura en la base (la tarjeta queda en
   `mas_cercano`: ni la taxonomía, ni el motor, ni un caso verificado lo cubren), la explicación se arma con Claude
   consultando Croma por MCP (solo herramientas públicas: app/llm/fuentes_mcp.py) en lugar de una ruta genérica
   (`croma`). Si Croma no está o no responde, queda la explicación normal y se registra `croma_no_disponible`.

Nada de derecho se decide aquí: solo si hay un relato que orientar y si hay que proteger primero.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from app.pipeline import triage
from app.schemas.models import TriageResult
from app.utils.text import norm

Regla = Literal["proteccion_urgente", "proteccion", "saludo", "vago", "sin_sentido", "vago_llm", "relato"]

# Las preguntas en tú (trato por defecto). Cortas: la persona solo tiene que contar qué pasó. El front las muestra
# después de "Una pregunta más:", por eso son preguntas sin saludo delante.
PREGUNTA: dict[str, str] = {
    "saludo": "Cuéntame qué pasó: ¿con quién tienes el problema y qué te está afectando?",
    "vago": "¿Qué pasó y con quién tienes el problema? Cuéntamelo con tus palabras y te digo a dónde ir.",
    "vago_llm": "¿Qué pasó y con quién tienes el problema? Cuéntamelo con tus palabras y te digo a dónde ir.",
    "sin_sentido": "¿Me cuentas con tus palabras qué pasó y con quién tienes el problema?",
}

# Saludos, cortesía y relleno: un mensaje hecho solo de esto no cuenta nada.
_SALUDO = set("""hola holi ola holaa holaaa holaaaa buenas buenass buenaas buenos buen dia dias tardes noches saludos hey ey
que tal como estas esta va gracias ok okay listo si no bueno prueba probando test hello hi alo aló quiubo quibo qhubo q
mas pues usted tu sumerce doctor doctora senor senora senorita por favor porfa porfavor y a de la el lo los las me mi
le un una en con para es se sabe nada nose idk""".split())
# Pedir ayuda sin decir para qué ("necesito un abogado urgente", "tengo un problema"): tampoco hay un hecho que orientar.
_PEDIR = set("""ayuda ayudame ayudeme ayudar ayudarme ayudas ayudan colaborar colaboran colaboracion colaborame necesito
necesita necesitamos quiero quisiera queria quiere tengo tenemos tiene hay pregunta preguntica preguntita preguntar consulta
consultar consultica duda dudas inquietud inquietudes asesoria asesor asesorar asesorarme orientacion orientar orientarme
informacion info abogado abogada abogados urgente urgencia urgentemente rapido ya problema problemas problemita
inconveniente lio caso situacion asunto tema algo legal legales juridica juridico juridicos favor puede pueden podria
podrian alguien hablar saber sobre gratis gratuito gratuita ser poder hacer uno muy grave serio importante""".split())
# Risas, teclas al azar o números sueltos.
_RUIDO = re.compile(r"^(?:(?:ja|je|ji|ha|jsj|xd|lol|aja)+|[^aeiou]+|(?:asd|qwe|zxc|wer|sdf)\w*|\d+)$")


@dataclass
class Decision:
    regla: Regla
    pregunta: str | None = None      # reglas sin ruta: lo que se le pregunta a la persona
    triage: TriageResult | None = None  # proteccion_urgente: el triage que corta
    lineas: TriageResult | None = None  # proteccion: las líneas que la tarjeta trae siempre
    señales: list[str] = field(default_factory=list)

    @property
    def sin_ruta(self) -> bool:
        return self.pregunta is not None

    @property
    def proteger(self) -> bool:
        return self.regla in ("proteccion_urgente", "proteccion")


def _palabras(texto: str) -> list[str]:
    return re.findall(r"[a-zñ0-9]+", norm(texto))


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
    por_id = {line["id"]: line for line in rules["lines"]}
    ids, reasons = [], []
    for linea, frases in (rules.get("proteccion") or {}).items():
        for frase in frases:
            for m in re.finditer(rf"(?<=\s){re.escape(norm(frase))}(?=\s)", t):
                if not _negado(t, m.start()):
                    reasons.append(f"proteccion:{frase}")
                    if linea not in ids and linea in por_id:
                        ids.append(linea)
                    break
    if not ids:
        return None
    if "riesgo_vida" not in ids:
        ids.append("riesgo_vida")  # la 123 siempre: es la línea de emergencias
    return TriageResult(triggered=False, reasons=reasons, lineas=[triage._linea(por_id[i]) for i in ids],
                        enfoques=[por_id[i]["enfoque"] for i in ids if por_id[i].get("enfoque")],
                        source="app/rules/triage.yaml#proteccion")


def _sin_problema(palabras: list[str]) -> Regla | None:
    """Regla 1, respaldo determinista. None si hay al menos una palabra que puede ser un hecho."""
    if not palabras:
        return "sin_sentido"
    if all(_RUIDO.match(w) for w in palabras):
        return "sin_sentido"
    utiles = [w for w in palabras if not _RUIDO.match(w)]
    if len(utiles) > 14:
        return None  # un mensaje largo ya cuenta algo, aunque empiece con "hola, necesito ayuda"
    if all(w in _SALUDO for w in utiles):
        return "saludo"
    if all(w in _SALUDO or w in _PEDIR for w in utiles):
        return "vago"
    return None


def decidir(relato: str, answers: list[str] | None = None, con_documento: bool = False) -> Decision:
    """Qué hacer con este turno. `answers` cuenta: "hola" + "No sé" sigue sin problema; "hola" + "me despidieron" no."""
    texto = " ".join([relato, *(answers or [])])
    tri = triage.run(texto)
    if tri.triggered:
        return Decision("proteccion_urgente", triage=tri, señales=tri.reasons)
    if lineas := señales_proteccion(texto):
        return Decision("proteccion", lineas=lineas, señales=lineas.reasons)
    if con_documento:
        return Decision("relato")  # una foto de un documento (citación, notificación) ya es un hecho que orientar
    if regla := _sin_problema(_palabras(texto)):
        return Decision(regla, pregunta=PREGUNTA[regla])
    return Decision("relato")


def vago_segun_llm(problema_claro: bool | None, relato: str, answers: list[str] | None = None) -> Decision | None:
    """Regla 1 con Claude: la extracción dice que no hay un problema concreto. Solo en mensajes cortos (hasta 25
    palabras): un relato largo trae hechos aunque el modelo dude, y ahí deciden la confianza y la aclaración."""
    if problema_claro is not False:
        return None
    if len(_palabras(" ".join([relato, *(answers or [])]))) > 25:
        return None
    return Decision("vago_llm", pregunta=PREGUNTA["vago_llm"])


def unir_lineas(a: TriageResult | None, b: TriageResult | None) -> TriageResult | None:
    """Las líneas de la regla 2 más las que ya traía la tarjeta (avisos o tema), sin repetir."""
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


def pregunta_croma(relato: str) -> str:
    """Lo que se le pide a Claude con Croma: la ruta del caso con fuentes oficiales (el relato ya viene sin datos
    personales en la búsqueda: el prompt de fuentes_mcp prohíbe ponerlos en las consultas)."""
    return ("No encontré este caso en mi base. Con fuentes oficiales, dime en palabras sencillas qué entidad atiende "
            f"esto, qué norma o trámite oficial aplica y qué llevar. Mi caso: {relato.strip()[:600]}")
