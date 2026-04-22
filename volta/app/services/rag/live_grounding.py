"""Qdrant + embedder grounding for live sessions (`architecture.md` §3.4, §11)."""

from __future__ import annotations

import logging
from typing import Any

from app.config import Settings, get_settings
from app.policy.evidence import classify_evidence
from app.services.knowledge.embed import build_embedder
from app.services.knowledge.qdrant_store import search_chunks
from app.services.rag.citations import citation_from_hit
from app.services.rag.grounding_types import GroundingContext, KnowledgeGroundingPort
from app.services.rag.rerank import local_rerank

logger = logging.getLogger(__name__)


class LiveKnowledgeGrounding(KnowledgeGroundingPort):
    """Dense retrieval in Qdrant, local rerank, evidence gate."""

    def __init__(self, app: Any) -> None:
        self._app = app

    async def build(self, *, query: str, session_id: str) -> GroundingContext:
        del session_id
        settings: Settings = get_settings()
        client = getattr(self._app.state, "qdrant_client", None)
        if client is None:
            return GroundingContext(
                evidence_class="none",
                citations=[],
                evidence_decision={"class": "none", "reason": "qdrant_unconfigured"},
                evidence_used={"hits": 0},
                context_text="",
            )

        embedder = build_embedder(settings)
        vec = (await embedder.embed_texts([query]))[0]
        raw = search_chunks(client, query_vector=vec, limit=24)
        hits: list[tuple[float, dict[str, Any]]] = []
        for pt in raw:
            p = dict(pt.payload or {})
            hits.append((float(pt.score), p))

        ranked = local_rerank(query, hits)
        scores = [h.score for h in ranked]
        ev_class, decision_meta = classify_evidence(scores)
        decision_full = {**decision_meta, "class": ev_class}

        citations = [citation_from_hit(h, i) for i, h in enumerate(ranked[:10])]
        ctx_parts = []
        for i, h in enumerate(ranked[:5]):
            t = str(h.payload.get("text") or "").strip()
            if t:
                ctx_parts.append(f"[excerpt {i + 1}]\n{t[:1200]}")
        context_text = "\n\n".join(ctx_parts)

        evidence_used = {
            "retrieval_hits": len(hits),
            "reranked": len(ranked),
            "top_qdrant_scores": [float(h.qdrant_score) for h in ranked[:5]],
            "hybrid": {"dense": True, "sparse": False},
        }
        logger.info("grounding class=%s hits=%s", ev_class, len(hits))
        return GroundingContext(
            evidence_class=ev_class,
            citations=citations,
            evidence_decision=decision_full,
            evidence_used=evidence_used,
            context_text=context_text,
        )
