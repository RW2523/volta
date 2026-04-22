from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from app.core.notifier import OrchestratorNotifier
from app.core.state import SessionRuntime
from app.ws.schemas import (
    ServerEventResponseCitations,
    ServerEventResponseComplete,
    ServerEventResponseStart,
    ServerEventResponseText,
    ServerEventResponseUiDetail,
    ServerEventRoomUpdate,
    ServerEventTranscriptFinal,
    ServerEventTranscriptPartial,
    ServerEventStateChange,
)


class WsOrchestratorNotifier(OrchestratorNotifier):
    """Bridges orchestrator runtime + STT events to WebSocket JSON (`architecture.md` §10.2)."""

    def __init__(
        self,
        session_id: str,
        send_json_model: Callable[[Any], Awaitable[None]],
    ) -> None:
        self._session_id = session_id
        self._send = send_json_model

    async def on_runtime_changed(self, runtime: SessionRuntime) -> None:
        await self._send(
            ServerEventStateChange(
                type="state_change",
                primary=runtime.primary.value,
                muted=runtime.muted,
                speech_output_allowed=runtime.flags.speech_output_allowed,
                session_id=self._session_id,
                flags={
                    "silent_review_enabled": runtime.flags.silent_review_enabled,
                    "room_mode_enabled": runtime.flags.room_mode_enabled,
                    "manual_verify_active": runtime.flags.manual_verify_active,
                    "rules_enabled": runtime.flags.rules_enabled,
                    "source_preview_open": runtime.flags.source_preview_open,
                },
                hand_raise_pending=runtime.hand_raise_pending,
                room_speech_armed=runtime.room_speech_armed,
            )
        )

    async def on_transcript_partial(self, text: str, segment_id: str | None) -> None:
        await self._send(
            ServerEventTranscriptPartial(
                type="transcript_partial",
                text=text,
                segment_id=segment_id,
                is_final=False,
            )
        )

    async def on_transcript_final(
        self,
        text: str,
        *,
        role: str,
        confidence: float | None,
        timing: dict[str, Any] | None,
    ) -> None:
        await self._send(
            ServerEventTranscriptFinal(
                type="transcript_final",
                text=text,
                role="user" if role == "user" else "assistant",
                turn_id=None,
                confidence=confidence,
                timing=timing,
            )
        )

    async def on_response_started(self, response_id: str | None) -> None:
        await self._send(ServerEventResponseStart(type="response_start", response_id=response_id))

    async def on_response_text_delta(self, text: str, response_id: str | None) -> None:
        await self._send(ServerEventResponseText(type="response_text", text=text, response_id=response_id))

    async def on_response_ui_detail(self, text: str, response_id: str | None) -> None:
        await self._send(ServerEventResponseUiDetail(type="response_ui_detail", text=text, response_id=response_id))

    async def on_response_citations_payload(
        self,
        citations: list[dict[str, Any]],
        response_id: str | None,
        *,
        evidence_class: str | None = None,
        evidence_decision: dict[str, Any] | None = None,
    ) -> None:
        await self._send(
            ServerEventResponseCitations(
                type="response_citations",
                citations=citations,
                response_id=response_id,
                evidence_class=evidence_class,
                evidence_decision=evidence_decision,
            )
        )

    async def on_response_complete_event(self, response_id: str | None) -> None:
        await self._send(ServerEventResponseComplete(type="response_complete", response_id=response_id))

    async def on_room_update(self, payload: dict[str, Any]) -> None:
        kind = str(payload.get("kind") or "")
        rest = {k: v for k, v in payload.items() if k != "kind"}
        await self._send(
            ServerEventRoomUpdate(
                type="room_update",
                session_id=self._session_id,
                kind=kind or None,
                payload=rest if rest else None,
            )
        )
