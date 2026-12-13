"""Enriquecimiento con Croma (spec 05): la base de casos crece con cada problema que no cubría bien.

Cuando la taxonomía no encaja, después de responder y en segundo plano:
1. Se consulta Croma en paralelo, 12 s por llamada: normas (SIDN), páginas oficiales de entidades,
   trámites (SUIT) y sentencias de la Corte Constitucional. La consulta es el tema abstraído (rama y
   2 a 6 palabras genéricas): nunca el relato.
2. El modelo rápido arma un `Caso` con la estructura de la base, solo con esa evidencia.
3. El código verifica cada dato: la autoridad aparece con su nombre en una página oficial de la evidencia,
   la norma está en SIDN y no está derogada, la rama es de la taxonomía. Lo que no se comprueba se descarta.
4. Se guarda como `verificado_auto`. Si ya hay un caso casi igual (similitud >= 0,92), sube su versión.
5. Cada intento queda en `enriquecimientos`, con o sin caso guardado.

La próxima persona con ese problema lo encuentra en la base (`refine.find`) en milisegundos.
"""
from __future__ import annotations

import asyncio
import logging
import time
import unicodedata
from datetime import UTC, datetime

import httpx
import psycopg
from psycopg_pool import PoolTimeout

from app.db import postgres
from app.db.local_store import LocalStore
from app.integrations import croma
from app.integrations.redis_store import digest, get_redis
from app.llm.client import LLMClient, LLMError
from app.observability import meter
from app.pipeline import refine, verify_log
from app.schemas.caso import Autoridad, Caso, CasoPropuesta, Fuente
from app.schemas.models import Extraction

log = logging.getLogger(__name__)
CALL_S = 12.0
LOCK_S = 120
SAME_CASE = 0.92
MAX_AUTHORITIES = 3
_ERRORS = (psycopg.Error, PoolTimeout, httpx.HTTPError, KeyError, ValueError)
_running: set[str] = set()
_tasks: set[asyncio.Task] = set()
_STOP = {"de", "del", "la", "las", "los", "el", "y", "e", "para", "en", "a", "por", "con"}


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).replace(".", " ").split())


def same_entity(said: str, source: str) -> bool:
    """El nombre que escribió el modelo corresponde a la entidad de la página oficial."""
    a, b = _plain(said), _plain(source)
    if not a or not b:
        return False
    if a in b or b in a:
        return True
    wa, wb = set(a.split()) - _STOP, set(b.split()) - _STOP
    return bool(wa and wb) and len(wa & wb) / min(len(wa), len(wb)) >= 0.6


def key(ext: Extraction) -> str:
    return digest(ext.rama_id, _plain(ext.busqueda))


def topic(ext: Extraction, store: LocalStore) -> dict:
    """Lo único que sale hacia Croma y el modelo: rama, submateria cercana y palabras genéricas."""
    sub = store.submaterias.get(ext.submateria_id) or {}
    return {
        "busqueda": " ".join(ext.busqueda.split()[:6]),
        "rama": (store.ramas.get(ext.rama_id) or {}).get("rama", ""),
        "submateria_cercana": sub.get("submateria", ""),
        "ramas_validas": {k: v.get("rama", "") for k, v in store.ramas.items()},
    }


async def collect(query: str, procedures: list[croma.Procedure]) -> tuple[dict, list[croma.Ruling], list[str]]:
    """Las cuatro fuentes en paralelo. Si ya hay trámites de SUIT de este turno, no se vuelven a pedir."""
    calls = {
        "sidn_norms_search": croma.search_norms(query, timeout_s=CALL_S),
        "gov_pages_search": croma.search_pages(query, timeout_s=CALL_S),
        "corte_constitucional_rulings_search": croma.search_rulings(query, timeout_s=CALL_S),
    }
    if not procedures:
        calls["suit_procedures_search"] = croma.search_procedures(query, timeout_s=CALL_S)
    got = dict(zip(calls, await asyncio.gather(*calls.values(), return_exceptions=True), strict=True))
    ok = {k: v for k, v in got.items() if isinstance(v, list)}
    procs = procedures or ok.get("suit_procedures_search", [])
    evidence = {
        "tramites": [{"entidad": p.entidad, "nombre": p.nombre, "proposito": p.proposito, "url": p.url}
                     for p in procs if refine.verified(p)],
        "paginas": [{"entidad": p.entidad, "titulo": p.titulo, "url": p.url} for p in ok.get("gov_pages_search", [])],
        "normas": [{"titulo": n.titulo, "asunto": n.asunto, "derogada": n.derogada, "url": n.url}
                   for n in ok.get("sidn_norms_search", [])],
    }
    tools = [k for k, v in ok.items() if v] + (["suit_procedures_search"] if procedures else [])
    return evidence, ok.get("corte_constitucional_rulings_search", []), sorted(set(tools))


def verify(prop: CasoPropuesta, evidence: dict, ext: Extraction, store: LocalStore,
           rulings: list[croma.Ruling], tools: list[str]) -> tuple[Caso | None, int]:
    """Código, no el modelo: solo queda lo que se puede comprobar contra la evidencia oficial."""
    entities = {x["url"]: x["entidad"] for x in evidence["tramites"] + evidence["paginas"] if croma.is_official(x["url"])}
    norms = {_plain(n["titulo"]): n for n in evidence["normas"] if not n["derogada"]}
    kept, dropped = [], 0
    for a in prop.autoridades[:MAX_AUTHORITIES]:
        source = entities.get(a.evidencia_url.strip())
        if not source or not same_entity(a.nombre, source):
            dropped += 1
            continue
        norm = norms.get(_plain(a.norma_aplicable)) if a.norma_aplicable else None
        dropped += bool(a.norma_aplicable and not norm)
        kept.append(Autoridad(nombre=a.nombre.strip(), tipo_entidad=a.tipo_entidad, para_que_sirve=a.para_que_sirve.strip(),
                              norma_aplicable=norm["titulo"] if norm else "", norma_url=norm["url"] if norm else "",
                              requisito_clave=a.requisito_clave.strip(), evidencia_url=a.evidencia_url.strip()))
    # La rama sale del relato si la taxonomía la reconoció; si no, la que eligió el modelo, siempre de la lista cerrada.
    rama = next((r for r in (ext.rama_id, prop.categoria.strip()) if r in store.ramas), "")
    if not kept or not rama:
        return None, dropped + len(prop.autoridades[MAX_AUTHORITIES:])
    now = datetime.now(UTC).isoformat(timespec="seconds")
    sub = ext.submateria_id if ext.submateria_id in store.submaterias else ""
    caso = Caso(
        id_caso="", tema=prop.tema.strip(), categoria=rama, rama=store.ramas[rama].get("rama", ""),
        submateria_cercana=sub, palabras_clave=prop.palabras_clave[:10], casos_ejemplo=prop.casos_ejemplo[:3],
        autoridades=kept, criterio_remision=prop.criterio_remision.strip(),
        jurisprudencia=[r.url for r in rulings][:3],
        fuente=Fuente(urls=sorted({a.evidencia_url for a in kept} | {a.norma_url for a in kept if a.norma_url}),
                      consultado_en=now, herramientas=tools),
        actualizado_en=now,
    )
    return caso, dropped


def case_text(caso: Caso) -> str:
    """Lo que se indexa con Voyage para encontrarlo después."""
    return "\n".join([caso.tema, " ".join(caso.palabras_clave), *caso.casos_ejemplo,
                      *(f"{a.nombre}: {a.para_que_sirve}" for a in caso.autoridades)])


def _store(caso: Caso, case_key: str) -> tuple[str, str]:
    vector = refine.embed(case_text(caso), "document", 10)
    near = postgres.nearest_case(vector)
    case_id, result = (near[0], "version_nueva") if near and near[1] >= SAME_CASE else (f"caso:{case_key[:16]}", "nuevo")
    caso.id_caso = case_id
    postgres.save_case(case_id, caso.model_dump_json(), "croma:enriquecimiento", vector)
    return case_id, result


async def _lock(case_key: str) -> bool:
    """Un solo enriquecimiento por tema a la vez, también entre réplicas si hay Redis."""
    if case_key in _running:
        return False
    async def take(r) -> bool:  # False si otro ya lo tiene; None (Redis caído) deja seguir
        return bool(await r.set(f"enriq:{case_key}", "1", nx=True, ex=LOCK_S))

    cache = get_redis()
    if cache and await cache.call(take) is False:
        return False
    _running.add(case_key)
    return True


async def run(ext: Extraction, llm: LLMClient, store: LocalStore,
              procedures: list[croma.Procedure] | None = None) -> dict | None:
    """Un intento completo. Devuelve la fila de la bitácora, o None si no correspondía."""
    if not (refine.enabled() and ext.busqueda.strip()):
        return None
    case_key = key(ext)
    if not await _lock(case_key):
        return None
    m = meter.start()  # su propio medidor: el turno que lo lanzó ya se registró
    t0, row = time.monotonic(), {"clave": case_key, "rama": ext.rama_id}
    try:
        data = topic(ext, store)
        evidence, rulings, tools = await collect(data["busqueda"], procedures or [])
        row["herramientas"] = tools
        if not (evidence["tramites"] or evidence["paginas"]):
            row["resultado"] = "sin_fuente_oficial"
        else:
            caso, row["descartadas"] = verify(await llm.structure_case(data, evidence), evidence, ext, store, rulings, tools)
            if caso is None:
                row["resultado"] = "sin_fuente_oficial"
            else:
                row["caso_id"], row["resultado"] = await asyncio.to_thread(_store, caso, case_key)
                row["autoridades"] = len(caso.autoridades)
                row["normas"] = sum(bool(a.norma_url) for a in caso.autoridades)
    except (LLMError, *_ERRORS) as exc:
        log.warning("Enriquecimiento sin terminar: %s", type(exc).__name__)
        row["resultado"] = "error"
    finally:
        _running.discard(case_key)
    row["ms"] = int((time.monotonic() - t0) * 1000)
    try:
        await asyncio.to_thread(postgres.log_enrichment, row)
    except _ERRORS as exc:
        log.warning("Bitácora de enriquecimiento no guardada: %s", type(exc).__name__)
    log.info("enriquecimiento %s %s en %d ms", row["resultado"], row.get("caso_id", ""), row["ms"])
    verify_log.log_event({
        "ts": datetime.now(UTC).isoformat(), "channel": "fondo", "mode": "enriquecimiento",
        "llm_provider": getattr(llm, "name", ""), "rama": ext.rama_id or "", "resultado": row["resultado"],
        "error_code": "", "latency_ms": {"total": row["ms"]}, **m.fields(),
    })
    return row


def in_background(ext: Extraction, llm: LLMClient, store: LocalStore,
                  procedures: list[croma.Procedure] | None = None) -> None:
    """Fuera del tiempo de respuesta: la persona no espera a Croma."""
    if refine.enabled() and ext.busqueda.strip():
        task = asyncio.create_task(run(ext, llm, store, procedures))
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)
