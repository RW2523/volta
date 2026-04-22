from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from app.deps import ActorDep, SensitiveConfigPatchDep, get_app_config_repo
from app.models.schemas import AppConfigPatchRequest, AppConfigResponse
from app.repositories.app_config import AppConfigRepository
from app.repositories.audit import AuditRepository

router = APIRouter()


@router.get("/config", response_model=AppConfigResponse)
async def get_config(repo: AppConfigRepository = Depends(get_app_config_repo)) -> AppConfigResponse:
    body, updated = await repo.load()
    return AppConfigResponse(
        body=body,
        storage=repo.storage,
        updated_at=updated.isoformat() if updated else None,
    )


@router.patch("/config", response_model=AppConfigResponse)
async def patch_config(
    request: Request,
    patch: AppConfigPatchRequest,
    repo: AppConfigRepository = Depends(get_app_config_repo),
    actor: ActorDep,
    _: SensitiveConfigPatchDep,
) -> AppConfigResponse:
    body, updated = await repo.patch(patch)
    factory = getattr(request.app.state, "async_session_factory", None)
    if factory is not None:
        async with factory() as session:
            audit = AuditRepository(session)
            await audit.append(
                actor=actor,
                action="config.patch",
                target_type="app_config",
                target_id="1",
                details=patch.model_dump(exclude_none=True),
            )
            await session.commit()
    return AppConfigResponse(
        body=body,
        storage=repo.storage,
        updated_at=updated.isoformat() if updated else None,
    )
