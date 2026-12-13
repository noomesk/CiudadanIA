"""Paso 8 · Verificación y registro.

- verify_sentence: descarta frases que citan normas o números de teléfono que no están en la tarjeta.
- log_event: registra métricas anonimizadas (sin relato, sin audio, sin datos personales).
"""
from __future__ import annotations

import re

from app.observability.anonymize import safe_event
from app.observability import campos, meter
from app.pipeline import contacto
from app.observability.clickhouse import get_sink
from app.schemas.models import RouteCard
from app.utils.text import norm

NORM_RE = re.compile(r"\b(ley|decreto|resolucion)\s+(\d+)\s+de\s+(\d{4})", re.I)
PHONE_RE = re.compile(r"(?<!\d)(\d[\d\s\-()]{5,}\d)(?!\d)")
# Guardarraíles (data/guia_respuesta.md y spec 03): orientar sin calificar, aconsejar ni calcular plazos.
FORBIDDEN_RE = re.compile(
    r"\b(es|seria|fue) (algo )?(un |una )?(ilegal|delito|estafa|abuso)\b|\blo estafaron\b"
    # "Le conviene pedir por escrito..." es un paso que Derecho escribió en la taxonomía; la estrategia no
    r"|\b(le|te) (conviene|recomiendo) (demandar|denunciar|aceptar|no aceptar|firmar|no firmar|ir a juicio)\b"
    r"|\bva a (ganar|perder)\b|\bno tiene caso\b|\btiene derecho a que\b"
    # el plazo de la persona no se calcula ni se afirma; el plazo general de la entidad sí se puede decir
    r"|(^|\busted |\ble )(tiene|quedan?) (hasta |solo )?\d+ (dias|meses)( habiles| calendario)?\b"
    # Palabras vetadas del producto: tampoco dentro de una negativa ("no puedo decirte si vas a ganar").
    # "delito", "ilegal", "estafa" y "culpa" sueltos NO: "la Fiscalía investiga el delito de hurto", "buena fe exenta
    # de culpa" (T-102/26) o "maltrato animal que no son delito" (T-526/25) orientan sin calificar. Lo que califica
    # ("es un delito", "eso es ilegal", "lo estafaron") ya lo atrapan las reglas de arriba.
    r"|\b(estafad[oa]s?|culpables?)\b"
    r"|\b(vas|va|van) a (ganar|perder)\b|\b(tienes|tiene|tienen) (toda )?la razon\b"
    # "Te deben pagar la liquidación" afirma una deuda; "Allí le deben recibir la denuncia" es un deber de la entidad.
    r"|\b(te|le|les) deben (pagar|dar|devolver|reintegrar|indemnizar|reconocer|plata|dinero|el sueldo|la liquidacion)\b"
    r"|\blo (mas )?seguro es\b|\bes seguro que\b|\b(seguro|seguramente) (vas|va) a\b"
    # calificar lo que pasó ("eso no es legal", "sí es legal", "está permitido")
    r"|\b(es|seria|fue|no es|si es|esta) (algo )?(legal|permitido|prohibido|justo|injusto)\b")
SENTENCIA_RE = re.compile(r"\b(t|c|su|sl|stc|stl)[\s-]?(\d{2,4})\s*(?:de|/|del)\s*(\d{2,4})\b", re.I)
SHORT_LINE_RE = re.compile(r"\b(?:linea|línea)\s+(\d{3})\b", re.I)


def _sentencias(text: str) -> set[tuple[str, str]]:
    """("t", "409") para "T-409 de 2026", "T-409/26" o "sentencia T 409 de 2026"."""
    return {(m.group(1).lower(), m.group(2).lstrip("0")) for m in SENTENCIA_RE.finditer(text)}


def _norm_keys(text: str) -> set[tuple[str, str, str]]:
    return {(m.group(1).lower(), m.group(2), m.group(3)) for m in NORM_RE.finditer(norm(text))}


def _digits(text: str) -> set[str]:
    return {re.sub(r"\D", "", m.group(1)) for m in PHONE_RE.finditer(text)}


def _converted(telefonos) -> set[str]:
    """Los números ya convertidos al plan de marcación (contrato 1.4): con y sin el +57."""
    out: set[str] = set()
    for t in telefonos:
        d = re.sub(r"\D", "", t.marcar)
        out |= {d, d.removeprefix("57")}
    return out


def allowed_refs(card: RouteCard) -> tuple[set[tuple[str, str, str]], set[str]]:
    doors = [f"{d.que_atiende} {d.norma}" for d in card.primera_puerta + card.otras_puertas]
    corpus = " ".join(card.normas + card.notas + doors + [card.conciliacion_previa or "", card.requisito_previo, card.plazo, card.abogado])
    norms = _norm_keys(corpus)
    phones: set[str] = set()
    if card.conciliacion:  # teléfonos de los centros de conciliación del municipio
        for c in card.conciliacion.gratuitos:
            phones |= _digits(c.telefono) | _converted(c.telefonos)
    if card.sede:
        phones |= _digits(card.sede.telefono) | _converted(card.sede.telefonos)
    if card.emergencia:
        phones |= {line.numero for line in card.emergencia.lineas}
    return norms, phones


def verify_sentence(sentence: str, card: RouteCard) -> bool:
    if FORBIDDEN_RE.search(norm(sentence)):
        return False
    if not _sentencias(sentence) <= _sentencias(card.model_dump_json()):
        return False  # una sentencia que no viene de la tarjeta (jurisprudencia o fuentes) puede ser inventada
    norms, phones = allowed_refs(card)
    if not _norm_keys(sentence) <= norms:
        return False
    # Un número de la tarjeta escrito en el formato viejo ("(571)5941000") también vale: se compara ya convertido.
    return all(d in phones or len(d) < 7 or contacto.digitos_vigentes(d) in phones for d in _digits(sentence))


# R5 (equipo de Derecho): las respuestas abren en afirmativo. Una apertura sobre la herramienta ("no puedo", "no es
# posible", "no te puedo asegurar", "lo siento") se detecta aquí; en las respuestas completas (explicar, Croma, primer
# nivel) se pasa después de la primera frase que sí dice qué hacer. Un negativo que es un hecho jurídico ("No se
# concilia: el salario…") no cuenta: está formulado sobre la norma, no sobre la herramienta.
APERTURA_NEGATIVA = re.compile(
    r"^\W*((en eso |eso |esto |aqui |por ahora )?no (puedo|podemos|te puedo|le puedo|es posible|se puede saber|encontre|"
    r"encontramos|tengo|cuento|me es posible)|"
    r"lo siento|lamentablemente|desafortunadamente|por desgracia|no te (puedo|podemos) asegurar|no estoy en capacidad)\b")
_ORACION = re.compile(r"(?<=[.!?])\s+")


def abre_en_negativo(texto: str) -> bool:
    return bool(APERTURA_NEGATIVA.search(norm(texto or "").strip()))


def afirmativo(texto: str) -> str:
    """Si la respuesta abre con un "no puedo…", esa oración pasa después de la primera que sí dice qué hacer."""
    oraciones = [o for o in _ORACION.split((texto or "").strip()) if o]
    negativas = []
    while oraciones and abre_en_negativo(oraciones[0]) and len(oraciones) > 1:
        negativas.append(oraciones.pop(0))
    if not negativas:
        return (texto or "").strip()
    return " ".join(oraciones[:1] + negativas + oraciones[1:])


def log_event(event: dict) -> None:
    """Emite el evento anonimizado, con los tokens, el costo y las llamadas del medidor del turno, y los campos de
    métricas (materia, canal, regla de primer nivel, Croma, protección, departamento: app/observability/campos.py)."""
    if m := meter.current():
        event = {**event, **m.fields()}
    event = {**event, **campos.derivar(event)}
    get_sink().emit(safe_event(event))
