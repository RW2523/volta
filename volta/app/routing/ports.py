from __future__ import annotations

from typing import Protocol

from app.core.state import SessionFlags
from app.routing.types import FinalRoute


class LightweightClassifierPort(Protocol):
    async def classify(self, text: str, flags: SessionFlags) -> tuple[FinalRoute, bool]:
        """
        Returns (route, uncertain).
        When uncertain is True, Tier-3 LLM fallback should run (`requirements.md` §7.1).
        """


class LLMRouteFallbackPort(Protocol):
    async def classify_route(self, text: str, flags: SessionFlags) -> FinalRoute:
        """LLM-backed disambiguation; call only when Tier-2 marks uncertain."""
