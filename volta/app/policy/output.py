from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.core.state import SessionFlags
from app.routing.types import FinalRoute

SpokenBrevity = Literal["short", "medium"]
DetailChannel = Literal["ui_primary", "split"]


@dataclass(frozen=True)
class ConversationOutputPolicy:
    """
    Spoken vs UI detail split (`architecture.md` §7.1 conversation output policy).
    Silent Review is an output policy, not a route (`requirements.md` §7.3).
    """

    spoken_brevity: SpokenBrevity
    detail_channel: DetailChannel
    allow_spoken_response: bool
    invoke_retrieval: bool

    @staticmethod
    def for_route(route: FinalRoute, flags: SessionFlags) -> ConversationOutputPolicy:
        invoke_retrieval = route == "knowledge"
        if flags.silent_review_enabled:
            return ConversationOutputPolicy(
                spoken_brevity="short",
                detail_channel="ui_primary",
                allow_spoken_response=False,
                invoke_retrieval=invoke_retrieval,
            )
        if route == "knowledge":
            return ConversationOutputPolicy(
                spoken_brevity="short",
                detail_channel="split",
                allow_spoken_response=flags.speech_output_allowed,
                invoke_retrieval=True,
            )
        return ConversationOutputPolicy(
            spoken_brevity="short",
            detail_channel="ui_primary",
            allow_spoken_response=flags.speech_output_allowed,
            invoke_retrieval=False,
        )
