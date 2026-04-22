"""Citation payload shape for UI + transcript (`requirements.md` §8.4)."""

from __future__ import annotations

from typing import Any

from app.services.rag.rerank import RankedHit


def citation_from_hit(hit: RankedHit, rank: int) -> dict[str, Any]:
    p = hit.payload
    return {
        "document_id": p.get("document_id"),
        "document_name": p.get("document_name"),
        "chunk_index": p.get("chunk_index"),
        "page_number": p.get("page_number"),
        "section_title": p.get("section_title"),
        "snippet": p.get("snippet") or (str(p.get("text") or "")[:240] + ("…" if len(str(p.get("text") or "")) > 240 else "")),
        "char_start": p.get("char_start"),
        "char_end": p.get("char_end"),
        "page_anchor": p.get("page_anchor"),
        "bbox": p.get("bbox"),
        "token_count": p.get("token_count"),
        "confidence": round(min(1.0, max(0.0, hit.score)), 4),
        "rank": rank,
        "preview": {
            "page_number": p.get("page_number"),
            "page_anchor": p.get("page_anchor"),
            "bbox": p.get("bbox"),
        },
    }
