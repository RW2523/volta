"""
VAD controller boundary — Silero primary, optional WebRTC pre-gate (`architecture.md` §6.4).

Emits only events; does not route content.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

VadEventKind = Literal["speech_start", "speech_end", "end_of_turn", "barge_in"]


@dataclass(frozen=True)
class VadEvent:
    kind: VadEventKind
    payload: dict[str, Any] = field(default_factory=dict)


class VadControllerPort(Protocol):
    def reset(self) -> None:
        """Reset internal VAD state (new session / reconnect)."""

    async def ingest_pcm(self, frame: bytes) -> list[VadEvent]:
        """Primary Silero path; optional WebRTC pre-gate may run inside implementations."""


class SileroVadStub(VadControllerPort):
    """Placeholder until Silero is integrated; emits no events by default."""

    def reset(self) -> None:
        return

    async def ingest_pcm(self, _frame: bytes) -> list[VadEvent]:
        return []


class EmittingVadStub:
    """Test helper: emit `end_of_turn` after `emit_after_frames` PCM frames."""

    def __init__(self, emit_after_frames: int = 3) -> None:
        self.emit_after_frames = emit_after_frames
        self._frames = 0
        self._armed = True

    def reset(self) -> None:
        self._frames = 0
        self._armed = True

    async def ingest_pcm(self, _frame: bytes) -> list[VadEvent]:
        if not self._armed:
            return []
        self._frames += 1
        if self._frames >= self.emit_after_frames:
            self._armed = False
            return [VadEvent(kind="end_of_turn", payload={"stub": True})]
        if self._frames == 1:
            return [VadEvent(kind="speech_start", payload={})]
        return []
