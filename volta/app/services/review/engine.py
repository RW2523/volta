"""Review engine: rules + transcript + optional RAG (`architecture.md` §6.10)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any, Literal

from qdrant_client import QdrantClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.services.knowledge.embed import build_embedder
from app.services.knowledge.qdrant_store import search_chunks
from app.services.rag.citations import citation_from_hit
from app.services.rag.rerank import RankedHit
from app.services.review.wording import EvidenceBand, uncertainty_phrase
from app.services.rules.engine import RuleMatch, evaluate_for_session, matches_to_json

ReviewMode = Literal["live", "transcript", "selection"]
ManualVerifySource = Literal["conversation_history", "room_transcript", "source_preview"]
OriginBadge = Literal["Rules", "RAG", "Transcript", "Rules + RAG"]


def _severity_rank(sev: str) -> int:
    return {"block": 3, "warn": 2, "info": 1}.get(sev.lower(), 0)


def _pick_evidence_band(
    *,
    rules: list[RuleMatch],
    rag_score: float | None,
    transcript_contradiction: bool,
) -> EvidenceBand:
    has_strong_rule = any(_severity_rank(m.severity) >= 2 for m in rules)
    has_rag = rag_score is not None and rag_score >= 0.5
    if has_strong_rule and has_rag:
        return "grounded"
    if has_strong_rule or (rag_score is not None and rag_score >= 0.45):
        return "partial"
    if rules or (rag_score is not None and rag_score >= 0.35) or transcript_contradiction:
        return "weak"
    return "weak"


def _origin_badge(
    *,
    rules: list[RuleMatch],
    rag_used: bool,
    transcript_only_signal: bool,
) -> OriginBadge:
    if rules and rag_used:
        return "Rules + RAG"
    if rules:
        return "Rules"
    if rag_used:
        return "RAG"
    return "Transcript"


def _transcript_contradiction(statement: str, transcript_context: str | None) -> bool:
    if not transcript_context or not statement.strip():
        return False
    import re as _re

    def nums(s: str) -> set[str]:
        return set(_re.findall(r"\d+(?:\.\d+)?", s))

    a, b = nums(statement), nums(transcript_context)
    if a and b and a.isdisjoint(b):
        return True
    st = statement.lower()
    ctx = transcript_context.lower()
    if "not " in ctx and st.replace("not ", "") in ctx.replace("not ", ""):
        return True
    return False


@dataclass
class CorrectionCard:
    flagged_statement: str
    reason: str
    suggested_correction: str | None
    evidence_status: EvidenceBand
    explanation: str
    origin_badge: OriginBadge
    confidence: float
    citations: list[dict[str, Any]]
    category: str
    rule_matches: list[dict[str, Any]]
    escalate_suggestion: str | None


def _card_from_review(
    *,
    text: str,
    rule_matches: list[RuleMatch],
    rag_citations: list[dict[str, Any]],
    rag_best_score: float | None,
    transcript_context: str | None,
    mode: ReviewMode,
    include_knowledge: bool,
    suggest_escalate_from_rules: bool,
) -> CorrectionCard | None:
    transcript_flag = mode == "transcript" and _transcript_contradiction(text, transcript_context)
    rag_qualifies = (
        include_knowledge
        and rag_best_score is not None
        and rag_best_score >= 0.42
    )
    rag_citations_out = rag_citations if rag_qualifies else []
    rag_used = rag_qualifies
    if not rule_matches and not rag_used and not transcript_flag:
        return None

    band = _pick_evidence_band(
        rules=rule_matches,
        rag_score=rag_best_score if rag_qualifies else None,
        transcript_contradiction=transcript_flag,
    )
    origin = _origin_badge(
        rules=rule_matches,
        rag_used=rag_used,
        transcript_only_signal=transcript_flag and not rule_matches and not rag_used,
    )
    phrase = uncertainty_phrase(band)

    top_rule = max(rule_matches, key=lambda m: (_severity_rank(m.severity), m.priority)) if rule_matches else None
    reason = top_rule.explanation if top_rule else phrase
    suggested = top_rule.suggestion if top_rule else None
    if suggested is None and rag_citations_out:
        sn = rag_citations_out[0].get("snippet")
        if isinstance(sn, str) and sn:
            suggested = f"Consider revising to align with retrieved context: {sn[:200]}"

    conf = 0.55
    if band == "grounded":
        conf = 0.88
    elif band == "partial":
        conf = 0.72
    else:
        conf = 0.48

    cat = "rules violation" if rule_matches else "factual inconsistency"
    if rag_used and not rule_matches:
        cat = "contradiction with indexed knowledge"

    escalate = None
    if suggest_escalate_from_rules and rule_matches and not include_knowledge:
        escalate = "Re-run review with indexed knowledge enabled to combine rules with retrieval (Rules + RAG)."
    elif suggest_escalate_from_rules and rule_matches and include_knowledge and not rag_used:
        escalate = "No close knowledge hits were retrieved; evidence may still exist in unindexed material."

    return CorrectionCard(
        flagged_statement=text,
        reason=reason,
        suggested_correction=suggested,
        evidence_status=band,
        explanation=phrase,
        origin_badge=origin,
        confidence=conf,
        citations=rag_citations_out,
        category=cat,
        rule_matches=matches_to_json(rule_matches),
        escalate_suggestion=escalate,
    )


def evidence_reopen_hints(citations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Stable preview URLs for citations (`requirements.md` §5.8, Phase 10)."""
    out: list[dict[str, Any]] = []
    for c in citations:
        did = c.get("document_id")
        idx = c.get("chunk_index")
        if did is None or idx is None:
            continue
        try:
            ci = int(idx)
        except (TypeError, ValueError):
            continue
        ds = str(did)
        out.append(
            {
                "document_id": ds,
                "chunk_index": ci,
                "preview_url": f"/api/v1/source-preview/{ds}/{ci}",
            }
        )
    return out


async def run_review_check(
    db: AsyncSession,
    settings: Settings,
    *,
    session_id: uuid.UUID,
    text: str,
    mode: ReviewMode = "selection",
    transcript_context: str | None = None,
    include_rules: bool = True,
    include_knowledge: bool = False,
    qdrant: QdrantClient | None = None,
) -> dict[str, Any]:
    if include_rules:
        rule_matches, suggest_escalate = await evaluate_for_session(db, session_id, text)
    else:
        rule_matches, suggest_escalate = [], False
    rag_citations: list[dict[str, Any]] = []
    rag_best: float | None = None
    if include_knowledge and qdrant is not None and text.strip():
        embedder = build_embedder(settings)
        vec = (await embedder.embed_texts([text]))[0]
        hits = search_chunks(qdrant, query_vector=vec, limit=5)
        for i, h in enumerate(hits):
            sc = float(h.score)
            rk = RankedHit(payload=h.payload or {}, score=sc, qdrant_score=sc)
            rag_citations.append(citation_from_hit(rk, rank=i))
            if rag_best is None:
                rag_best = float(h.score)

    card = _card_from_review(
        text=text,
        rule_matches=rule_matches,
        rag_citations=rag_citations,
        rag_best_score=rag_best,
        transcript_context=transcript_context,
        mode=mode,
        include_knowledge=include_knowledge,
        suggest_escalate_from_rules=suggest_escalate,
    )
    cards: list[dict[str, Any]] = []
    if card is not None:
        cards.append(
            {
                "flagged_statement": card.flagged_statement,
                "reason": card.reason,
                "suggested_correction": card.suggested_correction,
                "evidence_status": card.evidence_status,
                "explanation": card.explanation,
                "origin_badge": card.origin_badge,
                "confidence": card.confidence,
                "citations": card.citations,
                "category": card.category,
                "rule_matches": card.rule_matches,
                "escalate_suggestion": card.escalate_suggestion,
            }
        )

    return {
        "session_id": str(session_id),
        "mode": mode,
        "cards": cards,
        "rule_matches": matches_to_json(rule_matches),
        "escalate_suggestion": cards[0]["escalate_suggestion"] if cards else None,
    }


async def run_manual_verify(
    db: AsyncSession,
    settings: Settings,
    *,
    session_id: uuid.UUID,
    text: str,
    mode: ReviewMode,
    transcript_context: str | None,
    include_rules: bool,
    include_knowledge: bool,
    source: ManualVerifySource,
    qdrant: QdrantClient | None,
    include_preview_hints: bool = True,
) -> dict[str, Any]:
    """
    Display-only verify (`requirements.md` §5.10). Does not change orchestrator / TTS.
    """
    base = await run_review_check(
        db,
        settings,
        session_id=session_id,
        text=text,
        mode=mode,
        transcript_context=transcript_context,
        include_rules=include_rules,
        include_knowledge=include_knowledge,
        qdrant=qdrant,
    )
    base["manual_verify"] = {
        "source": source,
        "check_rules": include_rules,
        "check_knowledge": include_knowledge,
        "display_only": True,
    }
    hints: list[dict[str, Any]] = []
    seen: set[tuple[str, int]] = set()
    if include_preview_hints:
        for card in base.get("cards") or []:
            cites = card.get("citations") or []
            if isinstance(cites, list):
                for h in evidence_reopen_hints([x for x in cites if isinstance(x, dict)]):
                    key = (h["document_id"], int(h["chunk_index"]))
                    if key not in seen:
                        seen.add(key)
                        hints.append(h)
    base["evidence_reopen"] = hints
    return base
