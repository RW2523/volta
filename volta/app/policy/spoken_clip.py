"""
Limit spoken output length; long content is UI-only (`architecture.md` §7.1, §6.11).
"""

from __future__ import annotations

import re

_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")


def split_sentences(text: str) -> list[str]:
    t = text.strip()
    if not t:
        return []
    parts = _SENT_SPLIT.split(t)
    return [p.strip() for p in parts if p.strip()]


def clip_for_spoken(full_text: str, *, max_sentences: int = 3) -> tuple[str, str]:
    """
    Return (spoken_prefix, remainder_for_ui).
    Default 1–3 sentences for TTS; remainder is not read aloud.
    """
    sents = split_sentences(full_text)
    if len(sents) <= max_sentences:
        return full_text.strip(), ""
    spoken = " ".join(sents[:max_sentences]).strip()
    ui = " ".join(sents[max_sentences:]).strip()
    return spoken, ui
