from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.repositories.latency import LatencyRepository
from app.repositories.transcripts import TranscriptRepository
from app.services.stt.streaming import SttFinal, SttPartial

logger = logging.getLogger(__name__)


class DbTranscriptHooks:
    """Persists low-level segments and explicitly merged turns in separate rows."""

    def __init__(self, factory: async_sessionmaker[AsyncSession], session_id: uuid.UUID) -> None:
        self._factory = factory
        self._session_id = session_id

    @staticmethod
    def _timing_bounds(timing: dict[str, Any] | None) -> tuple[float | None, float | None]:
        if not timing:
            return None, None
        start = timing.get("start")
        end = timing.get("end")
        if start is None:
            start = timing.get("offset_start")
        if end is None:
            end = timing.get("offset_end")
        try:
            ts = float(start) if start is not None else None
        except (TypeError, ValueError):
            ts = None
        try:
            te = float(end) if end is not None else None
        except (TypeError, ValueError):
            te = None
        return ts, te

    async def on_stt_partial(self, ev: SttPartial) -> None:
        async with self._factory() as session:
            repo = TranscriptRepository(session)
            await repo.append_segment(
                self._session_id,
                speaker_role="user",
                text=ev.text,
                is_final=False,
                confidence=ev.confidence,
            )

    async def on_stt_final_user(self, ev: SttFinal) -> None:
        t0, t1 = self._timing_bounds(ev.timing)
        async with self._factory() as session:
            repo = TranscriptRepository(session)
            await repo.append_segment(
                self._session_id,
                speaker_role="user",
                text=ev.text,
                is_final=True,
                confidence=ev.confidence,
                timestamp_start=t0,
                timestamp_end=t1,
            )
            await repo.append_merged_turn(
                self._session_id,
                role="user",
                content=ev.text,
                route=None,
                confidence=ev.confidence,
                evidence_used=None,
                evidence_decision=None,
                citations=None,
                was_interrupted=False,
            )
            if t0 is not None and t1 is not None and t1 >= t0:
                lat = LatencyRepository(session)
                await lat.store(
                    self._session_id,
                    "stt_finalize",
                    (t1 - t0) * 1000.0,
                    {"segment_chars": len(ev.text)},
                )

    async def on_interruption(self, reason: str) -> None:
        async with self._factory() as session:
            repo = TranscriptRepository(session)
            n = await repo.mark_latest_open_turn_interrupted(self._session_id)
            if n == 0:
                logger.debug("no turn to mark interrupted session=%s reason=%s", self._session_id, reason)

    async def on_latency(self, stage: str, ms: float, meta: dict[str, Any] | None) -> None:
        async with self._factory() as session:
            repo = LatencyRepository(session)
            await repo.store(self._session_id, stage, ms, meta)

    async def on_user_turn_routed(self, utterance: str, route: str) -> None:
        del utterance
        async with self._factory() as session:
            repo = TranscriptRepository(session)
            ok = await repo.set_route_on_latest_user_turn(self._session_id, route)
            if not ok:
                logger.debug("no user turn to attach route session=%s route=%s", self._session_id, route)

    async def on_assistant_response_complete(
        self,
        *,
        content: str,
        route: str | None,
        citations: list[Any] | None = None,
        evidence_decision: dict[str, Any] | None = None,
        evidence_used: dict[str, Any] | None = None,
    ) -> None:
        async with self._factory() as session:
            repo = TranscriptRepository(session)
            await repo.append_merged_turn(
                self._session_id,
                role="assistant",
                content=content,
                route=route,
                confidence=None,
                evidence_used=evidence_used,
                evidence_decision=evidence_decision,
                citations=citations,
                was_interrupted=False,
            )
