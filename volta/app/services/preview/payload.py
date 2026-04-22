"""Build source preview + highlight metadata (`architecture.md` §12, §12.3)."""

from __future__ import annotations

import uuid
from typing import Any

from app.config import Settings
from app.db.models import DocumentChunkRow, DocumentRow


def _file_view_path(document_id: uuid.UUID) -> str:
    return f"/api/v1/knowledge/documents/{document_id}/file"


def build_fallback_highlight(chunk: DocumentChunkRow) -> dict[str, Any]:
    """
    Exact bbox when present; else page + snippet-based approximate trace; else snippet-only.
    """
    bbox = chunk.bbox
    has_bbox = bool(bbox) and (isinstance(bbox, dict) or isinstance(bbox, list))
    if has_bbox:
        return {
            "mode": "bbox",
            "bbox": bbox,
            "note": "Bounding box from parser when available.",
        }
    snippet = (chunk.snippet or (chunk.text or "")[:400]).strip()
    if chunk.page_number is not None:
        return {
            "mode": "approximate_text",
            "page_number": chunk.page_number,
            "page_anchor": chunk.page_anchor,
            "char_start": chunk.char_start,
            "char_end": chunk.char_end,
            "search_snippet": snippet,
            "note": "Locate using page + snippet span; char offsets are best-effort within the indexed window.",
        }
    return {
        "mode": "snippet_only",
        "search_snippet": snippet,
        "note": "No page metadata; show snippet and match text approximately in the viewer.",
    }


def build_source_preview_payload(
    *,
    document: DocumentRow,
    chunk: DocumentChunkRow,
    settings: Settings,
) -> dict[str, Any]:
    """JSON-serializable preview for GET/POST source-preview."""
    del settings  # reserved for signed URLs / future auth
    return {
        "document_id": str(document.id),
        "document_name": document.original_filename,
        "page_number": chunk.page_number,
        "section_title": chunk.section_title,
        "chunk_index": chunk.chunk_index,
        "snippet": chunk.snippet,
        "char_start": chunk.char_start,
        "char_end": chunk.char_end,
        "page_anchor": chunk.page_anchor,
        "bbox": chunk.bbox,
        "chunk_text": chunk.text,
        "mime_type": document.mime_type,
        "file_view_url": _file_view_path(document.id),
        "fallback_highlight": build_fallback_highlight(chunk),
    }
