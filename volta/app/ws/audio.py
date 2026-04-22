from __future__ import annotations

import json
import logging
import uuid
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import SessionRecord
from app.services.rag.live_grounding import LiveKnowledgeGrounding
from app.services.transcript_persistence import DbTranscriptHooks
from app.ws.schemas import ServerEventError, parse_client_control_message, server_event_json
from app.ws.session import WsAudioSession

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/audio")
async def audio_websocket(websocket: WebSocket) -> None:
    """
    Streaming-first audio control (`architecture.md` §10.2).

    - Client → server: binary int16 mono PCM @ 16 kHz, or JSON control messages.
    - Server → client: JSON events and optional binary PCM TTS frames (TTS not active in Phase 3).
    """
    await websocket.accept()
    session_id = websocket.query_params.get("session_id") or "default"
    factory: async_sessionmaker[AsyncSession] | None = getattr(
        websocket.app.state, "async_session_factory", None
    )
    transcript_hooks = None
    room_sid: uuid.UUID | None = None
    if factory is not None:
        try:
            sid_uuid = uuid.UUID(session_id)
        except ValueError:
            sid_uuid = None
        else:
            async with factory() as s:
                rec = await s.get(SessionRecord, sid_uuid)
                if rec is not None:
                    transcript_hooks = DbTranscriptHooks(factory, sid_uuid)
                    room_sid = sid_uuid
    knowledge_grounding = None
    if getattr(websocket.app.state, "qdrant_client", None) is not None:
        knowledge_grounding = LiveKnowledgeGrounding(websocket.app)
    session = WsAudioSession(
        websocket,
        session_id=session_id,
        transcript_hooks=transcript_hooks,
        knowledge_grounding=knowledge_grounding,
        room_intel_factory=factory if room_sid is not None else None,
        room_session_id=room_sid,
    )

    await session.send_state()

    try:
        while True:
            message = await websocket.receive()
            mtype = message.get("type")

            if mtype == "websocket.disconnect":
                break

            if "bytes" in message and message["bytes"] is not None:
                data = message["bytes"]
                await session.on_pcm_frame(data)
                continue

            if "text" in message and message["text"] is not None:
                raw = message["text"]
                try:
                    payload: dict[str, Any] = json.loads(raw)
                except json.JSONDecodeError as e:
                    await websocket.send_text(
                        server_event_json(
                            ServerEventError(
                                type="error",
                                code="invalid_json",
                                message=str(e),
                            )
                        )
                    )
                    continue

                if not isinstance(payload, dict) or "type" not in payload:
                    await websocket.send_text(
                        server_event_json(
                            ServerEventError(
                                type="error",
                                code="invalid_message",
                                message="control frame must be a JSON object with type",
                            )
                        )
                    )
                    continue

                try:
                    ctrl = parse_client_control_message(payload)
                except ValidationError as e:
                    await websocket.send_text(
                        server_event_json(
                            ServerEventError(
                                type="error",
                                code="validation_error",
                                message=str(e),
                            )
                        )
                    )
                    continue

                await session.dispatch_control(ctrl)
                continue

    except WebSocketDisconnect:
        logger.info("ws audio disconnected session_id=%s", session_id)
