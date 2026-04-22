"""Uncertainty wording for review / correction cards (`requirements.md` §5.7, RAG policy)."""

from __future__ import annotations

from typing import Literal

EvidenceBand = Literal["grounded", "partial", "weak"]


def uncertainty_phrase(band: EvidenceBand) -> str:
    if band == "grounded":
        return (
            "This statement appears incorrect based on the configured rules and indexed knowledge."
        )
    if band == "partial":
        return "This statement may be inconsistent with the configured rules or indexed knowledge."
    return "I found a possible inconsistency, but I do not have enough evidence to confirm it."
