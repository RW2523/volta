from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import SessionRecord


class SessionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, *, title: str | None = None) -> SessionRecord:
        row = SessionRecord(title=title, primary_state="IDLE", flags={})
        self._session.add(row)
        await self._session.flush()
        return row

    async def get(self, session_id: uuid.UUID) -> SessionRecord | None:
        return await self._session.get(SessionRecord, session_id)

    async def list_sessions(self, *, limit: int = 50, offset: int = 0) -> list[SessionRecord]:
        stmt = select(SessionRecord).order_by(SessionRecord.created_at.desc()).limit(limit).offset(offset)
        res = await self._session.execute(stmt)
        return list(res.scalars().all())

    async def update_state(
        self,
        session_id: uuid.UUID,
        *,
        primary_state: str | None = None,
        muted: bool | None = None,
        turn_index: int | None = None,
        title: str | None = None,
        flags: dict[str, Any] | None = None,
    ) -> SessionRecord | None:
        row = await self.get(session_id)
        if row is None:
            return None
        if primary_state is not None:
            row.primary_state = primary_state
        if muted is not None:
            row.muted = muted
        if turn_index is not None:
            row.turn_index = turn_index
        if title is not None:
            row.title = title
        if flags is not None:
            row.flags = {**row.flags, **flags}
        row.updated_at = datetime.now(UTC)
        await self._session.flush()
        return row

    async def delete(self, session_id: uuid.UUID) -> bool:
        row = await self.get(session_id)
        if row is None:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True

    async def bump_turn_index(self, session_id: uuid.UUID) -> int | None:
        row = await self.get(session_id)
        if row is None:
            return None
        row.turn_index = row.turn_index + 1
        await self._session.flush()
        return row.turn_index
