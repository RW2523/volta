"""Evidence-preserving note reopen payloads (`requirements.md` §5.11)."""

from __future__ import annotations

from typing import Any

from app.db.models import CorrectionRow, NoteRow
from app.services.review.engine import evidence_reopen_hints


def note_to_dict(row: NoteRow) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "session_id": str(row.session_id),
        "note_type": row.note_type,
        "title": row.title,
        "content": row.content,
        "linked_citations": row.linked_citations,
        "linked_correction_id": str(row.linked_correction_id) if row.linked_correction_id else None,
        "is_pinned": row.is_pinned,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def correction_to_dict(row: CorrectionRow) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "session_id": str(row.session_id),
        "statement_text": row.statement_text,
        "source": row.source,
        "payload": row.payload,
        "dismissed_at": row.dismissed_at.isoformat() if row.dismissed_at else None,
        "unhelpful_at": row.unhelpful_at.isoformat() if row.unhelpful_at else None,
        "saved_note_id": str(row.saved_note_id) if row.saved_note_id else None,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def build_reopen_response(note: NoteRow, correction: CorrectionRow | None) -> dict[str, Any]:
    cites = note.linked_citations if isinstance(note.linked_citations, list) else []
    dict_cites = [x for x in cites if isinstance(x, dict)]
    hints = evidence_reopen_hints(dict_cites)
    if correction and isinstance(correction.payload, dict):
        pc = correction.payload.get("citations")
        if isinstance(pc, list):
            hints.extend(evidence_reopen_hints([x for x in pc if isinstance(x, dict)]))
    # de-dupe hints
    seen: set[tuple[str, int]] = set()
    uniq: list[dict[str, Any]] = []
    for h in hints:
        k = (h["document_id"], int(h["chunk_index"]))
        if k not in seen:
            seen.add(k)
            uniq.append(h)
    return {
        "note": note_to_dict(note),
        "linked_correction": correction_to_dict(correction) if correction else None,
        "evidence_reopen": uniq,
    }
