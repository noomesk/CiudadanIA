"""Avance del caso: la persona ya pasó por la primera puerta y cuenta cómo le fue.

"Ya concilié y no cumplió", "no hubo acuerdo", "me fijaron la cuota y no paga": es el mismo caso, pero la puerta
siguiente es la que la taxonomía pone en `si_no_hay_acuerdo` (p. ej. el juzgado de familia). La primera puerta pasa
a "otras opciones", ya no hace falta volver a conciliar y se pide llevar el acta o la constancia.
Las frases son reglas del producto. TODO: validar con abogado.
"""
from __future__ import annotations

import re
from typing import Literal

from app.db.local_store import LocalStore
from app.schemas.models import Door, RouteDecision
from app.utils.text import norm

Etapa = Literal["acuerdo_incumplido", "sin_acuerdo"]

# Ya hubo un acuerdo o una decisión que fijó la obligación…
# (frases de algo que ya pasó: "acuerdo" o "centro de conciliación" sueltos no bastan: "no estoy de acuerdo").
HUBO_ACUERDO = ["concilie", "conciliamos", "conciliaron", "hicimos un acuerdo", "firmamos un acuerdo", "hubo un acuerdo",
                "llegamos a un acuerdo", "hicimos la conciliacion", "en la conciliacion quedamos", "en la conciliacion acordamos",
                "lo acordado en la conciliacion", "acta de conciliacion", "el acta", "me fijaron", "le fijaron", "fijaron la cuota",
                "fijo la cuota", "cuota fijada", "ya hay una cuota", "el juez fijo", "el juez ordeno", "en la audiencia quedamos",
                # Restauradas (Edwin, 13-dic). Son "débiles" (DEBIL): sin el tipo de acuerdo se pregunta (fase 3).
                "acordamos", "quedamos en", "la sentencia", "el acuerdo"]
# …y no se cumple.
INCUMPLE = ["no cumple", "no cumplio", "no ha cumplido", "incumpl", "no paga", "no pago", "no ha pagado", "dejo de pagar",
            "sigue sin pagar", "no ha vuelto a pagar", "no le da", "no me da", "no respeta", "no lo respeta", "no lo cumple"]
# Fue a conciliar y no hubo acuerdo.
SIN_ACUERDO = ["no hubo acuerdo", "no llegamos a un acuerdo", "no llegamos a ningun acuerdo", "no logramos un acuerdo",
               "no quiso conciliar", "no quiso llegar a un acuerdo", "no asistio a la audiencia", "no asistio a la conciliacion",
               "no fue a la audiencia", "no fue a la conciliacion", "no se presento a la audiencia",
               "no se presento a la conciliacion", "no se presento a la citacion", "no llego a la audiencia",
               "constancia de no acuerdo", "fracaso la conciliacion", "no se pudo conciliar", "no hubo conciliacion"]

# Fase 3 (Edwin, 13-dic): "quedamos en", "acordamos" o "el acuerdo" no dicen qué tipo de acuerdo fue. Antes de mover
# la ruta se pregunta: acta de conciliación, sentencia o decisión de una entidad -> el juez hace cumplir lo acordado;
# de palabra o por escrito simple -> el caso sigue en la primera puerta (normalmente conciliar).
DEBIL = ["acordamos", "quedamos en", "el acuerdo", "hicimos un acuerdo", "firmamos un acuerdo", "hubo un acuerdo",
         "llegamos a un acuerdo"]
FORMAL = ["acta", "concilia", "concilie", "juzgado", "juez", "jueza", "sentencia", "comisaria", "icbf", "defensoria",
          "inspeccion", "notaria", "audiencia", "fijaron", "fijo la cuota", "otra entidad", "una entidad", "la entidad",
          "tribunal", "resolucion"]
INFORMAL = ["de palabra", "verbal", "verbalmente", "por whatsapp", "por chat", "por mensaje", "por escrito", "un papel",
            "una carta", "un documento", "documento privado", "un contrato", "entre nosotros", "sin papeles", "nada firmado"]
PREGUNTA_ACUERDO = ("Para saber a dónde ir: ¿fue de palabra, por escrito, en un acta de conciliación o ante un juzgado u "
                    "otra entidad?")

DICHO: dict[str, str] = {
    "acuerdo_incumplido": "ya hubo un acuerdo y no se está cumpliendo",
    "sin_acuerdo": "ya intentaste conciliar y no hubo acuerdo",
}


_PREGUNTA = ("que ", "como ", "cual ", "donde ", "cuando ", "por que ", "quien ", "puedo ", "debo ", "tengo que ")
# Marcas de algo que ya pasó: con ellas una pregunta ("¿qué hago si ya concilié y no paga?") sí cuenta como avance.
_PASADO = ("ya ", "concilie", "conciliamos", "agote", "fuimos", "fui ", "tengo la constancia", "tengo el acta", "hicimos",
           "firmamos", "me fijaron", "le fijaron", "no asistio", "no fue a", "no se presento", "no llego a")
# Ya pasó por la conciliación (o por la entidad que concilia)…
YA_CONCILIO = ["ya concilie", "ya conciliamos", "ya fui a conciliar", "ya fuimos a conciliar", "fui a conciliar",
               "fuimos a conciliar", "ya hice la conciliacion", "ya hicimos la conciliacion", "ya intente conciliar",
               "ya intentamos conciliar", "intentamos conciliar", "fuimos a conciliacion", "fui a conciliacion",
               "fuimos al centro de conciliacion", "fui al centro de conciliacion", "ya fuimos a la inspeccion",
               "fuimos a la inspeccion", "fui a la inspeccion", "ya fuimos a la comisaria", "fuimos a la comisaria",
               "fuimos a la defensoria", "fuimos a la personeria", "fuimos donde el conciliador", "ya nos citaron"]
# …y no hubo arreglo (dicho de muchas formas).
NO_ARREGLO = ["no hubo", "no llegamos", "no nos arreglamos", "no nos pusimos de acuerdo", "no se pudo", "no quiso",
              "no acepto", "no funciono", "y nada", "sin acuerdo", "sin arreglo", "no sirvio", "no asistio", "no fue",
              "no se presento", "no llego"]
# Dio por terminado el requisito: "agoté la conciliación" basta.
AGOTO = ["agote la conciliacion", "agotamos la conciliacion", "agote el requisito", "agotamos el requisito",
         "ya cumpli el requisito de conciliacion", "tengo la constancia de no acuerdo", "tengo constancia de no acuerdo",
         "me dieron la constancia de no acuerdo", "me dieron constancia de no acuerdo"]
_INCUMPLE_MAS = ["no esta pagando", "no quiso pagar", "no ha querido pagar", "no quiere pagar", "no esta cumpliendo",
                 "no quiere cumplir", "no ha querido cumplir"]


_FRASES = re.compile(r"¿[^?]*\?|[^.!?¿\n]+[.!?]*")


def _afirmado(texto: str) -> str:
    """Lo que la persona afirma: quita las preguntas hipotéticas y deja los hechos que vienen al lado.

    "¿Qué hago? No hubo acuerdo en la conciliación" -> "no hubo acuerdo en la conciliacion" (la pregunta corta no
    borra el hecho). "¿Qué dice la sentencia si no pago?" -> "" (hipótesis). "¿Qué hago si ya concilié y no paga?"
    se queda: la pregunta trae una marca de algo que ya pasó."""
    partes = []
    for m in _FRASES.finditer(texto):
        frase = norm(m.group(0))
        pregunta = m.group(0).lstrip().startswith("¿") or m.group(0).rstrip().endswith("?") or \
            frase.strip(" ¿").startswith(_PREGUNTA)
        # Sin signos (voz, chat rápido) "que hago no hubo acuerdo..." es una sola frase: lo dicho en pasado cuenta.
        pasado = any(x in frase for x in _PASADO + tuple(SIN_ACUERDO) + tuple(AGOTO))
        if frase.strip(" ¿?.!") and (not pregunta or pasado):
            partes.append(frase)
    return " ".join(partes)


def detectar(texto: str) -> Etapa | None:
    t = _afirmado(texto)
    if not t:
        return None  # "¿qué dice la sentencia si no pago?" o "¿qué pasa si no hay acuerdo?": hipótesis, no avance
    incumple = any(f in t for f in INCUMPLE + _INCUMPLE_MAS)
    if any(f in t for f in HUBO_ACUERDO) and incumple and not any(f in t for f in SIN_ACUERDO):
        # Un acuerdo de palabra o por escrito simple no se cobra ante el juez directo: sigue la primera puerta.
        return "acuerdo_incumplido" if _acuerdo_formal(t) else None
    if any(f in t for f in SIN_ACUERDO + AGOTO) or ("no se presento" in t and any(w in t for w in ("audiencia", "conciliacion", "citaron", "citacion"))):
        return "sin_acuerdo"
    if any(f in t for f in ("no fue a la citacion", "no asistio a la citacion", "no llego a la citacion")):
        return "sin_acuerdo"
    if any(f in t for f in YA_CONCILIO) and (any(f in t for f in NO_ARREGLO) or incumple):
        return "sin_acuerdo"
    return None


def tipo_acuerdo(texto: str) -> Literal["formal", "informal"] | None:
    """Qué tipo de acuerdo fue, si se sabe. Lo formal gana: "por escrito en el centro de conciliación" es un acta."""
    t = norm(texto)
    if any(f in t for f in FORMAL):
        return "formal"
    if any(f in t for f in INFORMAL):
        return "informal"
    return None


def _acuerdo_formal(t: str) -> bool:
    fuerte = any(f in t for f in HUBO_ACUERDO if f not in DEBIL)
    return fuerte or tipo_acuerdo(t) == "formal"


def pregunta_tipo_acuerdo(texto: str) -> bool:
    """El relato habla de un acuerdo que no se cumple, pero no dice de qué tipo: hay que preguntar antes de mover la ruta."""
    t = _afirmado(texto)
    if not t or any(f in t for f in SIN_ACUERDO):
        return False
    incumple = any(f in t for f in INCUMPLE + _INCUMPLE_MAS)
    return incumple and any(f in t for f in DEBIL) and not _acuerdo_formal(t) and tipo_acuerdo(t) is None


def puertas_siguientes(store: LocalStore, si_no_hay_acuerdo: str | None) -> list[Door]:
    """Las entidades que nombra `si_no_hay_acuerdo` ("Juzgado de familia (o municipal donde no hay)")."""
    texto = norm(si_no_hay_acuerdo or "")
    out = []
    for codigo, ent in store.entidades.items():
        nombre = norm(ent.get("nombre", ""))
        if nombre and nombre in texto:
            out.append(Door(codigo=codigo, nombre=ent["nombre"]))
    return out


def aplicar(store: LocalStore, d: RouteDecision, etapa: Etapa | None) -> RouteDecision:
    """La ruta del paso siguiente. Si la taxonomía no dice a dónde ir sin acuerdo, la ruta no cambia."""
    if etapa is None:
        return d
    siguientes = puertas_siguientes(store, d.si_no_hay_acuerdo)
    if not siguientes:
        return d
    upd = d.model_copy(deep=True)
    codigos = {p.codigo for p in siguientes}
    previas = [p for p in d.primera_puerta + d.otras_puertas if p.codigo not in codigos]
    upd.primera_puerta = siguientes
    upd.otras_puertas = previas
    upd.paso_previo = None
    upd.requisito_previo = ""  # ya no aplica "antes de demandar debes conciliar": se contradiría con la etapa
    upd.etapa = etapa
    if etapa == "acuerdo_incumplido":
        upd.conciliacion_previa = "No hace falta volver a conciliar: ya hay un acuerdo y no se está cumpliendo"
        upd.notas.append("Con el acta de conciliación (o la decisión que fijó la obligación) puedes pedirle al juez que haga "
                         "cumplir lo acordado. Un consultorio jurídico o la defensoría pública te pueden ayudar gratis con la demanda.")
        llevar = "Acta de conciliación o la decisión que fijó la obligación"
    else:
        upd.conciliacion_previa = "Ya intentaste conciliar: con la constancia de no acuerdo puedes ir al juez"
        upd.notas.append("Con la constancia de que no hubo acuerdo ya puedes acudir al juez. Un consultorio jurídico te puede "
                         "ayudar gratis con la demanda.")
        llevar = "Constancia de no acuerdo (o el acta de la audiencia)"
    upd.que_llevar = [llevar] + [x for x in d.que_llevar if x != llevar][:3]
    upd.reglas_aplicadas.append(f"etapa:{etapa} (pendiente validar con abogado)")
    # Se puede aplicar dos veces (antes y después del puente del motor): la nota y la regla no se repiten.
    upd.notas = list(dict.fromkeys(upd.notas))
    upd.reglas_aplicadas = list(dict.fromkeys(upd.reglas_aplicadas))
    return upd
