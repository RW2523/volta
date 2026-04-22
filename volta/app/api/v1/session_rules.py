from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.deps import ActorDep, DbSessionDep, SensitiveOperationDep
from app.repositories.audit import AuditRepository
from app.repositories.rule_sets import RuleSetRepository
from app.repositories.session_rule_sets import SessionRuleSetRepository
from app.repositories.sessions import SessionRepository

router = APIRouter()


class ActivateRuleSetBody(BaseModel):
    rule_set_id: uuid.UUID


class DeactivateRuleSetBody(BaseModel):
    rule_set_id: uuid.UUID


class OrderRuleSetsBody(BaseModel):
    rule_set_ids: list[uuid.UUID] = Field(default_factory=list, max_length=64)


@router.post("/sessions/{session_id}/rules/activate")
async def activate_rule_set(
    session_id: uuid.UUID,
    body: ActivateRuleSetBody,
    db: DbSessionDep,
    actor: ActorDep,
    _: SensitiveOperationDep,
) -> dict:
    srepo = SessionRepository(db)
    if await srepo.get(session_id) is None:
        raise HTTPException(status_code=404, detail="session not found")
    rrepo = RuleSetRepository(db)
    if await rrepo.get(body.rule_set_id) is None:
        raise HTTPException(status_code=404, detail="rule set not found")
    rsrepo = SessionRuleSetRepository(db)
    row = await rsrepo.activate(session_id, body.rule_set_id)
    audit = AuditRepository(db)
    await audit.append(
        actor=actor,
        action="session.rules.activate",
        target_type="session",
        target_id=str(session_id),
        details={"rule_set_id": str(body.rule_set_id)},
    )
    await db.commit()
    return {"ok": True, "id": str(row.id), "rule_set_id": str(row.rule_set_id), "sort_order": row.sort_order}


@router.post("/sessions/{session_id}/rules/deactivate")
async def deactivate_rule_set(
    session_id: uuid.UUID,
    body: DeactivateRuleSetBody,
    db: DbSessionDep,
    actor: ActorDep,
    _: SensitiveOperationDep,
) -> dict:
    srepo = SessionRepository(db)
    if await srepo.get(session_id) is None:
        raise HTTPException(status_code=404, detail="session not found")
    rsrepo = SessionRuleSetRepository(db)
    row = await rsrepo.deactivate(session_id, body.rule_set_id)
    if row is None:
        raise HTTPException(status_code=404, detail="rule set binding not found")
    audit = AuditRepository(db)
    await audit.append(
        actor=actor,
        action="session.rules.deactivate",
        target_type="session",
        target_id=str(session_id),
        details={"rule_set_id": str(body.rule_set_id)},
    )
    await db.commit()
    return {"ok": True}


@router.patch("/sessions/{session_id}/rules/order")
async def order_rule_sets(
    session_id: uuid.UUID,
    body: OrderRuleSetsBody,
    db: DbSessionDep,
    actor: ActorDep,
    _: SensitiveOperationDep,
) -> dict:
    srepo = SessionRepository(db)
    if await srepo.get(session_id) is None:
        raise HTTPException(status_code=404, detail="session not found")
    rsrepo = SessionRuleSetRepository(db)
    await rsrepo.set_order(session_id, body.rule_set_ids)
    audit = AuditRepository(db)
    await audit.append(
        actor=actor,
        action="session.rules.order",
        target_type="session",
        target_id=str(session_id),
        details={"rule_set_ids": [str(x) for x in body.rule_set_ids]},
    )
    await db.commit()
    return {"ok": True, "order": [str(x) for x in body.rule_set_ids]}
