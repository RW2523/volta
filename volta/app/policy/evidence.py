"""Evidence gating: grounded / partial / weak / none (`requirements.md` §8.2–§8.3)."""

from __future__ import annotations

from typing import Any

from app.services.rag.grounding_types import EvidenceClass


def classify_evidence(scores: list[float]) -> tuple[EvidenceClass, dict[str, Any]]:
    """
    Classify from ordered retrieval scores (post-rerank, higher is better).

    Thresholds are conservative defaults for cosine-style similarity in [0,1].
    """
    if not scores:
        return "none", {"reason": "no_hits", "top_score": None, "margin": None}

    top = float(scores[0])
    second = float(scores[1]) if len(scores) > 1 else 0.0
    margin = top - second
    meta: dict[str, Any] = {"top_score": top, "margin": margin, "policy_version": "phase9_v1"}

    if top >= 0.82 and margin >= 0.04:
        return "grounded", meta
    if top >= 0.55 or (len(scores) >= 3 and sum(scores[:3]) / 3.0 >= 0.42):
        return "partial", {**meta, "reason": "moderate_match"}
    if top >= 0.28:
        return "weak", {**meta, "reason": "low_confidence_match"}
    return "none", {**meta, "reason": "below_threshold"}
