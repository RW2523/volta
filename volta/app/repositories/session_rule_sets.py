from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import RuleRow, RuleSetRow, SessionRuleSetRow


class SessionRuleSetRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_active_ordered(self, session_id: uuid.UUID) -> list[SessionRuleSetRow]:
        """Enabled session bindings, ordered by sort_order, with active rule sets only."""
        q = (
            select(SessionRuleSetRow)
            .join(RuleSetRow, SessionRuleSetRow.rule_set_id == RuleSetRow.id)
            .options(selectinload(SessionRuleSetRow.rule_set).selectinload(RuleSetRow.rules))
            .where(
                SessionRuleSetRow.session_id == session_id,
                SessionRuleSetRow.enabled.is_(True),
                RuleSetRow.is_active.is_(True),
            )
            .order_by(SessionRuleSetRow.sort_order.asc(), SessionRuleSetRow.activated_at.asc())
        )
        return list((await self._session.execute(q)).scalars().all())

    async def activate(self, session_id: uuid.UUID, rule_set_id: uuid.UUID) -> SessionRuleSetRow:
        existing = await self._session.execute(
            select(SessionRuleSetRow).where(
                SessionRuleSetRow.session_id == session_id,
                SessionRuleSetRow.rule_set_id == rule_set_id,
            )
        )
        row = existing.scalar_one_or_none()
        if row is None:
            mx = await self._max_sort_order(session_id)
            row = SessionRuleSetRow(
                session_id=session_id,
                rule_set_id=rule_set_id,
                sort_order=mx + 1,
                enabled=True,
            )
            self._session.add(row)
        else:
            row.enabled = True
            row.activated_at = datetime.now(UTC)
        await self._session.flush()
        return row

    async def deactivate(self, session_id: uuid.UUID, rule_set_id: uuid.UUID) -> SessionRuleSetRow | None:
        q = select(SessionRuleSetRow).where(
            SessionRuleSetRow.session_id == session_id,
            SessionRuleSetRow.rule_set_id == rule_set_id,
        )
        row = (await self._session.execute(q)).scalar_one_or_none()
        if row is None:
            return None
        row.enabled = False
        await self._session.flush()
        return row

    async def set_order(self, session_id: uuid.UUID, ordered_rule_set_ids: list[uuid.UUID]) -> None:
        for i, rid in enumerate(ordered_rule_set_ids):
            await self._session.execute(
                update(SessionRuleSetRow)
                .where(SessionRuleSetRow.session_id == session_id, SessionRuleSetRow.rule_set_id == rid)
                .values(sort_order=i)
            )
        await self._session.flush()

    async def list_bindings(self, session_id: uuid.UUID) -> list[SessionRuleSetRow]:
        q = (
            select(SessionRuleSetRow)
            .options(selectinload(SessionRuleSetRow.rule_set).selectinload(RuleSetRow.rules))
            .where(SessionRuleSetRow.session_id == session_id)
            .order_by(SessionRuleSetRow.sort_order.asc())
        )
        return list((await self._session.execute(q)).scalars().all())

    async def _max_sort_order(self, session_id: uuid.UUID) -> int:
        q = select(SessionRuleSetRow.sort_order).where(SessionRuleSetRow.session_id == session_id)
        vals = (await self._session.execute(q)).scalars().all()
        return max(vals) if vals else -1


async def load_rules_for_evaluation(
    session: AsyncSession,
    session_id: uuid.UUID,
) -> list[tuple[int, RuleSetRow, list[RuleRow]]]:
    """Return (sort_order, rule_set, active rules sorted by priority desc) for rules-engine."""
    repo = SessionRuleSetRepository(session)
    links = await repo.list_active_ordered(session_id)
    out: list[tuple[int, RuleSetRow, list[RuleRow]]] = []
    for link in links:
        rs = link.rule_set
        rules = [r for r in rs.rules if r.is_active]
        rules.sort(key=lambda r: (-r.priority, str(r.id)))
        out.append((link.sort_order, rs, rules))
    return out
