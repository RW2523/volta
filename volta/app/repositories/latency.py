from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import LatencyMetricRow


class LatencyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def store(
        self, session_id: uuid.UUID, stage: str, ms: float, meta: dict[str, Any] | None = None
    ) -> uuid.UUID:
        row = LatencyMetricRow(session_id=session_id, stage=stage, ms=ms, meta=meta)
        self._session.add(row)
        await self._session.flush()
        return row.id

    async def list_for_session(
        self, session_id: uuid.UUID, *, limit: int = 200
    ) -> list[LatencyMetricRow]:
        stmt = (
            select(LatencyMetricRow)
            .where(LatencyMetricRow.session_id == session_id)
            .order_by(LatencyMetricRow.created_at.desc())
            .limit(min(limit, 2000))
        )
        res = await self._session.execute(stmt)
        return list(res.scalars().all())

    async def list_recent(self, *, limit: int = 200) -> list[LatencyMetricRow]:
        stmt = (
            select(LatencyMetricRow)
            .order_by(LatencyMetricRow.created_at.desc())
            .limit(min(limit, 2000))
        )
        res = await self._session.execute(stmt)
        return list(res.scalars().all())
