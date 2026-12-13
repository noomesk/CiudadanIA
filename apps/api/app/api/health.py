from fastapi import APIRouter

from app.config import get_settings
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
        "taxonomy_version": store.taxonomy.get("version"),
        "submaterias": len(store.submaterias),
        "offices": sum(map(len, store.sedes.values())),
        "rules_version": default_rules().version,
    }
