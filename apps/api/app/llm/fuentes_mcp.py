"""Preguntas sobre leyes y sentencias: Claude consulta Croma por MCP (conector MCP de la API de Claude).

Solo se habilitan herramientas de fuentes públicas (normas, sentencias, trámites y páginas oficiales).
Croma también tiene herramientas sobre personas (cédulas, registro civil, procesos por documento): quedan
apagadas con `default_config.enabled = false`, así que el modelo no puede llamarlas.

Lo que sale hacia Croma son las búsquedas que arma el modelo (palabras generales del tema; el prompt prohíbe
datos de la persona). Las fuentes que se devuelven son solo las que el modelo citó y que vienen de un enlace
oficial (gov.co) de los resultados.
Nota: el conector MCP no está cubierto por acuerdos de retención cero (ZDR) de Anthropic.
"""
from __future__ import annotations

import asyncio
import json
import re
import unicodedata

from pydantic import BaseModel

from app.config import get_settings
from app.integrations.croma import is_official
from app.llm.client import PROMPTS, LLMError, explain_user_text
from app.observability import meter, usage
from app.schemas.models import RouteCard

BETA = "mcp-client-2025-11-20"
HERRAMIENTAS = [
    "sidn_norms_search", "funcion_publica_norms_search", "corte_constitucional_rulings_search",
    "corte_suprema_rulings_search", "consejo_estado_rulings_search", "suit_procedures_search", "gov_pages_search",
]
# "¿Qué ley…?", "¿hay sentencias?", "¿en qué norma se basa?": la pregunta pide fuentes jurídicas.
PIDE_FUENTES = re.compile(
    r"\b(ley(es)?|norma(s|tiva)?|decreto|art[ií]culo|c[oó]digo|jurisprudencia|sentencias?|fallos?|"
    r"corte constitucional|corte suprema|consejo de estado|constituci[oó]n|fundamento legal|base legal|qu[eé] dice la ley)\b",
    re.IGNORECASE)


class FuenteOficial(BaseModel):
    titulo: str
    url: str
    tipo: str  # norma | sentencia | tramite | pagina


def pide_fuentes(pregunta: str) -> bool:
    return bool(PIDE_FUENTES.search(pregunta))


def disponible() -> bool:
    s = get_settings()
    return bool(s.croma_mcp and s.croma_api_key and s.effective_llm_provider == "anthropic")


def _plano(t: str) -> str:
    t = unicodedata.normalize("NFKD", t.lower())
    return " ".join("".join(c for c in t if not unicodedata.combining(c)).replace("/", " ").replace("-", " ").split())


def _candidatas(herramienta: str, texto: str) -> list[FuenteOficial]:
    """Resultados de una herramienta de Croma con enlace oficial."""
    try:
        filas = json.loads(texto).get("results") or []
    except (ValueError, AttributeError):
        return []
    tipo = ("sentencia" if "rulings" in herramienta else "tramite" if "procedures" in herramienta
            else "pagina" if "pages" in herramienta else "norma")
    out = []
    for f in filas:
        if not isinstance(f, dict):
            continue
        url = next((f.get(k) for k in ("official_url", "source_document_url", "url") if is_official(f.get(k))), None)
        titulo = (f.get("number") if tipo == "sentencia" else None) or f.get("title") or f.get("name") or ""
        if url and titulo:
            out.append(FuenteOficial(titulo=str(titulo).strip()[:200], url=url, tipo=tipo))
    return out


def citadas(respuesta: str, candidatas: list[FuenteOficial], k: int = 4) -> list[FuenteOficial]:
    """Solo las fuentes que la respuesta nombra ("Ley 820 de 2003", "T-153/26" o "T-153 de 2026")."""
    plano, out, vistas = _plano(respuesta), [], set()
    for c in candidatas:
        clave = _plano(c.titulo)
        m = re.match(r"([a-z]+)\s*(\d+)\s+(\d{2,4})$", clave)  # sentencia "t 153 26" -> también "t 153 de 2026"
        alias = {clave}
        if m:
            alias.add(f"{m.group(1)} {m.group(2)} de {('20' + m.group(3)) if len(m.group(3)) == 2 else m.group(3)}")
        if c.url not in vistas and any(a and a in plano for a in alias):
            vistas.add(c.url)
            out.append(c)
    return out[:k]


async def explicar(llm, card: RouteCard, pregunta: str, historial: list[dict], voice: bool, habla: str
                   ) -> tuple[str, list[FuenteOficial]]:
    """(respuesta, fuentes oficiales encontradas). LLMError si el modelo o el conector fallan.
    Quien llama verifica las frases contra la tarjeta más estas fuentes y se queda con las citadas (`citadas`)."""
    return await _consultar(llm, card, "explicar_fuentes.md", explain_user_text(card, pregunta, historial, voice, habla))


def primera_user_text(card: RouteCard, relato: str, voice: bool, habla: str) -> str:
    puertas = ", ".join(d.nombre for d in card.primera_puerta + card.otras_puertas[:3])
    municipio = card.sede.municipio if card.sede and getattr(card.sede, "municipio", None) else ""
    return (f"<relato>\n{relato.strip()[:1200]}\n</relato>\n<tema_cercano>\n{card.submateria} ({card.rama}). Entidades: "
            f"{puertas or 'ninguna'}\n</tema_cercano>\n<municipio>\n{municipio or 'no lo dijo'}\n</municipio>\n"
            f"<habla>\n{habla or 'neutro; trato: tu'}\n</habla>\n<modo>\n{'voz' if voice else 'texto'}\n</modo>")


async def primera_respuesta(llm, card: RouteCard, relato: str, voice: bool, habla: str) -> tuple[str, list[FuenteOficial]]:
    """Regla 3 del primer nivel: Croma como motor para la PRIMERA respuesta de un caso que la base no cubre
    (prompt propio, en tú, en afirmativo). Mismo conector, mismas herramientas públicas y misma verificación."""
    return await _consultar(llm, card, "primera_respuesta.md", primera_user_text(card, relato, voice, habla))


async def _consultar(llm, card: RouteCard, prompt: str, user_text: str) -> tuple[str, list[FuenteOficial]]:
    s = get_settings()
    a = llm._anthropic
    try:
        resp = await asyncio.wait_for(llm.client.beta.messages.create(
            model=llm.model_fast,
            max_tokens=3000,
            system=[{"type": "text", "text": (PROMPTS / prompt).read_text(encoding="utf-8"),
                     "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user_text}],
            mcp_servers=[{"type": "url", "url": s.croma_mcp_url, "name": "croma", "authorization_token": s.croma_api_key}],
            tools=[{"type": "mcp_toolset", "mcp_server_name": "croma", "default_config": {"enabled": False},
                    "configs": {n: {"enabled": True} for n in HERRAMIENTAS}}],
            betas=[BETA],
        ), timeout=s.croma_mcp_timeout_s)
    except (a.APIConnectionError, a.RateLimitError, a.APIStatusError, asyncio.TimeoutError) as exc:
        usage.fallback("anthropic")
        raise LLMError(type(exc).__name__) from exc
    usage.ok("anthropic")
    meter.tokens(llm.model_fast, resp.usage)
    if resp.stop_reason == "refusal":
        raise LLMError("respuesta rechazada")
    usos = {b.id: b.name for b in resp.content if b.type == "mcp_tool_use"}
    for nombre in usos.values():
        meter.call(f"croma:mcp:{nombre}")
    candidatas: list[FuenteOficial] = []
    for b in resp.content:
        if b.type == "mcp_tool_result" and not b.is_error:
            texto = " ".join(getattr(x, "text", "") for x in (b.content or []))
            candidatas += _candidatas(usos.get(b.tool_use_id, ""), texto)
    # Las sentencias ancla de la tarjeta también se pueden citar.
    candidatas += [FuenteOficial(titulo=j.numero, url=j.url, tipo="sentencia") for j in card.jurisprudencia]
    # El texto que vale es el que viene después de la última búsqueda ("Voy a buscar…" no se muestra).
    ultimo = max((i for i, b in enumerate(resp.content) if b.type == "mcp_tool_result"), default=-1)
    respuesta = "".join(b.text for b in resp.content[ultimo + 1:] if b.type == "text").strip()
    if not respuesta:
        raise LLMError(f"sin texto (stop_reason={resp.stop_reason})")
    return respuesta, candidatas
