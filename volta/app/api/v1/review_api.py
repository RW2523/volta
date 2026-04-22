from __future__ import annotations

import json
import time
import uuid
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.deps import ActorDep, DbSessionDep, SensitiveOperationDep, SettingsDep
from app.repositories.audit import AuditRepository
from app.repositories.latency import LatencyRepository
from app.repositories.corrections import CorrectionRepository
from app.repositories.notes import NoteRepository
from app.repositories.sessions import SessionRepository
from app.services.review.engine import ManualVerifySource, run_manual_verify, run_review_check

router = APIRouter(prefix="/review")

ReviewMode = Literal["live", "transcript", "selection"]


class ReviewCheckRequest(BaseModel):
    session_id: uuid.UUID
    text: str = Field(min_length=1, max_length=32_000)
    mode: ReviewMode = "selection"
    transcript_context: str | None = Field(default=None, max_length=64_000)
    include_rules: bool = True
    include_knowledge: bool = False


class ReviewVerifyRequest(ReviewCheckRequest):
    """Same as check; persists correction cards for audit (`requirements.md` §5.7)."""


class ManualVerifyRequest(BaseModel):
    """Display-only verify (`requirements.md` §5.10); never triggers speech via this HTTP path."""

    session_id: uuid.UUID
    text: str = Field(min_length=1, max_length=32_000)
    mode: ReviewMode = "selection"
    transcript_context: str | None = Field(default=None, max_length=64_000)
    include_rules: bool = True
    include_knowledge: bool = True
    source: ManualVerifySource = "conversation_history"
    include_preview_hints: bool = True


class SaveToNotesBody(BaseModel):
    title: str | None = Field(default=None, max_length=512)
    note_type: str = Field(default="correction", max_length=64)


def _qdrant(request: Request):
    return getattr(request.app.state, "qdrant_client", None)


@router.post("/check")
async def review_check(
    request: Request,
    body: ReviewCheckRequest,
    db: DbSessionDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    srepo = SessionRepository(db)
    if await srepo.get(body.session_id) is None:
        raise HTTPException(status_code=404, detail="session not found")
    t0 = time.perf_counter()
    out = await run_review_check(
        db,
        settings,
        session_id=body.session_id,
        text=body.text,
        mode=body.mode,
        transcript_context=body.transcript_context,
        include_rules=body.include_rules,
        include_knowledge=body.include_knowledge,
        qdrant=_qdrant(request),
    )
    ms = (time.perf_counter() - t0) * 1000.0
    await LatencyRepository(db).store(
        body.session_id,
        "review_generation",
        ms,
        {"mode": body.mode, "path": "review.check"},
    )
    await db.commit()
    return out


@router.post("/verify")
async def review_verify(
    request: Request,
    body: ReviewVerifyRequest,
    db: DbSessionDep,
    settings: SettingsDep,
    actor: ActorDep,
    _: SensitiveOperationDep,
) -> dict[str, Any]:
    srepo = SessionRepository(db)
    if await srepo.get(body.session_id) is None:
        raise HTTPException(status_code=404, detail="session not found")
    out = await run_review_check(
        db,
        settings,
        session_id=body.session_id,
        text=body.text,
        mode=body.mode,
        transcript_context=body.transcript_context,
        include_rules=body.include_rules,
        include_knowledge=body.include_knowledge,
        qdrant=_qdrant(request),
    )
    crepo = CorrectionRepository(db)
    correction_ids: list[str] = []
    for card in out.get("cards") or []:
        row = await crepo.create(
            session_id=body.session_id,
            statement_text=body.text,
            source="review.verify",
            payload=dict(card),
        )
        correction_ids.append(str(row.id))
    out["correction_ids"] = correction_ids
    audit = AuditRepository(db)
    await audit.append(
        actor=actor,
        action="review.verify",
        target_type="session",
        target_id=str(body.session_id),
        details={"cards": len(out.get("cards") or [])},
    )
    await db.commit()
    return out


@router.post("/manual-verify")
async def manual_verify(
    request: Request,
    body: ManualVerifyRequest,
    db: DbSessionDep,
    settings: SettingsDep,
    _: SensitiveOperationDep,
) -> dict[str, Any]:
    srepo = SessionRepository(db)
    if await srepo.get(body.session_id) is None:
        raise HTTPException(status_code=404, detail="session not found")
    out = await run_manual_verify(
        db,
        settings,
        session_id=body.session_id,
        text=body.text,
        mode=body.mode,
        transcript_context=body.transcript_context,
        include_rules=body.include_rules,
        include_knowledge=body.include_knowledge,
        source=body.source,
        qdrant=_qdrant(request),
        include_preview_hints=body.include_preview_hints,
    )
    await db.commit()
    return out


@router.post("/corrections/{correction_id}/dismiss")
async def dismiss_correction(
    correction_id: uuid.UUID,
    db: DbSessionDep,
    actor: ActorDep,
    _: SensitiveOperationDep,
) -> dict[str, Any]:
    crepo = CorrectionRepository(db)
    row = await crepo.dismiss(correction_id)
    if row is None:
        raise HTTPException(status_code=404, detail="correction not found")
    audit = AuditRepository(db)
    await audit.append(
        actor=actor,
        action="review.correction.dismiss",
        target_type="correction",
        target_id=str(correction_id),
        details={},
    )
    await db.commit()
    return {"ok": True, "id": str(row.id), "dismissed_at": row.dismissed_at.isoformat() if row.dismissed_at else None}


@router.post("/corrections/{correction_id}/mark_unhelpful")
async def mark_unhelpful(
    correction_id: uuid.UUID,
    db: DbSessionDep,
    actor: ActorDep,
    _: SensitiveOperationDep,
) -> dict[str, Any]:
    crepo = CorrectionRepository(db)
    row = await crepo.mark_unhelpful(correction_id)
    if row is None:
        raise HTTPException(status_code=404, detail="correction not found")
    audit = AuditRepository(db)
    await audit.append(
        actor=actor,
        action="review.correction.unhelpful",
        target_type="correction",
        target_id=str(correction_id),
        details={},
    )
    await db.commit()
    return {"ok": True, "id": str(row.id), "unhelpful_at": row.unhelpful_at.isoformat() if row.unhelpful_at else None}


@router.post("/corrections/{correction_id}/save_to_notes")
async def save_correction_to_notes(
    correction_id: uuid.UUID,
    body: SaveToNotesBody,
    db: DbSessionDep,
    actor: ActorDep,
    _: SensitiveOperationDep,
) -> dict[str, Any]:
    crepo = CorrectionRepository(db)
    c = await crepo.get(correction_id)
    if c is None:
        raise HTTPException(status_code=404, detail="correction not found")
    if c.saved_note_id is not None:
        raise HTTPException(status_code=409, detail="correction already linked to a note")

    payload = dict(c.payload) if isinstance(c.payload, dict) else {}
    cites = payload.get("citations") if isinstance(payload.get("citations"), list) else []
    title = body.title or (c.statement_text[:80] + ("…" if len(c.statement_text) > 80 else ""))
    content_obj = {
        "kind": "correction_card",
        "statement_text": c.statement_text,
        "correction_payload": payload,
        "source": c.source,
    }

    nrepo = NoteRepository(db)
    note = await nrepo.create(
        session_id=c.session_id,
        note_type=body.note_type,
        title=title,
        content=json.dumps(content_obj, default=str),
        linked_citations=cites,
        linked_correction_id=c.id,
        is_pinned=False,
    )
    await crepo.link_saved_note(correction_id, note.id)
    audit = AuditRepository(db)
    await audit.append(
        actor=actor,
        action="review.correction.save_to_notes",
        target_type="correction",
        target_id=str(correction_id),
        details={"note_id": str(note.id)},
    )
    await db.commit()
    return {"ok": True, "note_id": str(note.id)}
