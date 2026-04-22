"""
Primary session states and secondary flags (`architecture.md` §8).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class PrimaryState(StrEnum):
    IDLE = "IDLE"
    LISTENING = "LISTENING"
    PROCESSING = "PROCESSING"
    GENERATING = "GENERATING"
    SPEAKING = "SPEAKING"
    INTERRUPTED = "INTERRUPTED"
    ROOM_PASSIVE = "ROOM_PASSIVE"
    ROOM_TRIGGERED = "ROOM_TRIGGERED"


@dataclass
class SessionFlags:
    silent_review_enabled: bool = False
    room_mode_enabled: bool = False
    speech_output_allowed: bool = True
    manual_verify_active: bool = False
    rules_enabled: bool = False
    source_preview_open: bool = False


@dataclass
class SessionRuntime:
    """Orchestrator-owned session snapshot (in-memory until persistence wiring)."""

    primary: PrimaryState = PrimaryState.IDLE
    flags: SessionFlags = field(default_factory=SessionFlags)
    muted: bool = False
    turn_index: int = 0
    interrupted_turns_logged: int = 0
    last_route: str | None = None
    last_route_tier: str | None = None
    retrieval_requested: bool = False
    last_llm_route_fallback: bool = False
    output_policy: dict | None = None
    # Room Mode (`architecture.md` §7.3): explicit trigger arms one spoken response.
    room_speech_armed: bool = False
    hand_raise_pending: bool = False
