"""Configuración leída de variables de entorno (apps/api/.env)."""
from functools import lru_cache
from pathlib import Path
import json
from typing import Annotated, Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # LLM
    llm_provider: Literal["auto", "anthropic", "mock"] = "auto"
    anthropic_api_key: str = ""
    model_fast: str = "claude-haiku-5-5"
    model_smart: str = "claude-sonnet-5-5"  # spec 03 R6
    # Arma los casos nuevos en segundo plano: no suma tiempo de respuesta. Sonnet fue más rápido y más preciso
    # que Haiku con la misma evidencia (enlazó normas de SIDN y eligió mejor la rama).
    model_case: str = "claude-sonnet-5-5"
    # Esfuerzo de la redacción. "low": primera palabra en ~0,5 s en vez de ~5 s (medido 12-dic).
    compose_effort: str = "low"
    llm_timeout_s: float = 30.0

    # RAG
    embeddings_provider: Literal["lexical", "voyage"] = "lexical"
    voyage_api_key: str = ""
    voyage_model: str = "voyage-4-lite"

    # DB
    db_backend: Literal["local", "postgres"] = "local"
    database_url: str = ""
    redis_url: str = ""  # vacío = sesiones y límites en memoria
    data_dir: Path = REPO_ROOT / "data"

    # Jev (TypeSafe) y Croma: se activan al poner la llave
    typesafe_api_key: str = ""
    typesafe_url: str = "https://api.typesafe.ai"
    jev_timeout_s: float = 2.5
    croma_api_key: str = ""
    croma_timeout_s: float = 6.0
    # Cuándo se buscan fuentes oficiales (casos verificados y SUIT con Croma) además de la taxonomía:
    # si Jev dice que el tema encaja por debajo de este valor, o si Jev no responde y la confianza es menor
    # que `croma_confianza_min`. Antes era 0,50 fijo y sin Jev nunca se consultaba.
    croma_encaje_min: float = 0.65
    croma_confianza_min: float = 0.80
    # Sin Jev, un caso ya guardado en la base se usa si se parece al menos esto (coseno de Voyage): así no se vuelve a Croma.
    base_similitud_min: float = 0.85
    # Preguntas sobre leyes o sentencias en /v1/explicar: Claude consulta Croma por MCP (solo herramientas públicas).
    croma_mcp: bool = True
    croma_mcp_url: str = "https://api.croma.run/mcp"
    croma_mcp_timeout_s: float = 30.0

    # Observabilidad
    observability_backend: Literal["jsonl", "clickhouse", "none"] = "jsonl"
    events_path: Path = REPO_ROOT / "var" / "events.jsonl"
    interacciones_path: Path = REPO_ROOT / "var" / "interacciones.jsonl"  # clics del front, en local
    clickhouse_url: str = ""
    clickhouse_user: str = ""
    clickhouse_password: str = ""
    # Curaduría automática (spec 06): revisión con Sonnet después de responder
    curaduria: bool = True
    curaduria_muestreo: float = 0.3   # parte de las respuestas `coincidencia` que se revisan (las demás, todas)
    # Tablero /monitor (HTTP Basic). Sin contraseña, /monitor responde 404.
    monitor_user: str = "monitor"
    monitor_password: str = ""
    # Métricas ciudadanas públicas (GET /v1/publico/metricas/*, POST /v1/metricas/eventos)
    metricas_publicas: bool = True
    metricas_k_min: int = 5               # k-anonimato: no se publica ningún conteo menor (no baja de 5)
    metricas_k_proteccion: int = 10       # más alto para protección y violencia
    metricas_cache_s: int = 60
    metricas_por_minuto: int = 60         # consultas GET por IP
    metricas_eventos_por_minuto: int = 60  # eventos del front por IP
    # true: la API no arranca si algún servicio quedó en su alternativa local (ver GET /v1/servicios)
    require_cloud: bool = False

    # Voz
    stt_provider: Literal["mock", "example_real"] = "mock"
    stt_api_key: str = ""
    # Lectura en voz alta de la respuesta (POST /v1/voz): VoiceStudio/OmniVoice en el PC del equipo, por un túnel.
    # Sin VOZ_URL queda apagada (503). Ver scripts/voz_pc y docs/contrato-api.md.
    voz_url: str = ""                     # p. ej. https://<dominio>.ngrok-free.app (sin la ruta)
    voz_api_key: str = ""                 # la VOICESTUDIO_API_KEY del contenedor
    voz_modelo: str = "omnivoice"
    # Perfil de VoiceStudio. Debe ser un perfil bloqueado: "alloy" y los demás nombres de OpenAI no son una voz fija
    # (OmniVoice inventa una distinta en cada audio). "co-neutro" se crea en el PC (scripts/voz_pc/README.md).
    voz_voz: str = "co-neutro"
    voz_semilla: int | None = 20261213    # misma semilla en cada audio: la voz no varía entre frases
    # Voz colombiana por región: JSON {habla: perfil de VoiceStudio}, p. ej. {"neutro": "co-bogota", "paisa": "co-paisa"}.
    # Cada perfil es una voz clonada de una grabación (con consentimiento). Sin la región, usa "neutro" y luego VOZ_VOZ.
    voz_voces: Annotated[dict[str, str], NoDecode] = {}

    @field_validator("voz_voces", mode="before")
    @classmethod
    def _voces(cls, v: object) -> object:
        """Vacía o mal escrita = sin voces por región (la voz no debe tumbar la API)."""
        if isinstance(v, str):
            try:
                v = json.loads(v) if v.strip() else {}
            except ValueError:
                return {}
        return {str(k): str(p) for k, p in v.items()} if isinstance(v, dict) else {}
    voz_idioma: str = "es"
    voz_velocidad: float = 1.0            # 0,25 a 4,0
    voz_instrucciones: str = ""           # etiquetas de OmniVoice, p. ej. "female, middle-aged, low pitch" (el texto libre se ignora)
    voz_formato: Literal["mp3", "opus", "aac", "wav"] = "mp3"
    voz_timeout_s: float = 120.0  # la 1.ª generación tras reiniciar el PC puede pasar de 60 s
    voz_max_caracteres: int = 1500
    voz_por_minuto: int = 30              # por IP: en una conversación por voz cada respuesta es un audio
    voz_global_por_minuto: int = 40       # entre todas las personas: protege la GPU aunque usen muchas IP
    explicar_por_minuto: int = 20         # preguntas de seguimiento por IP (POST /v1/explicar)

    # Seguridad
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    rate_limit_per_min: int = 20          # por sesión
    rate_limit_ip_per_min: int = 60       # por IP (con hash): varias personas pueden compartir una red
    trust_proxy: bool = False             # True solo detrás de un proxy que escriba x-forwarded-for (Vercel)

    # Pipeline
    clarify_confidence_threshold: float = 0.6
    triage_stops_flow: bool = True
    extract_timeout_s: float = 20.0
    evidence_budget_s: float = 30.0       # spec 03: espera máxima por fuentes oficiales
    turn_budget_s: float = 55.0           # spec 03 R8: ninguna respuesta pasa de 60 s
    waiting_every_s: float = 6.0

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
