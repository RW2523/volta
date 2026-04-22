from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import TranscriptSegmentRow, TranscriptTurnRow


class TranscriptRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _is_postgres(self) -> bool:
        return self._session.bind.dialect.name == "postgresql"  # type: ignore[union-attr]

    async def _next_segment_index(self, session_id: uuid.UUID) -> int:
        stmt = select(func.coalesce(func.max(TranscriptSegmentRow.segment_index), -1)).where(
            TranscriptSegmentRow.session_id == session_id
        )
        res = await self._session.execute(stmt)
        return int(res.scalar_one()) + 1

    async def _next_turn_index(self, session_id: uuid.UUID) -> int:
        stmt = select(func.coalesce(func.max(TranscriptTurnRow.turn_index), -1)).where(
            TranscriptTurnRow.session_id == session_id
        )
        res = await self._session.execute(stmt)
        return int(res.scalar_one()) + 1

    async def append_segment(
        self,
        session_id: uuid.UUID,
        *,
        speaker_role: str,
        text: str,
        is_final: bool,
        confidence: float | None,
        timestamp_start: float | None = None,
        timestamp_end: float | None = None,
    ) -> uuid.UUID:
        idx = await self._next_segment_index(session_id)
        row = TranscriptSegmentRow(
            session_id=session_id,
            segment_index=idx,
            speaker_role=speaker_role,
            text=text,
            timestamp_start=timestamp_start,
            timestamp_end=timestamp_end,
            is_final=is_final,
            confidence=confidence,
        )
        self._session.add(row)
        await self._session.flush()
        return row.id

    async def append_merged_turn(
        self,
        session_id: uuid.UUID,
        *,
        role: str,
        content: str,
        route: str | None = None,
        confidence: float | None = None,
        evidence_used: dict[str, Any] | None = None,
        evidence_decision: dict[str, Any] | None = None,
        citations: list[Any] | None = None,
        was_interrupted: bool = False,
    ) -> uuid.UUID:
        """Explicit merged user-facing turn (separate from low-level segments)."""
        turn_index = await self._next_turn_index(session_id)
        row = TranscriptTurnRow(
            session_id=session_id,
            turn_index=turn_index,
            role=role,
            content=content,
            route=route,
            was_interrupted=was_interrupted,
            confidence=confidence,
            evidence_used=evidence_used,
            evidence_decision=evidence_decision,
            citations=citations,
        )
        self._session.add(row)
        await self._session.flush()
        return row.id

    async def set_route_on_latest_user_turn(self, session_id: uuid.UUID, route: str) -> bool:
        stmt = (
            select(TranscriptTurnRow)
            .where(TranscriptTurnRow.session_id == session_id, TranscriptTurnRow.role == "user")
            .order_by(TranscriptTurnRow.turn_index.desc())
            .limit(1)
        )
        res = await self._session.execute(stmt)
        row = res.scalar_one_or_none()
        if row is None:
            return False
        row.route = route
        await self._session.flush()
        return True

    async def mark_latest_open_turn_interrupted(self, session_id: uuid.UUID) -> int:
        """Prefer the latest assistant turn; otherwise mark the latest non-interrupted turn."""
        for role in ("assistant", "user"):
            subq = (
                select(TranscriptTurnRow.id)
                .where(
                    TranscriptTurnRow.session_id == session_id,
                    TranscriptTurnRow.role == role,
                    TranscriptTurnRow.was_interrupted.is_(False),
                )
                .order_by(TranscriptTurnRow.turn_index.desc())
                .limit(1)
            )
            res = await self._session.execute(subq)
            turn_id = res.scalar_one_or_none()
            if turn_id is not None:
                await self._session.execute(
                    update(TranscriptTurnRow)
                    .where(TranscriptTurnRow.id == turn_id)
                    .values(was_interrupted=True)
                )
                return 1
        return 0

    async def fetch_transcript(
        self, session_id: uuid.UUID, *, search: str | None = None
    ) -> tuple[list[TranscriptSegmentRow], list[TranscriptTurnRow]]:
        seg_stmt = select(TranscriptSegmentRow).where(TranscriptSegmentRow.session_id == session_id)
        turn_stmt = select(TranscriptTurnRow).where(TranscriptTurnRow.session_id == session_id)
        if search and search.strip():
            q = search.strip()
            if self._is_postgres():
                seg_stmt = seg_stmt.where(
                    func.to_tsvector("english", TranscriptSegmentRow.text).op("@@")(
                        func.plainto_tsquery("english", q)
                    )
                )
                turn_stmt = turn_stmt.where(
                    func.to_tsvector("english", TranscriptTurnRow.content).op("@@")(
                        func.plainto_tsquery("english", q)
                    )
                )
            else:
                like = f"%{q}%"
                seg_stmt = seg_stmt.where(TranscriptSegmentRow.text.ilike(like))
                turn_stmt = turn_stmt.where(TranscriptTurnRow.content.ilike(like))
        seg_stmt = seg_stmt.order_by(TranscriptSegmentRow.segment_index.asc())
        turn_stmt = turn_stmt.order_by(TranscriptTurnRow.turn_index.asc())
        segs = list((await self._session.execute(seg_stmt)).scalars().all())
        turns = list((await self._session.execute(turn_stmt)).scalars().all())
        return segs, turns
