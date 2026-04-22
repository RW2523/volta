"""Semantic-ish chunking: paragraph-aware windows (`architecture.md` §3.4)."""

from __future__ import annotations

from dataclasses import dataclass

from app.services.knowledge.parse import ParsedBlock


@dataclass(frozen=True)
class TextChunk:
    text: str
    page_number: int | None
    section_title: str | None
    char_start: int | None
    char_end: int | None
    page_anchor: str | None
    bbox: dict | list | None


def snippet_for_chunk(text: str, limit: int = 240) -> str:
    t = text.strip()
    if len(t) <= limit:
        return t
    return t[: limit - 1] + "…"


def semantic_chunks_from_blocks(
    blocks: list[ParsedBlock],
    *,
    max_chars: int = 1200,
    overlap: int = 150,
) -> list[TextChunk]:
    """Flatten parsed blocks then take windows, preferring paragraph breaks near the tail."""
    if not blocks:
        return []
    raw = "\n\n".join(b.text.strip() for b in blocks if b.text.strip())
    if not raw:
        return []
    meta = blocks[0]
    out: list[TextChunk] = []
    start = 0
    n = len(raw)
    while start < n:
        end = min(n, start + max_chars)
        if end < n:
            boundary = raw.rfind("\n\n", start + max(1, max_chars // 3), end)
            if boundary != -1 and boundary > start + 32:
                end = boundary
        piece = raw[start:end].strip()
        if piece:
            out.append(
                TextChunk(
                    text=piece,
                    page_number=meta.page_number,
                    section_title=meta.section_title,
                    char_start=start,
                    char_end=end,
                    page_anchor=meta.page_anchor,
                    bbox=meta.bbox,
                )
            )
        if end >= n:
            break
        start = max(start + 1, end - overlap)
    return out
