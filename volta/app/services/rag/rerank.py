"""Lightweight local reranker: lexical overlap + vector score (`requirements.md` §8.1)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RankedHit:
    score: float
    payload: dict[str, Any]
    qdrant_score: float


def _tokens(s: str) -> set[str]:
    return {t for t in re.split(r"\W+", s.lower()) if len(t) > 1}


def local_rerank(query: str, hits: list[tuple[float, dict[str, Any]]]) -> list[RankedHit]:
    """Re-order Qdrant hits using a tiny lexical overlap bonus (fully local)."""
    qset = _tokens(query)
    out: list[RankedHit] = []
    for qdrant_score, payload in hits:
        text = str(payload.get("text") or "")
        tset = _tokens(text)
        overlap = len(qset & tset) / (len(qset) + 1) if qset else 0.0
        combined = float(qdrant_score) + 0.08 * overlap
        out.append(RankedHit(score=combined, payload=payload, qdrant_score=float(qdrant_score)))
    out.sort(key=lambda h: h.score, reverse=True)
    return out
