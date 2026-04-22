"""
STT streaming boundary — Nemotron ASR target (`architecture.md` §6.5).

Emits partial/final transcripts with confidence and timing metadata (stub here).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class SttPartial:
    text: str
    segment_id: str | None = None
    confidence: float | None = None


@dataclass(frozen=True)
class SttFinal:
    text: str
    confidence: float | None = None
    timing: dict[str, Any] | None = None


SttStreamEvent = SttPartial | SttFinal


class STTStreamingPort(Protocol):
    def reset_utterance(self) -> None:
        """Clear partial buffers at utterance boundary."""

    async def ingest_pcm(self, frame: bytes) -> list[SttStreamEvent]:
        """Streaming ASR ingest; returns zero or more partial/final events."""


class NemotronSttStub(STTStreamingPort):
    """Placeholder until Nemotron streaming client exists."""

    def reset_utterance(self) -> None:
        return

    async def ingest_pcm(self, _frame: bytes) -> list[SttStreamEvent]:
        return []
