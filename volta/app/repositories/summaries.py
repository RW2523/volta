from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import SessionSummaryRow


class SessionSummaryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def store(
        self, session_id: uuid.UUID, summary_type: str, body: dict[str, Any]
    ) -> uuid.UUID:
        row = SessionSummaryRow(session_id=session_id, summary_type=summary_type, body=body)
        self._session.add(row)
        await self._session.flush()
        return row.id

    async def list_for_session(self, session_id: uuid.UUID, *, limit: int = 100) -> list[SessionSummaryRow]:
        stmt = (
            select(SessionSummaryRow)
            .where(SessionSummaryRow.session_id == session_id)
            .order_by(SessionSummaryRow.created_at.desc())
            .limit(limit)
        )
        res = await self._session.execute(stmt)
        return list(res.scalars().all())
