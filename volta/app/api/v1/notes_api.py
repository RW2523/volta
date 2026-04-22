from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field

from app.deps import ActorDep, DbSessionDep
from app.db.models import NoteRow
from app.repositories.audit import AuditRepository
from app.repositories.corrections import CorrectionRepository
from app.repositories.notes import NoteRepository
from app.repositories.sessions import SessionRepository
from app.services.notes.reopen_payload import build_reopen_response

router = APIRouter()


class NoteCreate(BaseModel):
    note_type: str = Field(default="finding", max_length=64)
    title: str = Field(default="", max_length=512)
    content: str = ""
    linked_citations: list[Any] | None = None
    linked_correction_id: uuid.UUID | None = None
    is_pinned: bool = False


class NotePatch(BaseModel):
    note_type: str | None = Field(default=None, max_length=64)
    title: str | None = Field(default=None, max_length=512)
    content: str | None = None
    linked_citations: list[Any] | None = None
    linked_correction_id: uuid.UUID | None = None
    is_pinned: bool | None = None


class NoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    note_type: str
    title: str
    content: str
    linked_citations: list[Any] | None
    linked_correction_id: uuid.UUID | None
    is_pinned: bool
    created_at: datetime
    updated_at: datetime


async def _session_exists(repo: SessionRepository, session_id: uuid.UUID) -> bool:
    return await repo.get(session_id) is not None


@router.get("/sessions/{session_id}/notes", response_model=list[NoteOut])
async def list_notes(
    session_id: uuid.UUID,
    db: DbSessionDep,
    q: str | None = None,
    pinned_only: bool = False,
) -> list[NoteRow]:
    srepo = SessionRepository(db)
    if not await _session_exists(srepo, session_id):
        raise HTTPException(status_code=404, detail="session not found")
    nrepo = NoteRepository(db)
    return await nrepo.list_for_session(session_id, q=q, pinned_only=pinned_only)


@router.post("/sessions/{session_id}/notes", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
async def create_note(
    session_id: uuid.UUID,
    body: NoteCreate,
    db: DbSessionDep,
    actor: ActorDep,
) -> NoteRow:
    srepo = SessionRepository(db)
    if not await _session_exists(srepo, session_id):
        raise HTTPException(status_code=404, detail="session not found")
    nrepo = NoteRepository(db)
    row = await nrepo.create(
        session_id=session_id,
        note_type=body.note_type,
        title=body.title,
        content=body.content,
        linked_citations=body.linked_citations,
        linked_correction_id=body.linked_correction_id,
        is_pinned=body.is_pinned,
    )
    audit = AuditRepository(db)
    await audit.append(
        actor=actor,
        action="notes.create",
        target_type="note",
        target_id=str(row.id),
        details={"session_id": str(session_id)},
    )
    await db.commit()
    return row


@router.get("/notes/{note_id}")
async def get_note_reopen(note_id: uuid.UUID, db: DbSessionDep) -> dict[str, Any]:
    nrepo = NoteRepository(db)
    note = await nrepo.get(note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="note not found")
    correction = None
    if note.linked_correction_id is not None:
        correction = await CorrectionRepository(db).get(note.linked_correction_id)
    await db.commit()
    return build_reopen_response(note, correction)


@router.patch("/notes/{note_id}", response_model=NoteOut)
async def patch_note(
    note_id: uuid.UUID,
    body: NotePatch,
    db: DbSessionDep,
    actor: ActorDep,
) -> NoteRow:
    nrepo = NoteRepository(db)
    row = await nrepo.get(note_id)
    if row is None:
        raise HTTPException(status_code=404, detail="note not found")
    raw = body.model_dump(exclude_unset=True)
    changed_keys = list(raw.keys())
    lc: object | list[Any] | None = object()
    lcid: object | uuid.UUID | None = object()
    if "linked_citations" in raw:
        lc = raw.pop("linked_citations")
    if "linked_correction_id" in raw:
        lcid = raw.pop("linked_correction_id")
    updated = await nrepo.update(
        note_id,
        note_type=raw.get("note_type"),
        title=raw.get("title"),
        content=raw.get("content"),
        is_pinned=raw.get("is_pinned"),
        linked_citations=lc,
        linked_correction_id=lcid,
    )
    assert updated is not None
    audit = AuditRepository(db)
    await audit.append(
        actor=actor,
        action="notes.patch",
        target_type="note",
        target_id=str(note_id),
        details={"keys": changed_keys},
    )
    await db.commit()
    return updated


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def delete_note(note_id: uuid.UUID, db: DbSessionDep, actor: ActorDep) -> Response:
    nrepo = NoteRepository(db)
    ok = await nrepo.delete(note_id)
    if not ok:
        raise HTTPException(status_code=404, detail="note not found")
    audit = AuditRepository(db)
    await audit.append(actor=actor, action="notes.delete", target_type="note", target_id=str(note_id), details={})
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/notes/{note_id}/pin", response_model=NoteOut)
async def pin_note(note_id: uuid.UUID, db: DbSessionDep, actor: ActorDep) -> NoteRow:
    nrepo = NoteRepository(db)
    row = await nrepo.set_pinned(note_id, True)
    if row is None:
        raise HTTPException(status_code=404, detail="note not found")
    audit = AuditRepository(db)
    await audit.append(actor=actor, action="notes.pin", target_type="note", target_id=str(note_id), details={})
    await db.commit()
    return row


@router.post("/notes/{note_id}/unpin", response_model=NoteOut)
async def unpin_note(note_id: uuid.UUID, db: DbSessionDep, actor: ActorDep) -> NoteRow:
    nrepo = NoteRepository(db)
    row = await nrepo.set_pinned(note_id, False)
    if row is None:
        raise HTTPException(status_code=404, detail="note not found")
    audit = AuditRepository(db)
    await audit.append(actor=actor, action="notes.unpin", target_type="note", target_id=str(note_id), details={})
    await db.commit()
    return row
