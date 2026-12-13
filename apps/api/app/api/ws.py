"""WebSocket /v1/ws · texto y voz (protocolo en docs/ws-protocol.md)."""
from __future__ import annotations

import asyncio
import base64
import binascii
from collections.abc import AsyncIterator

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from pydantic import ValidationError

from app.api.security import RATE_LIMIT_MESSAGE, client_ip, origin_allowed, sessions
from app.pipeline import orchestrator
from app.schemas.ws import (
    AudioChunk,
    AudioEnd,
    DeleteSession,
    DoneMsg,
    ErrorMsg,
    LocationMsg,
    SessionDeleted,
    SessionMsg,
    StartSession,
    TextMsg,
    TranscriptFinal,
    TranscriptPartial,
    client_message_adapter,
)
from app.voice.stt_base import get_stt

router = APIRouter(tags=["ws"])
MAX_AUDIO_CHUNKS = 2_400  # ~10 min a 250 ms por trozo


async def _send(ws: WebSocket, msg) -> None:
    await ws.send_text(msg.model_dump_json())


@router.websocket("/v1/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    if not origin_allowed(ws.headers.get("origin")):
        await ws.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    await ws.accept()
    token: str | None = None
    session_mode = "text"
    location: dict = {}
    audio_q: asyncio.Queue[bytes | None] | None = None
    stt_task: asyncio.Task | None = None

    async def run_pipeline(text: str, mode: str, **extra) -> None:
        assert token is not None
        if not await sessions.allow(token, client_ip(ws)):
            await _send(ws, ErrorMsg(code="rate_limited", message=RATE_LIMIT_MESSAGE))
            await _send(ws, DoneMsg())
            return
        inp = orchestrator.PipelineInput(text=text, session_token=token, channel="ws", mode=mode,
                                         **location, **extra)
        async for msg in orchestrator.run_safe(inp):
            await _send(ws, msg)

    async def run_stt(q: asyncio.Queue[bytes | None]) -> None:
        async def chunks() -> AsyncIterator[bytes]:
            while (item := await q.get()) is not None:
                yield item

        final_text = ""
        async for ev in get_stt().transcribe_stream(chunks()):
            if ev.is_final:
                final_text = ev.text
                await _send(ws, TranscriptFinal(text=ev.text))
            else:
                await _send(ws, TranscriptPartial(text=ev.text))
        if final_text:
            await run_pipeline(final_text, "voice", via="voz_tiempo_real")

    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = client_message_adapter.validate_json(raw)
            except ValidationError:
                await _send(ws, ErrorMsg(code="bad_message", message="Mensaje no válido."))
                continue

            if isinstance(msg, StartSession):
                token = await sessions.ensure(msg.session_token)
                session_mode = msg.mode
                await _send(ws, SessionMsg(session_token=token))
                continue
            if token is None:
                await _send(ws, ErrorMsg(code="no_session", message="Primero envía start_session."))
                continue

            if isinstance(msg, LocationMsg):
                location = msg.model_dump(exclude={"type"}, exclude_none=True)
            elif isinstance(msg, TextMsg):
                await run_pipeline(msg.text, session_mode, foto=msg.foto, answers=msg.answers, hechos=msg.hechos, via=msg.via)
            elif isinstance(msg, DeleteSession):
                await sessions.delete(token)
                token, location = None, {}
                await _send(ws, SessionDeleted())
            elif isinstance(msg, AudioChunk):
                if audio_q is None:
                    audio_q = asyncio.Queue(maxsize=MAX_AUDIO_CHUNKS)
                    stt_task = asyncio.create_task(run_stt(audio_q))
                try:
                    audio_q.put_nowait(base64.b64decode(msg.data, validate=True))
                except (binascii.Error, asyncio.QueueFull):
                    await _send(ws, ErrorMsg(code="bad_audio", message="No pudimos recibir el audio."))
            elif isinstance(msg, AudioEnd):
                if audio_q is not None and stt_task is not None:
                    await audio_q.put(None)
                    await stt_task
                audio_q, stt_task = None, None
    except WebSocketDisconnect:
        pass
    finally:
        if stt_task and not stt_task.done():
            stt_task.cancel()
