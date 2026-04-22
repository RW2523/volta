"""Grounding / RAG context passed into the LLM and UI (`requirements.md` §8, `architecture.md` §6)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, runtime_checkable

EvidenceClass = Literal["grounded", "partial", "weak", "none"]


@dataclass(frozen=True)
class GroundingContext:
    """Retrieval + gating outcome for one knowledge turn."""

    evidence_class: EvidenceClass
    citations: list[dict[str, Any]] = field(default_factory=list)
    evidence_decision: dict[str, Any] = field(default_factory=dict)
    evidence_used: dict[str, Any] = field(default_factory=dict)
    context_text: str = ""


@runtime_checkable
class KnowledgeGroundingPort(Protocol):
    """Local retrieval + rerank + evidence gate (Phase 9)."""

    async def build(self, *, query: str, session_id: str) -> GroundingContext: ...
