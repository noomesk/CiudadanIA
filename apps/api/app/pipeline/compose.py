"""Paso 7 · Redacción: tarjeta -> texto corto y simple (LLM capaz).

Si el LLM falla, se usa una plantilla determinista con los mismos datos de la tarjeta.
"""
from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator

from app.llm.client import LLMClient, LLMError
from app.observability import usage
from app.schemas.models import RouteCard


def template_text(card: RouteCard) -> str:
    lines: list[str] = []
    if card.emergencia and card.emergencia.lineas:
        lines.append("Primero, comuníquese con: " + "; ".join(l.descripcion for l in card.emergencia.lineas) + ".")
    if card.remitir_a_persona:
        lines.append(f"Le recomendamos hablar con una persona: {card.remitir_a_persona.motivo} "
                     f"Puede acudir a: {card.remitir_a_persona.a_quien}.")
    if card.certeza == "baja":
        lines.append("No tenemos certeza de la ruta. Confírmela en la personería o en un consultorio jurídico.")
    if card.submateria_id not in ("EMERGENCIA",):
        lines.append(f"Lo que entendí: su caso es sobre {card.submateria.lower()}.")
    if card.paso_previo:
        lines.append(f"Antes de ir: {card.paso_previo}.")
    if card.primera_puerta:
        lines.append("Su primera puerta: " + " o ".join(d.nombre for d in card.primera_puerta) + ".")
    if card.sede:
        s = card.sede
        parts = [s.nombre, s.direccion, f"tel. {s.telefono}" if s.telefono else "", s.horario]
        lines.append("Sede: " + ", ".join(p for p in parts if p) + "." + (f" {s.nota}" if s.nota else ""))
    if card.conciliacion_previa:
        lines.append(f"¿Hay que conciliar antes?: {card.conciliacion_previa}.")
    if card.conciliacion and card.conciliacion.gratuitos:
        c = card.conciliacion.gratuitos[0]
        parts = [c.nombre, c.direccion, f"tel. {c.telefono}" if c.telefono else ""]
        lines.append(f"Conciliar gratis: {', '.join(p for p in parts if p)}. Hay {card.conciliacion.gratuitos_en_municipio} "
                     f"centros gratuitos en su municipio; la lista está en la tarjeta.")
    if card.que_llevar:
        lines.append("Qué llevar: " + "; ".join(card.que_llevar) + ".")
    if card.si_no_hay_acuerdo:
        lines.append(f"Si no hay acuerdo: {card.si_no_hay_acuerdo}.")
    if card.normas:
        lines.append("Por qué esta puerta: " + "; ".join(card.normas) + ".")
    lines.append("Ayuda gratis: consultorio jurídico, personería o casa de justicia.")
    return "\n".join(l.replace("..", ".") for l in lines) + "\n"


CUT_TEXT = "\nEn la tarjeta está la ruta completa.\n"
VOICE_END = "En la pantalla tiene todo el detalle.\n"


_LEAD = {  # el mismo contenido en el trato de la persona
    "usted": ("Le recomendamos hablar con una persona. Puede acudir a", "confírmela", "Su primera puerta es", "Puede ir a", "Su caso"),
    "tu": ("Te recomendamos hablar con una persona. Puedes acudir a", "confírmala", "Tu primera puerta es", "Puedes ir a", "Tu caso"),
    "sumerce": ("Sumercé, le recomendamos hablar con una persona. Puede acudir a", "confírmela",
                "Sumercé, su primera puerta es", "Puede ir a", "Su caso"),
}


def spoken_lead(card: RouteCard, trato: str = "usted") -> str:
    """Primera frase en modo voz, solo con datos de la tarjeta (sin IA): sale apenas está la tarjeta."""
    refer, confirm, first, go, case = _LEAD.get(trato, _LEAD["usted"])
    if card.remitir_a_persona:
        return f"{refer}: {card.remitir_a_persona.a_quien}.\n"
    parts = []
    if card.certeza == "baja":
        parts.append(f"No tenemos certeza de la ruta; {confirm} en la personería o en un consultorio jurídico.")
    if card.primera_puerta:
        parts.append(f"{first} " + " o ".join(d.nombre for d in card.primera_puerta) + ".")
    s = card.sede
    if s and s.direccion and not s.nota:  # con nota, la sede es de otra puerta: no se presenta como la primera
        parts.append(f"{go} {s.nombre}, en {s.direccion}.")
    return (" ".join(parts) or f"{case} es sobre {card.submateria.lower()}.") + "\n"


async def run(llm: LLMClient, card: RouteCard, relato: str, budget_s: float = 55.0,
              voice: bool = False, habla: str = "neutro", trato: str = "usted") -> AsyncIterator[str]:
    """Emite trozos de texto. Si el LLM falla o se acaba el tiempo antes de empezar, usa la plantilla.
    En voz: primero una frase inmediata con la puerta y la sede, y luego un texto corto para escuchar."""
    emitted, end = False, time.monotonic() + budget_s
    said = ""
    if voice:
        said = spoken_lead(card, trato)
        yield said
    stream = (llm.compose_stream(card, relato, voice=True, said=said, habla=f"{habla}; trato: {trato}") if voice
              else llm.compose_stream(card, relato))
    try:
        while True:
            chunk = await asyncio.wait_for(anext(stream), max(0.01, end - time.monotonic()))
            emitted = True
            yield chunk
    except StopAsyncIteration:
        return
    except (LLMError, TimeoutError) as exc:
        if isinstance(exc, TimeoutError) and getattr(llm, "name", "") == "anthropic":
            usage.fallback("anthropic")
        yield (VOICE_END if voice else CUT_TEXT) if emitted or voice else template_text(card)
    finally:
        await stream.aclose()
