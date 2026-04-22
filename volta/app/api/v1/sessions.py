from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict

from app.db.models import SessionRecord
from app.deps import ActorDep, DbSessionDep, SensitiveOperationDep, SettingsDep
from app.models.schemas import LatencyMetricOut
from app.repositories.audit import AuditRepository
from app.repositories.latency import LatencyRepository
from app.repositories.room import RoomActionItemRepository, RoomSuggestionRepository, RoomTopicRepository
from app.repositories.sessions import SessionRepository
from app.repositories.summaries import SessionSummaryRepository
from app.repositories.transcripts import TranscriptRepository

router = APIRouter()


class SessionCreate(BaseModel):
    title: str | None = None


class SessionPatch(BaseModel):
    primary_state: str | None = None
    muted: bool | None = None
    title: str | None = None
    turn_index: int | None = None
    flags: dict[str, Any] | None = None


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str | None
    primary_state: str
    muted: bool
    turn_index: int
    flags: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class TranscriptSegmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    segment_index: int
    speaker_role: str
    text: str
    timestamp_start: float | None
    timestamp_end: float | None
    is_final: bool
    confidence: float | None
    created_at: datetime


class TranscriptTurnOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    turn_index: int
    role: str
    content: str
    route: str | None
    was_interrupted: bool
    confidence: float | None
    evidence_used: dict[str, Any] | None
    evidence_decision: dict[str, Any] | None
    citations: list[Any] | None
    created_at: datetime


class TranscriptBundle(BaseModel):
    segments: list[TranscriptSegmentOut]
    turns: list[TranscriptTurnOut]


class SummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    summary_type: str
    body: dict[str, Any]
    created_at: datetime


class ExportResponse(BaseModel):
    filename: str
    path: str
    bytes_written: int


class RoomSuggestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    category: str
    title: str
    body: str
    confidence: float
    status: str
    meta: dict[str, Any] | None = None
    created_at: datetime


class RoomTopicOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    topic: str
    confidence: float
    created_at: datetime


class RoomActionItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    text: str
    done: bool
    created_at: datetime


class RoomStateOut(BaseModel):
    """Bundled Room Mode persistence for UI polling (`requirements.md` §5.5)."""

    rolling_summary_text: str
    rolling_slices: list[SummaryOut]
    suggestions: list[RoomSuggestionOut]
    topics: list[RoomTopicOut]
    action_items: list[RoomActionItemOut]


async def _get_session_row(repo: SessionRepository, session_id: uuid.UUID) -> SessionRecord:
    row = await repo.get(session_id)
    if row is None:
        raise HTTPException(status_code=404, detail="session not found")
    return row


@router.post("/sessions", response_model=SessionOut, status_code=201)
async def create_session(body: SessionCreate, db: DbSessionDep) -> SessionRecord:
    repo = SessionRepository(db)
    return await repo.create(title=body.title)


@router.get("/sessions", response_model=list[SessionOut])
async def list_sessions(db: DbSessionDep, limit: int = 50, offset: int = 0) -> list[SessionRecord]:
    repo = SessionRepository(db)
    return await repo.list_sessions(limit=min(limit, 200), offset=offset)


@router.get("/sessions/{session_id}", response_model=SessionOut)
async def get_session(session_id: uuid.UUID, db: DbSessionDep) -> SessionRecord:
    repo = SessionRepository(db)
    return await _get_session_row(repo, session_id)


@router.patch("/sessions/{session_id}", response_model=SessionOut)
async def patch_session(session_id: uuid.UUID, body: SessionPatch, db: DbSessionDep) -> SessionRecord:
    repo = SessionRepository(db)
    row = await repo.update_state(
        session_id,
        primary_state=body.primary_state,
        muted=body.muted,
        turn_index=body.turn_index,
        title=body.title,
        flags=body.flags,
    )
    if row is None:
        raise HTTPException(status_code=404, detail="session not found")
    return row


@router.delete("/sessions/{session_id}", status_code=204, response_class=Response)
async def delete_session(
    session_id: uuid.UUID,
    db: DbSessionDep,
    actor: ActorDep,
    _: SensitiveOperationDep,
) -> Response:
    sessions = SessionRepository(db)
    row = await sessions.get(session_id)
    if row is None:
        raise HTTPException(status_code=404, detail="session not found")
    audit = AuditRepository(db)
    await audit.append(
        actor=actor,
        action="session.delete",
        target_type="session",
        target_id=str(session_id),
        details={"title": row.title},
    )
    await sessions.delete(session_id)
    return Response(status_code=204)


@router.get("/sessions/{session_id}/transcript", response_model=TranscriptBundle)
async def get_transcript(session_id: uuid.UUID, db: DbSessionDep, q: str | None = None) -> TranscriptBundle:
    sessions = SessionRepository(db)
    await _get_session_row(sessions, session_id)
    trepo = TranscriptRepository(db)
    segs, turns = await trepo.fetch_transcript(session_id, search=q)
    return TranscriptBundle(
        segments=[TranscriptSegmentOut.model_validate(s) for s in segs],
        turns=[TranscriptTurnOut.model_validate(t) for t in turns],
    )


@router.get("/sessions/{session_id}/summary", response_model=list[SummaryOut])
async def get_summaries(session_id: uuid.UUID, db: DbSessionDep) -> list[SummaryOut]:
    sessions = SessionRepository(db)
    await _get_session_row(sessions, session_id)
    srepo = SessionSummaryRepository(db)
    rows = await srepo.list_for_session(session_id)
    return [SummaryOut.model_validate(r) for r in rows]


@router.get("/sessions/{session_id}/room", response_model=RoomStateOut)
async def get_room_state(session_id: uuid.UUID, db: DbSessionDep) -> RoomStateOut:
    sessions = SessionRepository(db)
    await _get_session_row(sessions, session_id)
    srepo = SessionSummaryRepository(db)
    sums = await srepo.list_for_session(session_id, limit=300)
    rolling = [r for r in sums if r.summary_type == "room_rolling_slice"]
    rolling_chrono = list(reversed(rolling))
    lines: list[str] = []
    for r in rolling_chrono:
        body = r.body or {}
        t = body.get("text")
        if isinstance(t, str) and t.strip():
            lines.append(t.strip())
    rolling_text = "\n".join(lines)
    sug_repo = RoomSuggestionRepository(db)
    top_repo = RoomTopicRepository(db)
    act_repo = RoomActionItemRepository(db)
    suggestions = await sug_repo.list_for_session(session_id, limit=80)
    topics = await top_repo.list_for_session(session_id, limit=80)
    actions = await act_repo.list_for_session(session_id, limit=80)
    return RoomStateOut(
        rolling_summary_text=rolling_text,
        rolling_slices=[SummaryOut.model_validate(r) for r in rolling[:50]],
        suggestions=[RoomSuggestionOut.model_validate(s) for s in suggestions],
        topics=[RoomTopicOut.model_validate(t) for t in topics],
        action_items=[RoomActionItemOut.model_validate(a) for a in actions],
    )


@router.get("/sessions/{session_id}/latency-metrics", response_model=list[LatencyMetricOut])
async def list_session_latency_metrics(session_id: uuid.UUID, db: DbSessionDep) -> list[LatencyMetricOut]:
    sessions = SessionRepository(db)
    await _get_session_row(sessions, session_id)
    lrepo = LatencyRepository(db)
    rows = await lrepo.list_for_session(session_id, limit=500)
    return [
        LatencyMetricOut(
            id=str(r.id),
            session_id=str(r.session_id),
            stage=r.stage,
            ms=float(r.ms),
            meta=r.meta,
            created_at=r.created_at.isoformat(),
        )
        for r in rows
    ]


@router.post("/sessions/{session_id}/export", response_model=ExportResponse)
async def export_session(
    session_id: uuid.UUID,
    db: DbSessionDep,
    settings: SettingsDep,
    actor: ActorDep,
    _: SensitiveOperationDep,
) -> ExportResponse:
    sessions = SessionRepository(db)
    row = await _get_session_row(sessions, session_id)
    trepo = TranscriptRepository(db)
    segs, turns = await trepo.fetch_transcript(session_id, search=None)
    srepo = SessionSummaryRepository(db)
    sums = await srepo.list_for_session(session_id, limit=500)

    payload = {
        "exported_at": datetime.now().isoformat(),
        "session": {
            "id": str(row.id),
            "title": row.title,
            "primary_state": row.primary_state,
            "muted": row.muted,
            "turn_index": row.turn_index,
            "flags": row.flags,
            "created_at": row.created_at.isoformat(),
            "updated_at": row.updated_at.isoformat(),
        },
        "transcript_segments": [TranscriptSegmentOut.model_validate(s).model_dump(mode="json") for s in segs],
        "transcript_turns": [TranscriptTurnOut.model_validate(t).model_dump(mode="json") for t in turns],
        "session_summaries": [SummaryOut.model_validate(x).model_dump(mode="json") for x in sums],
    }
    raw = json.dumps(payload, indent=2, default=str).encode("utf-8")

    out_dir = Path(settings.export_base_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    safe_ts = datetime.now().isoformat().replace(":", "-")
    filename = f"{session_id}_{safe_ts}.json"
    path = out_dir / filename
    path.write_bytes(raw)

    audit = AuditRepository(db)
    await audit.append(
        actor=actor,
        action="session.export",
        target_type="session",
        target_id=str(session_id),
        details={"filename": filename, "bytes": len(raw)},
    )

    return ExportResponse(filename=filename, path=str(path.resolve()), bytes_written=len(raw))
