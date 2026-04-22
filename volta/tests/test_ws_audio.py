import pytest
from fastapi.testclient import TestClient

from app.config import clear_settings_cache
from app.main import create_app


@pytest.fixture()
def ws_client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("QDRANT_URL", raising=False)
    clear_settings_cache()
    return TestClient(create_app())


def test_ws_audio_initial_state(ws_client: TestClient) -> None:
    with ws_client.websocket_connect("/ws/audio?session_id=t1") as ws:
        first = ws.receive_json()
        assert first["type"] == "state_change"
        assert first.get("session_id") == "t1"
        assert first.get("primary") == "IDLE"


def test_ws_audio_start_then_listen(ws_client: TestClient) -> None:
    with ws_client.websocket_connect("/ws/audio") as ws:
        ws.receive_json()
        ws.send_json({"type": "start", "speech_output_allowed": True})
        msg = ws.receive_json()
        assert msg["type"] == "state_change"
        assert msg.get("primary") == "LISTENING"


def test_ws_audio_interrupt_priority(ws_client: TestClient) -> None:
    with ws_client.websocket_connect("/ws/audio") as ws:
        ws.receive_json()
        ws.send_json({"type": "start"})
        ws.receive_json()
        ws.send_json({"type": "interrupt"})
        a = ws.receive_json()
        assert a["type"] == "interrupted"
        # Cascade emits extra `state_change` only when SPEAKING/GENERATING/PROCESSING was active.


def test_ws_audio_binary_mic_ingest_reports_latency(ws_client: TestClient) -> None:
    frame = b"\x00\x00" * 256  # 512 bytes PCM
    with ws_client.websocket_connect("/ws/audio") as ws:
        ws.receive_json()
        ws.send_json({"type": "start"})
        ws.receive_json()
        for _ in range(50):
            ws.send_bytes(frame)
        last = ws.receive_json()
        assert last["type"] == "latency_report"
        assert last["stage"] == "mic_ingest"
