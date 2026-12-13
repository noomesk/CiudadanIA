"""Avance del caso: la persona ya pasó por la primera puerta y cuenta cómo le fue.

"Ya concilié y no cumplió", "no hubo acuerdo", "me fijaron la cuota y no paga": es el mismo caso, pero la puerta
siguiente es la que la taxonomía pone en `si_no_hay_acuerdo` (p. ej. el juzgado de familia). La primera puerta pasa
a "otras opciones", ya no hace falta volver a conciliar y se pide llevar el acta o la constancia.
Las frases son reglas del producto. TODO: validar con abogado.
"""
from __future__ import annotations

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
                "fijo la cuota", "cuota fijada", "ya hay una cuota", "el juez fijo", "el juez ordeno", "en la audiencia quedamos"]
# "quedamos en que me pagaba" o "lo acordado" sueltos son tratos de palabra: el caso sigue en la primera puerta.
# …y no se cumple.
INCUMPLE = ["no cumple", "no cumplio", "no ha cumplido", "incumpl", "no paga", "no pago", "no ha pagado", "dejo de pagar",
            "sigue sin pagar", "no ha vuelto a pagar", "no le da", "no me da", "no respeta", "no lo respeta", "no lo cumple"]
# Fue a conciliar y no hubo acuerdo.
SIN_ACUERDO = ["no hubo acuerdo", "no llegamos a un acuerdo", "no llegamos a ningun acuerdo", "no logramos un acuerdo",
               "no quiso conciliar", "no quiso llegar a un acuerdo", "no asistio a la audiencia", "no asistio a la conciliacion",
               "no fue a la audiencia", "no fue a la conciliacion", "no se presento a la audiencia",
               "no se presento a la conciliacion", "no se presento a la citacion", "no llego a la audiencia",
               "constancia de no acuerdo", "fracaso la conciliacion", "no se pudo conciliar", "no hubo conciliacion"]

DICHO: dict[str, str] = {
    "acuerdo_incumplido": "ya hubo un acuerdo y no se está cumpliendo",
    "sin_acuerdo": "ya intentaste conciliar y no hubo acuerdo",
}


_PREGUNTA = ("que ", "como ", "cual ", "donde ", "cuando ", "por que ", "quien ", "puedo ", "debo ", "tengo que ")


def detectar(texto: str) -> Etapa | None:
    t = norm(texto)
    if t.strip(" ¿").startswith(_PREGUNTA) or ("?" in texto and len(t) < 120 and "concili" not in t):
        return None  # "¿qué dice la sentencia si no pago?" es una pregunta, no el avance del caso
    if any(f in t for f in SIN_ACUERDO) or ("no se presento" in t and any(w in t for w in ("audiencia", "conciliacion", "citaron", "citacion"))):
        return "sin_acuerdo"
    if any(f in t for f in HUBO_ACUERDO) and any(f in t for f in INCUMPLE):
        return "acuerdo_incumplido"
    return None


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
    return upd
