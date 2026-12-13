"""Acciones de pantalla (contrato 1.11.0): el asistente lleva a la persona a donde está lo que pide.

Se deciden aquí, sin IA y con reglas claras, a partir de lo que la persona dice ("muéstrame en el mapa", "llévame a
las opciones", "¿qué documentos llevo?", "llama a la 155", "léemelo", "para") y de la tarjeta que tiene en pantalla.
El front las aplica si las conoce; si no, las ignora y la respuesta en texto sigue sirviendo igual.
"""
from __future__ import annotations

import re

from app.schemas.models import RouteCard, TriageResult
from app.schemas.ws import Accion
from app.utils.text import norm

_REGLAS: list[tuple[re.Pattern, str, str | None]] = [
    # "para" o "detente" solos (no "¿para qué sirve?")
    (re.compile(r"^\W*(para|parale|detente|deten|callate|silencio|ya no hables|stop|basta|pausa)(\s+(ya|por favor|porfa))?\W*$"),
     "detener", None),
    (re.compile(r"\b(mapa|como llego|como llegar|llevame a la sede|abre la ubicacion)\b"), "abrir_mapa", None),
    (re.compile(r"\b(donde queda|direccion de la sede|cual es la direccion|la direccion|horario de la sede)\b"), "resaltar", "sede"),
    # "llama a la 155", "quiero llamar a la línea" (no "¿cómo se llama…?")
    (re.compile(r"\b(llama|llamar|marca|marcar|marcale|llamale)\b\s+(a\s+|al\s+)?(la\s+)?(linea\s+)?(\d{3}|linea)\b|"
                r"\bquiero llamar\b"), "llamar", None),
    (re.compile(r"\b(leelo|leemelo|lee en voz alta|leer en voz alta|dimelo en voz alta|repitelo|repitemelo)\b"), "leer", None),
    (re.compile(r"\b(documentos?|que llevo|que debo llevar|que tengo que llevar|papeles|requisitos)\b"), "resaltar",
     "checklist"),
    (re.compile(r"\b(conciliar|conciliacion)\b"), "resaltar", "conciliacion"),
    (re.compile(r"\b(mis opciones|opciones|mis puertas|tus puertas|las puertas|a donde voy|a donde ir|entidades)\b"), "ir",
     "puertas"),
    (re.compile(r"\b(mi situacion|tu situacion|mi caso|que es mi caso|explicame mi caso)\b"), "ir", "situacion"),
    (re.compile(r"\b(volver al chat|al chat|regresa al chat)\b"), "ir", "chat"),
    (re.compile(r"\b(mi documento|la foto|el documento que subi)\b"), "mostrar_documento", None),
    (re.compile(r"\b(fuentes|enlaces|las normas|sentencias)\b"), "resaltar", "fuentes"),
]


def de_pregunta(pregunta: str, card: RouteCard | None) -> list[Accion]:
    """Acciones para lo que la persona pide, con los datos de la tarjeta que tiene en pantalla."""
    t = norm(pregunta)
    out: list[Accion] = []
    for patron, tipo, destino in _REGLAS:
        if not patron.search(t):
            continue
        if tipo == "abrir_mapa":
            if card and card.sede:
                out.append(Accion(tipo="ir", destino="puertas"))
                out.append(Accion(tipo="resaltar", destino="sede"))
                out.append(Accion(tipo="abrir_mapa", datos={"nombre": card.sede.nombre, "lat": card.sede.lat,
                                                            "lon": card.sede.lon}))
            else:
                out.append(Accion(tipo="ir", destino="puertas"))
                out.append(Accion(tipo="resaltar", destino="sede"))  # sin sede: el front pide el municipio
        elif tipo == "llamar":
            out += llamar(card.emergencia if card else None, t)
        elif tipo == "leer":
            out.append(Accion(tipo="leer"))
        elif tipo == "resaltar" or tipo == "ir":
            if tipo == "resaltar" and destino != "fuentes":
                out.append(Accion(tipo="ir", destino="puertas"))
            out.append(Accion(tipo=tipo, destino=destino))
        else:
            out.append(Accion(tipo=tipo))
        break  # una intención por pregunta: la más específica (el orden de _REGLAS)
    return out


def llamar(emergencia: TriageResult | None, texto: str = "") -> list[Accion]:
    """Ofrecer llamar: el número que dijo la persona, o la primera línea de la tarjeta."""
    if m := re.search(r"\b(1\d{2})\b", texto):
        return [Accion(tipo="llamar", datos={"numero": m.group(1), "tel_url": f"tel:{m.group(1)}"})]
    if emergencia and emergencia.lineas:
        l = emergencia.lineas[0]
        return [Accion(tipo="llamar", datos={"numero": l.numero, "tel_url": l.tel_url})]
    return []


def de_tarjeta(card: RouteCard) -> list[Accion]:
    """Acciones que acompañan una tarjeta nueva: con líneas, ofrecer llamar; con una acción propia, resaltarla."""
    out: list[Accion] = []
    if card.emergencia and card.emergencia.lineas:
        out.append(Accion(tipo="resaltar", destino="lineas"))
        out += llamar(card.emergencia)
    if card.accion_propia:
        out.append(Accion(tipo="resaltar", destino="accion_propia"))
        if card.accion_propia.radicacion:
            out.append(Accion(tipo="abrir_enlace", datos={"url": card.accion_propia.radicacion.url,
                                                          "titulo": card.accion_propia.radicacion.nombre}))
    return out
