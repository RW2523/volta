from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field

from app.deps import ActorDep, DbSessionDep, SensitiveOperationDep
from app.db.models import RuleRow, RuleSetRow
from app.repositories.audit import AuditRepository
from app.repositories.rule_sets import RuleSetRepository

router = APIRouter(prefix="/rules")


class RuleIn(BaseModel):
    pattern: str
    match_type: str = "substring"
    severity: str = "warn"
    priority: int = 0
    explanation: str = ""
    suggestion: str | None = None
    is_active: bool = True


class RuleSetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=256)
    description: str | None = None
    rules: list[RuleIn] = Field(default_factory=list)


class RuleSetPatch(BaseModel):
    name: str | None = None
    description: str | None = None
    is_active: bool | None = None
    rules: list[RuleIn] | None = None


class RuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    rule_set_id: uuid.UUID
    pattern: str
    match_type: str
    severity: str
    priority: int
    explanation: str
    suggestion: str | None
    is_active: bool
    created_at: datetime


class RuleSetSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    version: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class RuleSetDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    version: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
    rules: list[RuleOut]


@router.post("/upload", response_model=RuleSetDetail, status_code=status.HTTP_201_CREATED)
async def upload_rule_set(
    file: UploadFile,
    db: DbSessionDep,
    actor: ActorDep,
    _: SensitiveOperationDep,
) -> RuleSetRow:
    if not (file.filename or "").lower().endswith(".json"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Rule set upload must use a .json filename.",
        )
    raw = await file.read()
    try:
        data = json.loads(raw.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=400, detail="File must be UTF-8 JSON") from exc
    if not isinstance(data, dict):
        raise HTTPException(status_code=400, detail="JSON root must be an object")
    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        raise HTTPException(status_code=400, detail="JSON must include string `name`")
    rules_raw = data.get("rules")
    if rules_raw is not None and not isinstance(rules_raw, list):
        raise HTTPException(status_code=400, detail="`rules` must be an array")
    repo = RuleSetRepository(db)
    row = await repo.create(name=name.strip(), description=data.get("description") if isinstance(data.get("description"), str) else None)
    if isinstance(rules_raw, list) and rules_raw:
        parsed: list[dict[str, Any]] = []
        for item in rules_raw:
            if not isinstance(item, dict) or "pattern" not in item:
                raise HTTPException(status_code=400, detail="Each rule needs a `pattern` field")
            parsed.append(dict(item))
        await repo.replace_rules(row.id, parsed)
    await db.refresh(row)
    row = await repo.get(row.id)
    assert row is not None
    audit = AuditRepository(db)
    await audit.append(
        actor=actor,
        action="rules.upload",
        target_type="rule_set",
        target_id=str(row.id),
        details={"filename": file.filename},
    )
    await db.commit()
    return row


@router.post("", response_model=RuleSetDetail, status_code=status.HTTP_201_CREATED)
async def create_rule_set(body: RuleSetCreate, db: DbSessionDep, actor: ActorDep) -> RuleSetRow:
    repo = RuleSetRepository(db)
    row = await repo.create(name=body.name, description=body.description)
    if body.rules:
        await repo.replace_rules(row.id, [r.model_dump() for r in body.rules])
    row = await repo.get(row.id)
    assert row is not None
    audit = AuditRepository(db)
    await audit.append(
        actor=actor,
        action="rules.create",
        target_type="rule_set",
        target_id=str(row.id),
        details={"name": body.name},
    )
    await db.commit()
    return row


@router.get("", response_model=list[RuleSetSummary])
async def list_rule_sets(db: DbSessionDep) -> list[RuleSetRow]:
    repo = RuleSetRepository(db)
    return list(await repo.list_all(limit=200, offset=0))


@router.get("/{rule_set_id}", response_model=RuleSetDetail)
async def get_rule_set(rule_set_id: uuid.UUID, db: DbSessionDep) -> RuleSetRow:
    repo = RuleSetRepository(db)
    row = await repo.get(rule_set_id)
    if row is None:
        raise HTTPException(status_code=404, detail="rule set not found")
    return row


@router.patch("/{rule_set_id}", response_model=RuleSetDetail)
async def patch_rule_set(
    rule_set_id: uuid.UUID,
    body: RuleSetPatch,
    db: DbSessionDep,
    actor: ActorDep,
) -> RuleSetRow:
    repo = RuleSetRepository(db)
    row = await repo.update(
        rule_set_id,
        name=body.name,
        description=body.description,
        is_active=body.is_active,
        bump_version=False,
    )
    if row is None:
        raise HTTPException(status_code=404, detail="rule set not found")
    if body.rules is not None:
        await repo.replace_rules(rule_set_id, [r.model_dump() for r in body.rules])
    row = await repo.get(rule_set_id)
    assert row is not None
    audit = AuditRepository(db)
    await audit.append(
        actor=actor,
        action="rules.patch",
        target_type="rule_set",
        target_id=str(rule_set_id),
        details={},
    )
    await db.commit()
    return row


@router.delete("/{rule_set_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def delete_rule_set(
    rule_set_id: uuid.UUID,
    db: DbSessionDep,
    actor: ActorDep,
    _: SensitiveOperationDep,
) -> Response:
    repo = RuleSetRepository(db)
    ok = await repo.delete(rule_set_id)
    if not ok:
        raise HTTPException(status_code=404, detail="rule set not found")
    audit = AuditRepository(db)
    await audit.append(
        actor=actor,
        action="rules.delete",
        target_type="rule_set",
        target_id=str(rule_set_id),
        details={},
    )
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
