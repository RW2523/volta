from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import NoteRow


class NoteRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        session_id: uuid.UUID,
        note_type: str,
        title: str,
        content: str,
        linked_citations: list[Any] | None = None,
        linked_correction_id: uuid.UUID | None = None,
        is_pinned: bool = False,
    ) -> NoteRow:
        row = NoteRow(
            session_id=session_id,
            note_type=note_type,
            title=title,
            content=content,
            linked_citations=linked_citations,
            linked_correction_id=linked_correction_id,
            is_pinned=is_pinned,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def get(self, note_id: uuid.UUID) -> NoteRow | None:
        return await self._session.get(NoteRow, note_id)

    async def list_for_session(
        self,
        session_id: uuid.UUID,
        *,
        q: str | None = None,
        pinned_only: bool = False,
        limit: int = 100,
        offset: int = 0,
    ) -> list[NoteRow]:
        stmt = select(NoteRow).where(NoteRow.session_id == session_id)
        if pinned_only:
            stmt = stmt.where(NoteRow.is_pinned.is_(True))
        if q and q.strip():
            pat = f"%{q.strip()}%"
            stmt = stmt.where(or_(NoteRow.title.ilike(pat), NoteRow.content.ilike(pat)))
        stmt = stmt.order_by(NoteRow.is_pinned.desc(), NoteRow.updated_at.desc()).limit(min(limit, 500)).offset(offset)
        return list((await self._session.execute(stmt)).scalars().all())

    async def update(
        self,
        note_id: uuid.UUID,
        *,
        note_type: str | None = None,
        title: str | None = None,
        content: str | None = None,
        linked_citations: list[Any] | None | object = object(),
        linked_correction_id: uuid.UUID | None | object = object(),
        is_pinned: bool | None = None,
    ) -> NoteRow | None:
        row = await self.get(note_id)
        if row is None:
            return None
        if note_type is not None:
            row.note_type = note_type
        if title is not None:
            row.title = title
        if content is not None:
            row.content = content
        if linked_citations is not object():
            row.linked_citations = linked_citations  # type: ignore[assignment]
        if linked_correction_id is not object():
            row.linked_correction_id = linked_correction_id  # type: ignore[assignment]
        if is_pinned is not None:
            row.is_pinned = is_pinned
        row.updated_at = datetime.now(UTC)
        await self._session.flush()
        return row

    async def set_pinned(self, note_id: uuid.UUID, pinned: bool) -> NoteRow | None:
        return await self.update(note_id, is_pinned=pinned)

    async def delete(self, note_id: uuid.UUID) -> bool:
        row = await self.get(note_id)
        if row is None:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True
