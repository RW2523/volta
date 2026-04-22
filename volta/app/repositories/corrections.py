from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import CorrectionRow


class CorrectionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        session_id: uuid.UUID,
        statement_text: str,
        source: str,
        payload: dict[str, Any],
    ) -> CorrectionRow:
        row = CorrectionRow(session_id=session_id, statement_text=statement_text, source=source, payload=payload)
        self._session.add(row)
        await self._session.flush()
        return row

    async def get(self, correction_id: uuid.UUID) -> CorrectionRow | None:
        return await self._session.get(CorrectionRow, correction_id)

    async def list_for_session(self, session_id: uuid.UUID, *, limit: int = 50) -> list[CorrectionRow]:
        q = (
            select(CorrectionRow)
            .where(CorrectionRow.session_id == session_id)
            .order_by(CorrectionRow.created_at.desc())
            .limit(limit)
        )
        return list((await self._session.execute(q)).scalars().all())

    async def dismiss(self, correction_id: uuid.UUID) -> CorrectionRow | None:
        row = await self.get(correction_id)
        if row is None:
            return None
        row.dismissed_at = datetime.now(UTC)
        await self._session.flush()
        return row

    async def mark_unhelpful(self, correction_id: uuid.UUID) -> CorrectionRow | None:
        row = await self.get(correction_id)
        if row is None:
            return None
        row.unhelpful_at = datetime.now(UTC)
        await self._session.flush()
        return row

    async def link_saved_note(self, correction_id: uuid.UUID, note_id: uuid.UUID) -> CorrectionRow | None:
        row = await self.get(correction_id)
        if row is None:
            return None
        row.saved_note_id = note_id
        await self._session.flush()
        return row
