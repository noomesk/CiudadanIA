"""CiudadanIA · ¿A qué puerta toco? — API."""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import chat_sse, checks, contract, explicar, health, monitor, offices, publico, voz, ws
from app.api.registro import CorsPublico, RegistroExplicar
from app.config import get_settings
from app.db import directorio, entities, turnos
from app.db.local_store import get_store
from app.db.postgres import get_pool
from app.observability.clickhouse import ClickHouseSink, get_interaction_sink, get_sink
from app.rules.engine import default_rules
from app.schemas.ws import CONTRACT_VERSION


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_store()       # carga data/ una sola vez (~2 s)
    default_rules()   # valida los YAML al arrancar
    s = get_settings()
    if s.require_cloud and (local := checks.not_in_cloud()):
        raise RuntimeError(f"REQUIRE_CLOUD=true pero estos servicios no están en la nube: {', '.join(local)}")
    if s.db_backend == "postgres" and s.database_url:
        get_pool()    # abre la conexión antes de la primera consulta
    await asyncio.to_thread(entities.load)  # matriz de materias por entidades (base o JSON)
    await asyncio.to_thread(directorio.load)  # centros de conciliación y plataformas en línea
    for sink in (get_sink(), get_interaction_sink()):
        if isinstance(sink, ClickHouseSink):
            sink.start()
    # Abre las conexiones (Redis, Postgres, Anthropic, ClickHouse) antes de la primera persona
    warm = asyncio.create_task(checks.run_all(use_cache=False))
    purge = asyncio.create_task(turnos.purge_every_hour()) if turnos.enabled() else None  # 7 días y se borra
    from app.pipeline import espera
    audios = espera.precalentar_en_segundo_plano()  # audio de los mensajes de espera, una vez (fase 3, punto 9)
    yield
    if audios:
        audios.cancel()
    warm.cancel()
    if purge:
        purge.cancel()


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(
        title="CiudadanIA · ¿A qué puerta toco?",
        description="Orienta a la persona hacia la autoridad competente. No es asesoría legal.",
        version=CONTRACT_VERSION,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    app.add_middleware(RegistroExplicar)  # métricas de /v1/explicar (rehacer_ruta) sin tocar el endpoint
    app.add_middleware(CorsPublico)       # va por fuera: GET /v1/publico/* con CORS abierto
    app.include_router(health.router)
    app.include_router(chat_sse.router)
    app.include_router(ws.router)
    app.include_router(offices.router)
    app.include_router(monitor.router)
    app.include_router(voz.router)
    app.include_router(explicar.router)
    app.include_router(publico.router)
    app.include_router(publico.eventos_router)
    contract.install(app)
    return app


app = create_app()
