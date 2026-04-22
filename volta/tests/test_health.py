import pytest
from fastapi.testclient import TestClient

from app.config import clear_settings_cache
from app.main import create_app
from app.models.schemas import OverallHealthStatus


def test_health_degraded_when_persistence_not_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("QDRANT_URL", raising=False)
    monkeypatch.delenv("STT_SERVICE_URL", raising=False)
    monkeypatch.delenv("TTS_SERVICE_URL", raising=False)
    monkeypatch.delenv("LLM_SERVICE_URL", raising=False)
    monkeypatch.delenv("EMBEDDER_SERVICE_URL", raising=False)
    monkeypatch.delenv("RERANKER_SERVICE_URL", raising=False)
    monkeypatch.delenv("RULES_ENGINE_URL", raising=False)
    monkeypatch.delenv("REVIEW_ENGINE_URL", raising=False)
    clear_settings_cache()

    with TestClient(create_app()) as client:
        r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == OverallHealthStatus.degraded.value
    assert body["paths"]["persistence"] == OverallHealthStatus.degraded.value
    assert body["components"]["postgresql"]["state"] == "not_configured"


def test_health_unavailable_when_postgres_configured_but_unreachable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://127.0.0.1:59999/nope")
    monkeypatch.delenv("QDRANT_URL", raising=False)
    monkeypatch.delenv("STT_SERVICE_URL", raising=False)
    clear_settings_cache()

    with TestClient(create_app()) as client:
        r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == OverallHealthStatus.unavailable.value


def test_metrics_summary_contains_counters(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("QDRANT_URL", raising=False)
    clear_settings_cache()

    with TestClient(create_app()) as client:
        client.get("/api/v1/health")
        r = client.get("/api/v1/metrics/summary")
    assert r.status_code == 200
    data = r.json()
    assert "counters" in data
    assert data["counters"].get("health_checks", 0) >= 1
