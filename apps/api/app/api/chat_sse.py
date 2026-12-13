"""POST /v1/chat/stream · Server-Sent Events (respaldo para texto)."""
from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.api.security import RATE_LIMIT_MESSAGE, client_ip, sessions
from app.pipeline import orchestrator
from app.schemas.models import ChatRequest
from app.schemas.ws import DoneMsg, ErrorMsg, SessionDeleted, SessionMsg

router = APIRouter(prefix="/v1", tags=["chat"])


def _sse(msg) -> str:
    return f"data: {msg.model_dump_json()}\n\n"


@router.post(
    "/chat/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}, "description": "Eventos del protocolo (ver docs/ws-protocol.md)"}},
)
async def chat_stream(req: ChatRequest, request: Request) -> StreamingResponse:
    token, ip = await sessions.ensure(req.session_token), client_ip(request)

    async def events() -> AsyncIterator[str]:
        yield _sse(SessionMsg(session_token=token))
        if not await sessions.allow(token, ip):
            yield _sse(ErrorMsg(code="rate_limited", message=RATE_LIMIT_MESSAGE))
            yield _sse(DoneMsg())
            return
        inp = orchestrator.PipelineInput(text=req.text, foto=req.foto, codigo_dane=req.codigo_dane, lat=req.lat, lon=req.lon,
                                         answers=req.answers, hechos=req.hechos, session_token=token, channel="sse",
                                         via=req.via)
        async for msg in orchestrator.run_safe(inp):
            yield _sse(msg)

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


class DeleteRequest(BaseModel):
    session_token: str = Field(min_length=1, max_length=200)


@router.post("/session/delete", response_model=SessionDeleted)
async def delete_session(req: DeleteRequest) -> SessionDeleted:
    """Borra la sesión anónima. El relato no se guarda en ningún almacén."""
    await sessions.delete(req.session_token)
    return SessionDeleted()
