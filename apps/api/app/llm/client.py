"""Cliente LLM: un modelo rápido para extraer y uno capaz para redactar.

- AnthropicLLM: SDK oficial de Anthropic. Modelos por variable de entorno (MODEL_FAST, MODEL_SMART).
- MockLLM: sin red ni claves. Clasifica con palabras clave de la taxonomía y redacta con plantilla.
  Sirve para tests, para la demo sin conexión y como respaldo.
"""
from __future__ import annotations

import json
from collections.abc import AsyncIterator
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from app.config import get_settings
from app.db.local_store import LocalStore, get_store
from app.llm.schemas import ExplicacionLLM, ExtractionLLM
from app.observability import meter, usage
from app.schemas.caso import AutoridadPropuesta, CasoPropuesta
from app.schemas.curaduria import InformeCuraduria
from app.schemas.models import Extraction, Photo, PhotoReading, RouteCard
from app.utils.habla import checked_trato, detect as detect_habla
from app.utils.text import roots

PROMPTS = Path(__file__).parent / "prompts"


class LLMError(RuntimeError):
    """Falla del proveedor LLM (red, cuota, rechazo). El orquestador ofrece el modo guiado."""


class LLMClient(Protocol):
    name: str

    async def extract(self, relato: str, answers: list[str]) -> Extraction: ...

    async def read_photo(self, photo: Photo) -> PhotoReading: ...

    def compose_stream(self, card: RouteCard, relato: str, voice: bool = False, said: str = "",
                       habla: str = "") -> AsyncIterator[str]: ...

    async def structure_case(self, consulta: dict, evidencia: dict) -> CasoPropuesta: ...

    async def review_turn(self, turno: dict) -> InformeCuraduria: ...

    async def explain(self, card: RouteCard, pregunta: str, historial: list[dict], voice: bool = False,
                      habla: str = "") -> ExplicacionLLM: ...


def case_user_text(consulta: dict, evidencia: dict) -> str:
    """Solo el tema abstraído y la evidencia oficial: nunca el relato."""
    def block(tag: str, rows: list[dict]) -> str:
        return f"<{tag}>\n" + "\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + f"\n</{tag}>"
    return "\n".join([f"<consulta>\n{json.dumps(consulta, ensure_ascii=False)}\n</consulta>",
                      block("tramites", evidencia.get("tramites", [])), block("paginas", evidencia.get("paginas", [])),
                      block("normas", evidencia.get("normas", []))])


def _user_text(relato: str, answers: list[str]) -> str:
    text = f"<relato>\n{relato}\n</relato>"
    if answers:
        text += "\n<respuestas_a_preguntas>\n" + "\n".join(f"- {a}" for a in answers) + "\n</respuestas_a_preguntas>"
    return text


@lru_cache
def extract_system_prompt(data_dir: Path) -> str:
    clasificador = (data_dir / "prompt_clasificador.md").read_text(encoding="utf-8")
    return (PROMPTS / "extract.md").read_text(encoding="utf-8").replace("{clasificador}", clasificador)


def explain_user_text(card: RouteCard, pregunta: str, historial: list[dict], voice: bool, habla: str) -> str:
    payload = card.model_dump(exclude={"aviso", "fuentes", "ruta_entiapp"}, exclude_none=True)  # una sola ruta ante la persona: la de la tarjeta
    turnos = "\n".join(f"Persona: {t['pregunta']}\nAsistente: {t['respuesta']}" for t in historial)
    return (f"<tarjeta>\n{json.dumps(payload, ensure_ascii=False)}\n</tarjeta>\n<historial>\n{turnos}\n</historial>\n"
            f"<habla>\n{habla or 'neutro; trato: tu'}\n</habla>\n<modo>\n{'voz' if voice else 'texto'}\n</modo>\n"
            f"<pregunta>\n{pregunta}\n</pregunta>")


def compose_system_prompt(voice: bool = False) -> str:
    text = (PROMPTS / "compose.md").read_text(encoding="utf-8")
    if not voice:
        return text
    rules = text.split("Estructura (", 1)[0]  # mismas reglas; la estructura es la de voz
    return rules + (PROMPTS / "compose_voz.md").read_text(encoding="utf-8")


# ---------------------------------------------------------------- Anthropic
class AnthropicLLM:
    name = "anthropic"

    def __init__(self) -> None:
        import anthropic

        s = get_settings()
        self._anthropic = anthropic
        # Sin api_key explícita el SDK usa ANTHROPIC_API_KEY o el perfil de `ant auth login`.
        kwargs = {"api_key": s.anthropic_api_key} if s.anthropic_api_key else {}
        self.client = anthropic.AsyncAnthropic(timeout=s.llm_timeout_s, max_retries=1, **kwargs)
        self.model_fast = s.model_fast
        self.model_smart = s.model_smart
        self.model_case = s.model_case
        self.compose_effort = s.compose_effort
        self.data_dir = s.data_dir

    async def extract(self, relato: str, answers: list[str]) -> Extraction:
        a = self._anthropic
        try:
            resp = await self.client.messages.parse(
                model=self.model_fast,
                max_tokens=4000,
                system=[{
                    "type": "text",
                    "text": extract_system_prompt(self.data_dir),
                    "cache_control": {"type": "ephemeral"},  # prompt estable -> caché
                }],
                messages=[{"role": "user", "content": _user_text(relato, answers)}],
                output_format=ExtractionLLM,
            )
        except (a.APIConnectionError, a.RateLimitError, a.APIStatusError) as exc:
            usage.fallback("anthropic")
            raise LLMError(str(exc)) from exc
        usage.ok("anthropic")
        meter.tokens(self.model_fast, resp.usage)
        if resp.stop_reason == "refusal" or resp.parsed_output is None:
            raise LLMError(f"extracción sin resultado (stop_reason={resp.stop_reason})")
        ext = resp.parsed_output.to_extraction()
        return ext.model_copy(update={"trato": checked_trato(ext.trato, relato)})

    async def read_photo(self, photo: Photo) -> PhotoReading:
        a = self._anthropic
        try:
            resp = await self.client.messages.parse(
                model=self.model_fast,
                max_tokens=1500,
                system=(PROMPTS / "photo.md").read_text(encoding="utf-8"),
                messages=[{"role": "user", "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": photo.mime, "data": photo.base64}},
                    {"type": "text", "text": "¿Qué documento es?"},
                ]}],
                output_format=PhotoReading,
            )
        except (a.APIConnectionError, a.RateLimitError, a.APIStatusError) as exc:
            usage.fallback("anthropic")
            raise LLMError(type(exc).__name__) from exc
        usage.ok("anthropic")
        meter.tokens(self.model_fast, resp.usage)
        if resp.stop_reason == "refusal" or resp.parsed_output is None:
            raise LLMError(f"foto sin lectura (stop_reason={resp.stop_reason})")
        return resp.parsed_output

    async def structure_case(self, consulta: dict, evidencia: dict) -> CasoPropuesta:
        a = self._anthropic
        try:
            resp = await self.client.messages.parse(
                model=self.model_case,
                max_tokens=3000,
                output_config={"effort": "medium"},
                system=(PROMPTS / "caso.md").read_text(encoding="utf-8"),
                messages=[{"role": "user", "content": case_user_text(consulta, evidencia)}],
                output_format=CasoPropuesta,
            )
        except (a.APIConnectionError, a.RateLimitError, a.APIStatusError) as exc:
            usage.fallback("anthropic")
            raise LLMError(type(exc).__name__) from exc
        usage.ok("anthropic")
        meter.tokens(self.model_case, resp.usage)
        if resp.stop_reason == "refusal" or resp.parsed_output is None:
            raise LLMError(f"caso sin resultado (stop_reason={resp.stop_reason})")
        return resp.parsed_output

    async def review_turn(self, turno: dict) -> InformeCuraduria:
        """Curaduría (spec 06): Sonnet revisa un turno ya respondido, con el texto redactado."""
        a = self._anthropic
        content = "\n".join(f"<{k}>\n{v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)}\n</{k}>"
                            for k, v in turno.items())
        try:
            resp = await self.client.messages.parse(
                model=self.model_smart,
                max_tokens=2000,
                output_config={"effort": "low"},
                system=[{"type": "text", "text": (PROMPTS / "curaduria.md").read_text(encoding="utf-8"),
                         "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": content}],
                output_format=InformeCuraduria,
            )
        except (a.APIConnectionError, a.RateLimitError, a.APIStatusError) as exc:
            usage.fallback("anthropic")
            raise LLMError(type(exc).__name__) from exc
        usage.ok("anthropic")
        meter.tokens(self.model_smart, resp.usage)
        if resp.stop_reason == "refusal" or resp.parsed_output is None:
            raise LLMError(f"revisión sin resultado (stop_reason={resp.stop_reason})")
        return resp.parsed_output

    async def explain(self, card: RouteCard, pregunta: str, historial: list[dict], voice: bool = False,
                      habla: str = "") -> ExplicacionLLM:
        a = self._anthropic
        try:
            resp = await self.client.messages.parse(
                model=self.model_fast,
                max_tokens=1500,
                system=[{"type": "text", "text": (PROMPTS / "explicar.md").read_text(encoding="utf-8"),
                         "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": explain_user_text(card, pregunta, historial, voice, habla)}],
                output_format=ExplicacionLLM,
            )
        except (a.APIConnectionError, a.RateLimitError, a.APIStatusError) as exc:
            usage.fallback("anthropic")
            raise LLMError(type(exc).__name__) from exc
        usage.ok("anthropic")
        meter.tokens(self.model_fast, resp.usage)
        if resp.stop_reason == "refusal" or resp.parsed_output is None:
            raise LLMError(f"explicación sin resultado (stop_reason={resp.stop_reason})")
        return resp.parsed_output

    async def compose_stream(self, card: RouteCard, relato: str, voice: bool = False,
                             said: str = "", habla: str = "") -> AsyncIterator[str]:
        a = self._anthropic
        payload = card.model_dump(exclude={"aviso", "ruta_entiapp"}, exclude_none=True)  # el texto sigue a la tarjeta
        content = f"<relato>\n{relato}\n</relato>\n<tarjeta>\n{json.dumps(payload, ensure_ascii=False)}\n</tarjeta>"
        if voice:
            content += f"\n<ya_dicho>\n{said}\n</ya_dicho>"
            if habla:
                content += f"\n<habla>\n{habla}\n</habla>"
        try:
            async with self.client.messages.stream(
                model=self.model_smart,
                max_tokens=600 if voice else 4000,
                system=[{"type": "text", "text": compose_system_prompt(voice), "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": content}],
                output_config={"effort": self.compose_effort},
            ) as stream:
                async for text in stream.text_stream:
                    yield text
                final = await stream.get_final_message()
                usage.ok("anthropic")
                meter.tokens(self.model_smart, final.usage)
                if final.stop_reason == "refusal":
                    raise LLMError("redacción rechazada")
        except (a.APIConnectionError, a.RateLimitError, a.APIStatusError) as exc:
            usage.fallback("anthropic")
            raise LLMError(str(exc)) from exc


# ---------------------------------------------------------------- Mock
class MockLLM:
    """Clasificador por palabras clave (misma idea que data/prueba_acierto.py, línea base sin IA)."""

    name = "mock"

    def __init__(self, store: LocalStore | None = None) -> None:
        self.store = store or get_store()
        self._index: dict[str, tuple[set[str], set[str]]] = {}
        for sid, s in self.store.submaterias.items():
            rama = self.store.ramas.get(s["id_rama"], {})
            self._index[sid] = (roots(s["ejemplos"] + " " + s["submateria"]), roots(rama.get("palabras_clave", "")))
        self._index["ASESORIA"] = (roots("abogado gratis quien me ayuda gratis asesoria sin plata"), set())

    async def extract(self, relato: str, answers: list[str]) -> Extraction:
        words = roots(relato + " " + " ".join(answers))
        scored = sorted(
            ((2 * len(words & strong) + len(words & weak), sid) for sid, (strong, weak) in self._index.items()),
            reverse=True,
        )
        (best_score, best), (second_score, _) = scored[0], scored[1]
        if best_score == 0:
            return Extraction(submateria_id="FUERA_DE_ALCANCE", rama_id="", confianza=0.2)
        margin = best_score - second_score
        conf = min(0.95, 0.45 + 0.1 * best_score + 0.1 * margin)
        rama = "ASESORIA" if best == "ASESORIA" else self.store.submaterias[best]["id_rama"]
        habla, trato = detect_habla(relato)
        return Extraction(submateria_id=best, rama_id=rama, confianza=round(conf, 2), habla=habla, trato=trato)

    async def read_photo(self, photo: Photo) -> PhotoReading:
        return PhotoReading(tipo_documento="documento", asunto_general="un asunto por aclarar")

    async def review_turn(self, turno: dict) -> InformeCuraduria:
        """Sin modelo no hay opinión: solo cuenta la revisión por código."""
        return InformeCuraduria()

    async def structure_case(self, consulta: dict, evidencia: dict) -> CasoPropuesta:
        """Sin modelo: la primera entidad oficial y la primera norma vigente, tal cual."""
        found = [(x["entidad"], x["url"]) for x in evidencia.get("tramites", []) + evidencia.get("paginas", [])]
        norm = next((n["titulo"] for n in evidencia.get("normas", []) if not n.get("derogada")), "")
        tema = consulta.get("busqueda") or "Trámite oficial"
        return CasoPropuesta(
            tema=tema.capitalize(), categoria=next(iter(consulta.get("ramas_validas") or {}), ""),
            palabras_clave=tema.split(), casos_ejemplo=[],
            autoridades=[AutoridadPropuesta(nombre=e, tipo_entidad="administrativa", para_que_sirve="Atiende este trámite.",
                                            norma_aplicable=norm, evidencia_url=u) for e, u in found[:1]],
        )

    async def explain(self, card: RouteCard, pregunta: str, historial: list[dict], voice: bool = False,
                      habla: str = "") -> ExplicacionLLM:
        """Sin modelo: repite lo esencial de la tarjeta (sirve para tests y como respaldo)."""
        puerta = " o ".join(d.nombre for d in card.primera_puerta) or "la entidad de la tarjeta"
        llevar = ", ".join(card.que_llevar[:2])
        texto = f"Su primera puerta es {puerta}." + (f" Lleve {llevar}." if llevar else "")
        return ExplicacionLLM(respuesta=texto, nuevo_caso=False, seccion="puertas")

    async def compose_stream(self, card: RouteCard, relato: str, voice: bool = False,
                             said: str = "", habla: str = "") -> AsyncIterator[str]:
        from app.pipeline.compose import template_text

        if voice:
            yield "En la pantalla tiene todo el detalle.\n"
            return
        for line in template_text(card).splitlines(keepends=True):
            yield line


@lru_cache
def get_llm() -> LLMClient:
    if get_settings().effective_llm_provider == "anthropic":
        return AnthropicLLM()
    return MockLLM()
