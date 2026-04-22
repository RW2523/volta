from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Sequence

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import RuleRow, RuleSetRow


class RuleSetRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, *, name: str, description: str | None = None) -> RuleSetRow:
        row = RuleSetRow(name=name, description=description, version=1, is_active=True)
        self._session.add(row)
        await self._session.flush()
        return row

    async def get(self, rule_set_id: uuid.UUID) -> RuleSetRow | None:
        q = (
            select(RuleSetRow)
            .options(selectinload(RuleSetRow.rules))
            .where(RuleSetRow.id == rule_set_id)
        )
        return (await self._session.execute(q)).scalar_one_or_none()

    async def list_all(self, *, limit: int = 100, offset: int = 0) -> Sequence[RuleSetRow]:
        q = select(RuleSetRow).order_by(RuleSetRow.updated_at.desc()).limit(limit).offset(offset)
        return (await self._session.execute(q)).scalars().all()

    async def update(
        self,
        rule_set_id: uuid.UUID,
        *,
        name: str | None = None,
        description: str | None = None,
        is_active: bool | None = None,
        bump_version: bool = False,
    ) -> RuleSetRow | None:
        row = await self._session.get(RuleSetRow, rule_set_id)
        if row is None:
            return None
        if name is not None:
            row.name = name
        if description is not None:
            row.description = description
        if is_active is not None:
            row.is_active = is_active
        if bump_version:
            row.version = row.version + 1
        row.updated_at = datetime.now(UTC)
        await self._session.flush()
        return row

    async def delete(self, rule_set_id: uuid.UUID) -> bool:
        row = await self._session.get(RuleSetRow, rule_set_id)
        if row is None:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True

    async def add_rule(
        self,
        rule_set_id: uuid.UUID,
        *,
        pattern: str,
        match_type: str = "substring",
        severity: str = "warn",
        priority: int = 0,
        explanation: str = "",
        suggestion: str | None = None,
        is_active: bool = True,
    ) -> RuleRow:
        r = RuleRow(
            rule_set_id=rule_set_id,
            pattern=pattern,
            match_type=match_type,
            severity=severity,
            priority=priority,
            explanation=explanation,
            suggestion=suggestion,
            is_active=is_active,
        )
        self._session.add(r)
        await self._session.flush()
        await self._bump_rule_set_version(rule_set_id)
        return r

    async def replace_rules(self, rule_set_id: uuid.UUID, rules: list[dict]) -> list[RuleRow]:
        await self._session.execute(delete(RuleRow).where(RuleRow.rule_set_id == rule_set_id))
        out: list[RuleRow] = []
        for item in rules:
            r = RuleRow(
                rule_set_id=rule_set_id,
                pattern=str(item["pattern"]),
                match_type=str(item.get("match_type") or "substring"),
                severity=str(item.get("severity") or "warn"),
                priority=int(item.get("priority") or 0),
                explanation=str(item.get("explanation") or ""),
                suggestion=item.get("suggestion"),
                is_active=bool(item.get("is_active", True)),
            )
            self._session.add(r)
            out.append(r)
        await self._session.flush()
        row = await self._session.get(RuleSetRow, rule_set_id)
        if row is not None:
            row.version = row.version + 1
            row.updated_at = datetime.now(UTC)
        await self._session.flush()
        return out

    async def _bump_rule_set_version(self, rule_set_id: uuid.UUID) -> None:
        row = await self._session.get(RuleSetRow, rule_set_id)
        if row is None:
            return
        row.version = row.version + 1
        row.updated_at = datetime.now(UTC)
        await self._session.flush()
