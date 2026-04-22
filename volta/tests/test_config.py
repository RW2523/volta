import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import clear_settings_cache
from app.main import create_app


def test_config_get_patch_roundtrip_file_backend(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cfg_path = tmp_path / "app_config.json"
    monkeypatch.setenv("APP_CONFIG_LOCAL_PATH", str(cfg_path))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("QDRANT_URL", raising=False)
    clear_settings_cache()

    with TestClient(create_app()) as client:
        g = client.get("/api/v1/config")
        assert g.status_code == 200
        assert g.json()["storage"] == "local_file"

        p = client.patch(
            "/api/v1/config",
            json={"features": {"room_mode": True}, "wake_phrase": "volta"},
        )
        assert p.status_code == 200
        body = p.json()["body"]
        assert body["features"]["room_mode"] is True
        assert body["wake_phrase"] == "volta"

    raw = json.loads(cfg_path.read_text(encoding="utf-8"))
    assert raw["body"]["wake_phrase"] == "volta"


def test_config_patch_rejects_unknown_keys(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("APP_CONFIG_LOCAL_PATH", str(tmp_path / "c.json"))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("QDRANT_URL", raising=False)
    clear_settings_cache()

    with TestClient(create_app()) as client:
        r = client.patch("/api/v1/config", json={"unknown": True})
    assert r.status_code == 422
