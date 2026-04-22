from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class OverallHealthStatus(str, Enum):
    healthy = "healthy"
    degraded = "degraded"
    unavailable = "unavailable"


class ComponentState(str, Enum):
    up = "up"
    down = "down"
    not_configured = "not_configured"


class ComponentHealth(BaseModel):
    state: ComponentState
    detail: str | None = None


class HealthResponse(BaseModel):
    status: OverallHealthStatus
    components: dict[str, ComponentHealth]
    paths: dict[str, OverallHealthStatus] = Field(
        default_factory=lambda: {
            "persistence": OverallHealthStatus.healthy,
            "voice": OverallHealthStatus.healthy,
            "knowledge": OverallHealthStatus.healthy,
            "review": OverallHealthStatus.healthy,
        }
    )
    startup_order: list[str] = Field(
        default_factory=lambda: [
            "postgresql",
            "qdrant",
            "embedder",
            "reranker",
            "stt",
            "tts",
            "llm",
            "backend_api",
            "frontend",
        ]
    )


ResponsePolicy = Literal["chat_first", "rag_first", "grounded_only"]


class AppConfigBody(BaseModel):
    """Mutable UI-oriented settings (`requirements.md` control plane)."""

    model_config = {"extra": "forbid"}

    version: str = "0.1.0"
    features: dict[str, bool] = Field(
        default_factory=lambda: {
            "conversation_mode": True,
            "room_mode": False,
            "knowledge_mode": False,
            "silent_review": False,
        }
    )
    wake_phrase: str | None = None
    speech_style: str | None = Field(default=None, description="concise | normal | detailed")
    response_policy: ResponsePolicy = "chat_first"
    silence_threshold_ms: int = Field(default=500, ge=50, le=30_000)
    stt_chunk_ms: int = Field(default=120, ge=20, le=5000)
    auto_suggestions: bool = True
    mic_device_id: str | None = None
    speaker_device_id: str | None = None
    thresholds: dict[str, float] = Field(
        default_factory=lambda: {"vad_aggressiveness": 0.5, "barge_in_sensitivity": 0.5}
    )


class AppConfigResponse(BaseModel):
    body: AppConfigBody
    storage: str = Field(description="postgres or local_file")
    updated_at: str | None = None


class AppConfigPatchRequest(BaseModel):
    """Partial update; omitted keys unchanged."""

    model_config = {"extra": "forbid"}

    features: dict[str, bool] | None = None
    wake_phrase: str | None = None
    speech_style: str | None = None
    response_policy: ResponsePolicy | None = None
    silence_threshold_ms: int | None = Field(default=None, ge=50, le=30_000)
    stt_chunk_ms: int | None = Field(default=None, ge=20, le=5000)
    auto_suggestions: bool | None = None
    mic_device_id: str | None = None
    speaker_device_id: str | None = None
    thresholds: dict[str, float] | None = None


class MetricsSummaryResponse(BaseModel):
    counters: dict[str, int] = Field(default_factory=dict)
    health_status: OverallHealthStatus | None = None
    degraded_components: list[str] = Field(default_factory=list)


class MetricsLatencyResponse(BaseModel):
    """Stage -> recent samples (ms) from in-memory registry."""

    stages: dict[str, list[float]] = Field(default_factory=dict)
    note: str = "in-memory samples; use /metrics/latency/persisted for DB-backed rows"


class LatencyMetricOut(BaseModel):
    id: str
    session_id: str
    stage: str
    ms: float
    meta: dict[str, Any] | None = None
    created_at: str
