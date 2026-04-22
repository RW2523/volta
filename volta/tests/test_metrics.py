import pytest
from fastapi.testclient import TestClient

from app.config import clear_settings_cache
from app.main import create_app


def test_metrics_latency_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("QDRANT_URL", raising=False)
    clear_settings_cache()

    with TestClient(create_app()) as client:
        r = client.get("/api/v1/metrics/latency")
    assert r.status_code == 200
    assert r.json()["stages"] == {}
