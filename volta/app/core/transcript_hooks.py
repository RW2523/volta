from __future__ import annotations

from typing import Any, Protocol

from app.services.stt.streaming import SttFinal, SttPartial


class TranscriptHooks(Protocol):
    """Optional persistence for streaming segments vs merged turns (`requirements.md` transcript levels)."""

    async def on_stt_partial(self, ev: SttPartial) -> None: ...

    async def on_stt_final_user(self, ev: SttFinal) -> None: ...

    async def on_interruption(self, reason: str) -> None: ...

    async def on_latency(self, stage: str, ms: float, meta: dict[str, Any] | None) -> None: ...

    async def on_user_turn_routed(self, utterance: str, route: str) -> None: ...

    async def on_assistant_response_complete(
        self,
        *,
        content: str,
        route: str | None,
        citations: list[Any] | None = None,
        evidence_decision: dict[str, Any] | None = None,
        evidence_used: dict[str, Any] | None = None,
    ) -> None: ...
