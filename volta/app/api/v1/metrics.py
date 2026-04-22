from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException

from app.config import Settings, get_settings
from app.deps import DbSessionDep, get_metrics
from app.models.schemas import LatencyMetricOut, MetricsLatencyResponse, MetricsSummaryResponse
from app.repositories.latency import LatencyRepository
from app.repositories.sessions import SessionRepository
from app.services.health_service import compute_health
from app.services.metrics import MetricsRegistry

router = APIRouter()


@router.get("/metrics/summary", response_model=MetricsSummaryResponse)
async def metrics_summary(
    settings: Settings = Depends(get_settings),
    metrics: MetricsRegistry = Depends(get_metrics),
) -> MetricsSummaryResponse:
    health = await compute_health(settings)
    counters, last_h, degraded = await metrics.summary()
    return MetricsSummaryResponse(
        counters=counters,
        health_status=last_h or health.status,
        degraded_components=degraded,
    )


@router.get("/metrics/latency", response_model=MetricsLatencyResponse)
async def metrics_latency(
    metrics: MetricsRegistry = Depends(get_metrics),
) -> MetricsLatencyResponse:
    stages = await metrics.latency_stages()
    return MetricsLatencyResponse(stages=stages)


@router.get("/metrics/latency/persisted", response_model=list[LatencyMetricOut])
async def metrics_latency_persisted(
    db: DbSessionDep,
    session_id: uuid.UUID | None = None,
    limit: int = 200,
) -> list[LatencyMetricOut]:
    lrepo = LatencyRepository(db)
    if session_id is not None:
        srepo = SessionRepository(db)
        if await srepo.get(session_id) is None:
            raise HTTPException(status_code=404, detail="session not found")
        rows = await lrepo.list_for_session(session_id, limit=limit)
    else:
        rows = await lrepo.list_recent(limit=limit)
    return [
        LatencyMetricOut(
            id=str(r.id),
            session_id=str(r.session_id),
            stage=r.stage,
            ms=float(r.ms),
            meta=r.meta,
            created_at=r.created_at.isoformat(),
        )
        for r in rows
    ]
