from fastapi import APIRouter, Response

from app.api.checks import DeepHealth, Servicios, run_all, servicios

from app.config import get_settings
from app.integrations.redis_store import get_redis
from app.db.local_store import get_store
from app.rules.engine import default_rules

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    s = get_settings()
    store = get_store()
    return {
        "status": "ok",
        "llm_provider": s.effective_llm_provider,
        "stt_provider": s.stt_provider,
        "db_backend": s.db_backend,
        "sessions": "redis" if get_redis() else "memory",
        "embeddings": s.embeddings_provider,
        "jev": bool(s.typesafe_api_key),
        "croma": bool(s.croma_api_key),
        "taxonomy_version": store.taxonomy.get("version"),
        "submaterias": len(store.submaterias),
        "offices": sum(map(len, store.sedes.values())),
        "rules_version": default_rules().version,
    }


@router.get("/health/deep", response_model=DeepHealth, responses={503: {"model": DeepHealth}})
async def health_deep(response: Response) -> DeepHealth:
    """Llama de verdad a cada servicio externo (resultado guardado 60 s). 503 si alguno falla."""
    report = await run_all()
    if report.status != "ok":
        response.status_code = 503
    return report


@router.get("/v1/servicios", response_model=Servicios, responses={503: {"model": Servicios}})
async def services(response: Response) -> Servicios:
    """Estado de cada servicio: de dónde sale la información (nube, local o apagado), si responde ahora y
    cuántas veces se usó el servicio o su alternativa local desde que arrancó la API. 503 si alguno no
    está en la nube, no responde o usó la alternativa local en los últimos 5 minutos."""
    report = await servicios()
    if report.status != "ok":
        response.status_code = 503
    return report
