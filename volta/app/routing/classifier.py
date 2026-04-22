from __future__ import annotations

import re

from app.core.state import SessionFlags
from app.routing.types import FinalRoute

_KNOWLEDGE_STARTS = (
    "what is ",
    "what are ",
    "who is ",
    "who are ",
    "explain ",
    "how does ",
    "how do ",
    "define ",
    "why does ",
    "why do ",
    "where is ",
    "when did ",
)
_KNOWLEDGE_SUBSTR = (" according to ", " in the documentation", " from the manual")


class HeuristicLightweightClassifier:
    """Tier-2 tiny heuristic model (`architecture.md` §6.7) — replace with ONNX/linear later."""

    async def classify(self, text: str, flags: SessionFlags) -> tuple[FinalRoute, bool]:
        del flags  # reserved for room/silent context in later phases
        raw = text.strip()
        if not raw:
            return "casual_chat", False
        t = re.sub(r"\s+", " ", raw.lower())

        if any(t.startswith(p) for p in _KNOWLEDGE_STARTS):
            return "knowledge", False
        if any(s in t for s in _KNOWLEDGE_SUBSTR):
            return "knowledge", False
        if "?" in raw and any(t.startswith(w) for w in ("what ", "who ", "why ", "how ", "when ", "where ")):
            return "knowledge", False

        if "note" in t and ("take a note" in t or "make a note" in t or "add note" in t):
            return "transcript_note", False

        if t.startswith("turn ") and "mode" not in t:
            return "casual_chat", True

        words = t.split()
        if len(words) <= 4 and "?" not in raw:
            return "casual_chat", False

        return "casual_chat", True
