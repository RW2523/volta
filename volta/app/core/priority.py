"""
Orchestrator ingress priority (`architecture.md` §8.5).

Priority 1 must bypass queues and execute immediately.
"""

from __future__ import annotations

from enum import IntEnum


class EventPriority(IntEnum):
    P1 = 1
    P2 = 2
    P3 = 3


P1_NAMES = frozenset(
    {
        "barge_in",
        "stop",
        "mute",
        "interrupt",  # UI synonym for stop/barge-in path; treated as P1
    }
)

P2_NAMES = frozenset(
    {
        "mode_switch",
        "end_session",
        "room_speak_approve",
        "room_manual_speak",
        "suggestion_speak_approve",
        "hand_raise_approve",
        "hand_raise_reject",
    }
)


def classify_event(name: str) -> EventPriority:
    if name in P1_NAMES:
        return EventPriority.P1
    if name in P2_NAMES:
        return EventPriority.P2
    return EventPriority.P3
