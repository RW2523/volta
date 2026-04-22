from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.repositories.app_config import AppConfigRepository
from app.services.metrics import MetricsRegistry, get_metrics_registry


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    factory = getattr(request.app.state, "async_session_factory", None)
    if factory is None:
        raise HTTPException(status_code=503, detail="Database not configured")
    async with factory() as session:
        yield session


def get_app_config_repo(request: Request) -> AppConfigRepository:
    repo = getattr(request.app.state, "app_config_repository", None)
    if repo is None:
        raise RuntimeError("app_config_repository not initialized")
    return repo


def get_metrics(request: Request) -> MetricsRegistry:
    reg = getattr(request.app.state, "metrics_registry", None)
    if reg is None:
        return get_metrics_registry()
    return reg


def actor_dep(x_volta_actor: Annotated[str | None, Header(alias="X-Volta-Actor")] = None) -> str:
    return x_volta_actor or "anonymous"


SettingsDep = Annotated[Settings, Depends(get_settings)]
ActorDep = Annotated[str, Depends(actor_dep)]


def _bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.split(None, 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip() or None
    return None


async def verify_sensitive_operation(
    settings: SettingsDep,
    actor: ActorDep,
    authorization: Annotated[str | None, Header()] = None,
    x_volta_token: Annotated[str | None, Header(alias="X-Volta-Token")] = None,
) -> None:
    """
    Local auth scaffold (`architecture.md` §10): optional `VOLTA_API_TOKEN` gates sensitive routes;
    otherwise a non-anonymous `X-Volta-Actor` is required when `sensitive_require_named_actor` is true.
    """
    if settings.volta_api_token:
        bearer = _bearer_token(authorization)
        ok = (x_volta_token == settings.volta_api_token) or (bearer == settings.volta_api_token)
        if not ok:
            raise HTTPException(
                status_code=401,
                detail="Valid API token required (Authorization: Bearer … or X-Volta-Token).",
            )
        return
    if settings.sensitive_require_named_actor and actor == "anonymous":
        raise HTTPException(
            status_code=403,
            detail="Named actor required (send header X-Volta-Actor) for this operation.",
        )


SensitiveOperationDep = Annotated[None, Depends(verify_sensitive_operation)]


async def verify_sensitive_when_db_configured(
    request: Request,
    settings: SettingsDep,
    actor: ActorDep,
    authorization: Annotated[str | None, Header()] = None,
    x_volta_token: Annotated[str | None, Header(alias="X-Volta-Token")] = None,
) -> None:
    """Require auth for config changes only when a database session factory exists."""
    if getattr(request.app.state, "async_session_factory", None) is None:
        return
    await verify_sensitive_operation(settings, actor, authorization, x_volta_token)


SensitiveConfigPatchDep = Annotated[None, Depends(verify_sensitive_when_db_configured)]

ConfigRepoDep = Annotated[AppConfigRepository, Depends(get_app_config_repo)]
MetricsDep = Annotated[MetricsRegistry, Depends(get_metrics)]
DbSessionDep = Annotated[AsyncSession, Depends(get_db)]
