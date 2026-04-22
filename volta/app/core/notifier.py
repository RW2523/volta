"""
Outbound notifications from the orchestrator to the transport / UI layer.
"""

from __future__ import annotations

from typing import Any, Protocol

from app.core.state import SessionRuntime


class OrchestratorNotifier(Protocol):
    async def on_runtime_changed(self, runtime: SessionRuntime) -> None: ...

    async def on_transcript_partial(self, text: str, segment_id: str | None) -> None: ...

    async def on_transcript_final(
        self,
        text: str,
        *,
        role: str,
        confidence: float | None,
        timing: dict[str, Any] | None,
    ) -> None: ...

    async def on_response_started(self, response_id: str | None) -> None: ...

    async def on_response_text_delta(self, text: str, response_id: str | None) -> None: ...

    async def on_response_ui_detail(self, text: str, response_id: str | None) -> None: ...

    async def on_response_citations_payload(
        self,
        citations: list[dict[str, Any]],
        response_id: str | None,
        *,
        evidence_class: str | None = None,
        evidence_decision: dict[str, Any] | None = None,
    ) -> None: ...

    async def on_response_complete_event(self, response_id: str | None) -> None: ...

    async def on_room_update(self, payload: dict[str, Any]) -> None: ...
