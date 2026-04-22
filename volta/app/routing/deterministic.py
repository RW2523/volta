from __future__ import annotations

import re
from typing import Final

from app.core.state import SessionFlags
from app.routing.types import RouteDecision, RoutingContext

_CMD_STOP: Final[frozenset[str]] = frozenset({"stop", "halt", "quiet", "enough", "please stop"})
_CMD_INTERRUPT: Final[frozenset[str]] = frozenset({"interrupt", "cancel", "never mind", "nevermind"})
_CMD_MUTE: Final[frozenset[str]] = frozenset({"mute", "silence", "be quiet"})
_CMD_UNMUTE: Final[frozenset[str]] = frozenset({"unmute", "speak again", "audio on"})

_ROOM_ON: Final[frozenset[str]] = frozenset(
    {
        "room mode on",
        "enable room mode",
        "enter room mode",
        "start room mode",
    }
)
_ROOM_OFF: Final[frozenset[str]] = frozenset(
    {
        "room mode off",
        "disable room mode",
        "exit room mode",
        "leave room mode",
    }
)

_SILENT_REVIEW_ON: Final[frozenset[str]] = frozenset(
    {
        "silent review on",
        "enable silent review",
        "turn on silent review",
    }
)
_SILENT_REVIEW_OFF: Final[frozenset[str]] = frozenset(
    {
        "silent review off",
        "disable silent review",
        "turn off silent review",
    }
)

_NOTE_PREFIXES: Final[tuple[str, ...]] = (
    "note:",
    "note this",
    "remember:",
    "remember this",
    "annotate:",
    "transcript note:",
    "save note",
)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower())


def _wake_hit(text_n: str, ctx: RoutingContext) -> bool:
    if not ctx.wake_phrase:
        return any(w in text_n for w in ("hey volta", "ok volta", "volta"))
    w = ctx.wake_phrase.lower().strip()
    return w in text_n or text_n.startswith(w) or text_n.endswith(w)


def _permission_hit(text_n: str, ctx: RoutingContext) -> bool:
    return any(p in text_n for p in ctx.permission_phrases)


class DeterministicRouter:
    """Tier-1 obvious commands and phrases (`architecture.md` §6.7)."""

    def try_route(self, text: str, _flags: SessionFlags, ctx: RoutingContext) -> RouteDecision | None:
        if not text.strip():
            return None
        t = _norm(text)

        if t in _CMD_STOP:
            return RouteDecision(
                route="command",
                tier="deterministic",
                retrieval_needed=False,
                llm_fallback_used=False,
                apply_control=("stop", {}),
            )
        if t in _CMD_INTERRUPT:
            return RouteDecision(
                route="command",
                tier="deterministic",
                retrieval_needed=False,
                llm_fallback_used=False,
                apply_control=("interrupt", {}),
            )
        if t in _CMD_MUTE:
            return RouteDecision(
                route="command",
                tier="deterministic",
                retrieval_needed=False,
                llm_fallback_used=False,
                apply_control=("mute", {}),
            )
        if t in _CMD_UNMUTE:
            return RouteDecision(
                route="command",
                tier="deterministic",
                retrieval_needed=False,
                llm_fallback_used=False,
                apply_control=("unmute", {}),
            )

        if t in _ROOM_ON:
            return RouteDecision(
                route="room_control",
                tier="deterministic",
                retrieval_needed=False,
                llm_fallback_used=False,
                direct_mode_switch={"room_mode_enabled": True},
            )
        if t in _ROOM_OFF:
            return RouteDecision(
                route="room_control",
                tier="deterministic",
                retrieval_needed=False,
                llm_fallback_used=False,
                direct_mode_switch={"room_mode_enabled": False},
            )

        if t in _SILENT_REVIEW_ON:
            return RouteDecision(
                route="command",
                tier="deterministic",
                retrieval_needed=False,
                llm_fallback_used=False,
                direct_mode_switch={"silent_review_enabled": True},
            )
        if t in _SILENT_REVIEW_OFF:
            return RouteDecision(
                route="command",
                tier="deterministic",
                retrieval_needed=False,
                llm_fallback_used=False,
                direct_mode_switch={"silent_review_enabled": False},
            )

        if _wake_hit(t, ctx) and len(t) <= max(24, len(ctx.wake_phrase or "") + 12):
            return RouteDecision(
                route="room_control",
                tier="deterministic",
                retrieval_needed=False,
                llm_fallback_used=False,
            )

        if _permission_hit(t, ctx):
            return RouteDecision(
                route="room_control",
                tier="deterministic",
                retrieval_needed=False,
                llm_fallback_used=False,
            )

        for p in _NOTE_PREFIXES:
            if t.startswith(p):
                return RouteDecision(
                    route="transcript_note",
                    tier="deterministic",
                    retrieval_needed=False,
                    llm_fallback_used=False,
                )

        return None
