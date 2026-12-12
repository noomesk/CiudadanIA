"""Configuración leída de variables de entorno (apps/api/.env)."""
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # LLM
    llm_provider: Literal["auto", "anthropic", "mock"] = "auto"
    anthropic_api_key: str = ""
    model_fast: str = "claude-haiku-5-5"
    model_smart: str = "claude-opus-5-5"
    llm_timeout_s: float = 30.0

    # RAG
    embeddings_provider: Literal["lexical", "voyage"] = "lexical"
    voyage_api_key: str = ""
    voyage_model: str = "voyage-3.5"

    # DB
    db_backend: Literal["local", "supabase"] = "local"
    supabase_url: str = ""
    supabase_service_key: str = ""
    data_dir: Path = REPO_ROOT / "data"

    # Observabilidad
    observability_backend: Literal["jsonl", "clickhouse", "none"] = "jsonl"
    events_path: Path = REPO_ROOT / "var" / "events.jsonl"
    clickhouse_url: str = ""
    clickhouse_user: str = ""
    clickhouse_password: str = ""

    # Voz
    stt_provider: Literal["mock", "example_real"] = "mock"
    stt_api_key: str = ""

    # Seguridad
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    rate_limit_per_min: int = 20

    # Pipeline
    clarify_confidence_threshold: float = 0.6
    triage_stops_flow: bool = True

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def effective_llm_provider(self) -> str:
        if self.llm_provider == "auto":
            return "anthropic" if self.anthropic_api_key else "mock"
        return self.llm_provider


@lru_cache
def get_settings() -> Settings:
    return Settings()
