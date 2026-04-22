from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

FinalRoute = Literal["casual_chat", "knowledge", "command", "room_control", "transcript_note"]

RouteTier = Literal["deterministic", "classifier", "llm_fallback"]


@dataclass(frozen=True)
class RoutingContext:
    """Per-session hints for Tier-1 routing (`architecture.md` §6.7)."""

    wake_phrase: str | None = None
    permission_phrases: frozenset[str] = field(
        default_factory=lambda: frozenset(
            {
                "you may speak",
                "you can speak",
                "please speak",
                "i need you to answer",
                "volta answer",
                "now you can speak",
                "ok volta you can speak",
            }
        )
    )

    @classmethod
    def from_wake_phrase(cls, wake_phrase: str | None) -> RoutingContext:
        return cls(wake_phrase=wake_phrase.strip() if wake_phrase else None)


@dataclass(frozen=True)
class RouteDecision:
    """Outcome of the 3-tier cascade (`requirements.md` §7)."""

    route: FinalRoute
    tier: RouteTier
    retrieval_needed: bool
    llm_fallback_used: bool
    apply_control: tuple[str, dict] | None = None
    direct_mode_switch: dict | None = None


def retrieval_needed_for(route: FinalRoute) -> bool:
    """RAG runs only for knowledge-backed routes (`requirements.md` §8.1)."""
    return route == "knowledge"
