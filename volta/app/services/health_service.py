from __future__ import annotations

import asyncio
import logging
from urllib.parse import urlparse

import asyncpg
import httpx

from app.config import Settings
from app.models.schemas import (
    ComponentHealth,
    ComponentState,
    HealthResponse,
    OverallHealthStatus,
)

logger = logging.getLogger(__name__)


async def _check_postgres(url: str, timeout_s: float) -> ComponentHealth:
    try:
        conn = await asyncio.wait_for(asyncpg.connect(url), timeout=timeout_s)
        await conn.close()
        return ComponentHealth(state=ComponentState.up)
    except Exception as e:
        logger.warning("postgres check failed: %s", e)
        return ComponentHealth(state=ComponentState.down, detail=str(e))


async def _check_tcp_host(host: str, port: int, timeout_s: float) -> bool:
    try:
        _reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port),
            timeout=timeout_s,
        )
        writer.close()
        await writer.wait_closed()
        return True
    except Exception:
        return False


async def _check_qdrant(base_url: str, timeout_s: float) -> ComponentHealth:
    u = urlparse(base_url)
    host, port = u.hostname, u.port or 6333
    if not host:
        return ComponentHealth(state=ComponentState.down, detail="invalid qdrant url")
    try:
        async with httpx.AsyncClient(timeout=timeout_s) as client:
            for path in ("/health", "/healthz"):
                try:
                    r = await client.get(f"{base_url.rstrip('/')}{path}")
                    if r.status_code < 500:
                        return ComponentHealth(state=ComponentState.up)
                except httpx.RequestError:
                    continue
    except Exception as e:
        logger.debug("qdrant http healthz failed, trying tcp: %s", e)
    ok = await _check_tcp_host(host, port, timeout_s)
    if ok:
        return ComponentHealth(state=ComponentState.up)
    return ComponentHealth(state=ComponentState.down, detail="qdrant unreachable")


async def _check_http_service(name: str, base_url: str | None, timeout_s: float) -> ComponentHealth:
    if not base_url:
        return ComponentHealth(
            state=ComponentState.not_configured,
            detail=f"{name} url not set",
        )
    url = base_url.rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=timeout_s) as client:
            for path in ("/health", "/healthz", "/v1/health", ""):
                try:
                    r = await client.get(f"{url}{path}" if path else url)
                    if r.status_code < 500:
                        return ComponentHealth(state=ComponentState.up)
                except httpx.RequestError:
                    continue
    except Exception as e:
        logger.debug("%s health probe failed: %s", name, e)
    u = urlparse(base_url)
    if u.hostname:
        port = u.port or (443 if u.scheme == "https" else 80)
        if await _check_tcp_host(u.hostname, port, timeout_s):
            return ComponentHealth(
                state=ComponentState.down,
                detail="tcp open but HTTP health not confirmed",
            )
    return ComponentHealth(state=ComponentState.down, detail="service unreachable")


def _path_status(
    configured: bool,
    up: bool,
) -> OverallHealthStatus:
    if not configured:
        return OverallHealthStatus.degraded
    return OverallHealthStatus.healthy if up else OverallHealthStatus.degraded


async def compute_health(settings: Settings) -> HealthResponse:
    """
    Dependency rules (`architecture.md` §15.2, `requirements.md` §10.2):
    - Overall **unavailable** if configured PostgreSQL or Qdrant is down.
    - **Degraded** when optional paths (voice/knowledge/review) have configured-but-down workers,
      or persistence is incomplete (not_configured).
    """
    t = settings.health_check_timeout_s
    components: dict[str, ComponentHealth] = {}

    if settings.database_url:
        components["postgresql"] = await _check_postgres(settings.database_url, t)
    else:
        components["postgresql"] = ComponentHealth(
            state=ComponentState.not_configured,
            detail="DATABASE_URL not set",
        )

    if settings.qdrant_url:
        components["qdrant"] = await _check_qdrant(settings.qdrant_url, t)
    else:
        components["qdrant"] = ComponentHealth(
            state=ComponentState.not_configured,
            detail="QDRANT_URL not set",
        )

    components["stt"] = await _check_http_service("stt", settings.stt_service_url, t)
    components["tts"] = await _check_http_service("tts", settings.tts_service_url, t)
    components["llm"] = await _check_http_service("llm", settings.llm_service_url, t)
    components["embedder"] = await _check_http_service(
        "embedder", settings.embedder_service_url, t
    )
    components["reranker"] = await _check_http_service(
        "reranker", settings.reranker_service_url, t
    )
    components["rules_engine"] = await _check_http_service(
        "rules_engine", settings.rules_engine_url, t
    )
    components["review_engine"] = await _check_http_service(
        "review_engine", settings.review_engine_url, t
    )

    pg = components["postgresql"]
    qd = components["qdrant"]
    persistence_unavailable = (
        settings.database_url is not None and pg.state is ComponentState.down
    ) or (settings.qdrant_url is not None and qd.state is ComponentState.down)

    persistence_incomplete = (
        pg.state is ComponentState.not_configured or qd.state is ComponentState.not_configured
    )

    if persistence_unavailable:
        persistence_path = OverallHealthStatus.unavailable
    elif persistence_incomplete:
        persistence_path = OverallHealthStatus.degraded
    else:
        persistence_path = OverallHealthStatus.healthy

    def _worker_degraded(c: ComponentHealth) -> bool:
        return c.state is ComponentState.down

    voice_degraded = _worker_degraded(components["stt"]) or _worker_degraded(components["tts"])
    knowledge_degraded = _worker_degraded(components["embedder"]) or _worker_degraded(
        components["reranker"]
    )
    review_degraded = _worker_degraded(components["rules_engine"]) or _worker_degraded(
        components["review_engine"]
    )

    voice_path = OverallHealthStatus.degraded if voice_degraded else OverallHealthStatus.healthy
    knowledge_path = (
        OverallHealthStatus.degraded if knowledge_degraded else OverallHealthStatus.healthy
    )
    review_path = OverallHealthStatus.degraded if review_degraded else OverallHealthStatus.healthy

    paths = {
        "persistence": persistence_path,
        "voice": voice_path,
        "knowledge": knowledge_path,
        "review": review_path,
    }

    if persistence_path is OverallHealthStatus.unavailable:
        overall = OverallHealthStatus.unavailable
    elif (
        persistence_path is OverallHealthStatus.degraded
        or voice_path is OverallHealthStatus.degraded
        or knowledge_path is OverallHealthStatus.degraded
        or review_path is OverallHealthStatus.degraded
    ):
        overall = OverallHealthStatus.degraded
    else:
        overall = OverallHealthStatus.healthy

    return HealthResponse(status=overall, components=components, paths=paths)
