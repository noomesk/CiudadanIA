"""POST /v1/chat/stream · Server-Sent Events (respaldo para texto)."""
from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.security import RATE_LIMIT_MESSAGE, sessions
from app.pipeline import orchestrator
from app.schemas.models import ChatRequest
from app.schemas.ws import DoneMsg, ErrorMsg, SessionMsg

router = APIRouter(prefix="/v1", tags=["chat"])


def _sse(msg) -> str:
    return f"data: {msg.model_dump_json()}\n\n"


@router.post(
    "/chat/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}, "description": "Eventos del protocolo (ver docs/ws-protocol.md)"}},
)
async def chat_stream(req: ChatRequest) -> StreamingResponse:
    token = await sessions.ensure(req.session_token)

    async def events() -> AsyncIterator[str]:
        yield _sse(SessionMsg(session_token=token))
        if not await sessions.allow(token):
            yield _sse(ErrorMsg(code="rate_limited", message=RATE_LIMIT_MESSAGE))
            yield _sse(DoneMsg())
            return
        inp = orchestrator.PipelineInput(text=req.text, codigo_dane=req.codigo_dane, lat=req.lat, lon=req.lon,
                                         answers=req.answers, session_token=token, channel="sse")
        async for msg in orchestrator.run(inp):
            yield _sse(msg)

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
