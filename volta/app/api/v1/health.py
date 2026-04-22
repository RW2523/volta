from __future__ import annotations

import logging

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.deps import get_metrics
from app.models.schemas import ComponentState, HealthResponse
from app.services.health_service import compute_health
from app.services.metrics import MetricsRegistry

logger = logging.getLogger(__name__)

router = APIRouter()


def _degraded_component_names(health: HealthResponse) -> list[str]:
    return [name for name, ch in health.components.items() if ch.state is ComponentState.down]


@router.get("/health", response_model=HealthResponse)
async def health(
    settings: Settings = Depends(get_settings),
    metrics: MetricsRegistry = Depends(get_metrics),
) -> HealthResponse:
    h = await compute_health(settings)
    await metrics.set_health_snapshot(h.status, _degraded_component_names(h))
    await metrics.increment("health_checks")
    logger.info("health status=%s", h.status.value)
    return h
