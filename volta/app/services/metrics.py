from __future__ import annotations

import asyncio
from collections import defaultdict, deque
from typing import DefaultDict

from app.models.schemas import OverallHealthStatus


class MetricsRegistry:
    """
    In-process metrics skeleton. Replace with `latency_metrics` persistence later
    (`architecture.md` §11.1, §16).
    """

    def __init__(self, max_samples: int = 500) -> None:
        self._lock = asyncio.Lock()
        self._counters: dict[str, int] = defaultdict(int)
        self._latencies: DefaultDict[str, deque[float]] = defaultdict(
            lambda: deque(maxlen=max_samples)
        )
        self._last_health: OverallHealthStatus | None = None
        self._last_degraded: list[str] = []

    async def increment(self, name: str, delta: int = 1) -> None:
        async with self._lock:
            self._counters[name] += delta

    async def record_latency_ms(self, stage: str, value_ms: float) -> None:
        async with self._lock:
            self._latencies[stage].append(value_ms)

    async def set_health_snapshot(
        self,
        status: OverallHealthStatus,
        degraded_components: list[str],
    ) -> None:
        async with self._lock:
            self._last_health = status
            self._last_degraded = list(degraded_components)

    async def summary(self) -> tuple[dict[str, int], OverallHealthStatus | None, list[str]]:
        async with self._lock:
            return dict(self._counters), self._last_health, list(self._last_degraded)

    async def latency_stages(self) -> dict[str, list[float]]:
        async with self._lock:
            return {k: list(v) for k, v in self._latencies.items()}


_registry: MetricsRegistry | None = None


def get_metrics_registry() -> MetricsRegistry:
    global _registry
    if _registry is None:
        _registry = MetricsRegistry()
    return _registry


def reset_metrics_registry() -> None:
    global _registry
    _registry = None
