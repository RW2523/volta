from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import RoomActionItemRow, RoomSuggestionRow, RoomTopicRow


class RoomSuggestionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, suggestion_id: uuid.UUID) -> RoomSuggestionRow | None:
        return await self._session.get(RoomSuggestionRow, suggestion_id)

    async def create(
        self,
        *,
        session_id: uuid.UUID,
        category: str,
        title: str,
        body: str,
        confidence: float,
        status: str = "queued",
        meta: dict[str, Any] | None = None,
    ) -> RoomSuggestionRow:
        row = RoomSuggestionRow(
            session_id=session_id,
            category=category,
            title=title,
            body=body,
            confidence=confidence,
            status=status,
            meta=meta,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def list_for_session(self, session_id: uuid.UUID, *, limit: int = 50) -> list[RoomSuggestionRow]:
        q = (
            select(RoomSuggestionRow)
            .where(RoomSuggestionRow.session_id == session_id)
            .order_by(RoomSuggestionRow.created_at.desc())
            .limit(limit)
        )
        return list((await self._session.execute(q)).scalars().all())

    async def mark_status(self, suggestion_id: uuid.UUID, status: str) -> RoomSuggestionRow | None:
        row = await self.get(suggestion_id)
        if row is None:
            return None
        row.status = status
        await self._session.flush()
        return row


class RoomTopicRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, *, session_id: uuid.UUID, topic: str, confidence: float) -> RoomTopicRow:
        row = RoomTopicRow(session_id=session_id, topic=topic, confidence=confidence)
        self._session.add(row)
        await self._session.flush()
        return row

    async def list_for_session(self, session_id: uuid.UUID, *, limit: int = 80) -> list[RoomTopicRow]:
        q = (
            select(RoomTopicRow)
            .where(RoomTopicRow.session_id == session_id)
            .order_by(RoomTopicRow.created_at.desc())
            .limit(limit)
        )
        return list((await self._session.execute(q)).scalars().all())


class RoomActionItemRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, *, session_id: uuid.UUID, text: str) -> RoomActionItemRow:
        row = RoomActionItemRow(session_id=session_id, text=text, done=False)
        self._session.add(row)
        await self._session.flush()
        return row

    async def list_for_session(self, session_id: uuid.UUID, *, limit: int = 80) -> list[RoomActionItemRow]:
        q = (
            select(RoomActionItemRow)
            .where(RoomActionItemRow.session_id == session_id)
            .order_by(RoomActionItemRow.created_at.desc())
            .limit(limit)
        )
        return list((await self._session.execute(q)).scalars().all())


async def process_room_utterance(
    factory: async_sessionmaker[AsyncSession],
    session_id: uuid.UUID,
    text: str,
    *,
    emit: Any | None = None,
) -> dict[str, Any]:
    """
    Rolling room intel (deterministic MVP). Never invokes TTS or LLM.
    """
    out: dict[str, Any] = {"suggestions": [], "topics": [], "action_items": []}
    t = (text or "").strip()
    if not t:
        return out
    async with factory() as session:
        srepo = RoomSuggestionRepository(session)
        trepo = RoomTopicRepository(session)
        arepo = RoomActionItemRepository(session)
        from app.repositories.summaries import SessionSummaryRepository

        summ = SessionSummaryRepository(session)
        await summ.store(
            session_id,
            "room_rolling_slice",
            {"text": t[:2000], "len": len(t)},
        )

        tl = t.lower()
        if "?" in t:
            row = await srepo.create(
                session_id=session_id,
                category="follow_up_question",
                title="Question detected",
                body=t[:800],
                confidence=0.55,
                meta={"source": "heuristic"},
            )
            out["suggestions"].append({"id": str(row.id), "category": row.category})
        if any(x in tl for x in ("contradict", "disagree", "actually no")):
            row = await srepo.create(
                session_id=session_id,
                category="contradiction",
                title="Possible contradiction",
                body=t[:800],
                confidence=0.52,
                meta={"source": "heuristic"},
            )
            out["suggestions"].append({"id": str(row.id), "category": row.category})
        if any(x in tl for x in ("incorrect", "wrong", "false", "not true")):
            row = await srepo.create(
                session_id=session_id,
                category="fact_check",
                title="Fact-check cue",
                body=t[:800],
                confidence=0.58,
                meta={"source": "heuristic"},
            )
            out["suggestions"].append({"id": str(row.id), "category": row.category})
        if any(x in tl for x in ("remember to", "don't forget", "need to", "should ", "must ")):
            row = await srepo.create(
                session_id=session_id,
                category="action_reminder",
                title="Action reminder",
                body=t[:800],
                confidence=0.6,
                meta={"source": "heuristic"},
            )
            out["suggestions"].append({"id": str(row.id), "category": row.category})
            arow = await arepo.create(session_id=session_id, text=t[:500])
            out["action_items"].append({"id": str(arow.id)})

        if len(out["suggestions"]) < 2 and len(t) > 30:
            row = await srepo.create(
                session_id=session_id,
                category="relevant_knowledge",
                title="Indexed knowledge may apply",
                body=t[:800],
                confidence=0.45,
                meta={"source": "rolling_context"},
            )
            out["suggestions"].append({"id": str(row.id), "category": row.category})

        for w in sorted({x for x in t.split() if len(x) > 5}, key=len, reverse=True)[:3]:
            tr = await trepo.create(session_id=session_id, topic=w[:200], confidence=0.42)
            out["topics"].append({"id": str(tr.id), "topic": tr.topic})

        await session.commit()

    if emit is not None:
        await emit({"kind": "room_intel", "session_id": str(session_id), **out})
    return out
