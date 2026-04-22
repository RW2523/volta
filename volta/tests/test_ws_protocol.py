import json
import uuid

import pytest
from pydantic import ValidationError

from app.ws.schemas import (
    ClientMessageRoomManualSpeak,
    ClientMessageStart,
    ClientMessageStop,
    ClientMessageSuggestionSpeakApprove,
    ServerEventInterrupted,
    ServerEventLatencyReport,
    ServerEventResponseUiDetail,
    ServerEventRoomUpdate,
    ServerEventStateChange,
    parse_client_control_message,
    parse_server_event,
    server_event_json,
)


def test_parse_client_start_flat_fields() -> None:
    msg = parse_client_control_message(
        {
            "type": "start",
            "session_id": "abc",
            "room_mode_enabled": True,
            "speech_output_allowed": False,
        }
    )
    assert isinstance(msg, ClientMessageStart)
    assert msg.session_id == "abc"
    assert msg.room_mode_enabled is True
    assert msg.speech_output_allowed is False


def test_parse_client_stop() -> None:
    msg = parse_client_control_message({"type": "stop"})
    assert isinstance(msg, ClientMessageStop)


def test_parse_client_room_manual_speak() -> None:
    msg = parse_client_control_message({"type": "room_manual_speak", "text": "go ahead"})
    assert isinstance(msg, ClientMessageRoomManualSpeak)
    assert msg.text == "go ahead"


def test_parse_client_suggestion_speak_approve() -> None:
    msg = parse_client_control_message({"type": "suggestion_speak_approve", "suggestion_id": str(uuid.uuid4())})
    assert isinstance(msg, ClientMessageSuggestionSpeakApprove)


def test_parse_client_invalid_type() -> None:
    with pytest.raises(ValidationError):
        parse_client_control_message({"type": "nope"})


def test_server_event_roundtrip() -> None:
    ev = ServerEventStateChange(
        type="state_change",
        primary="LISTENING",
        muted=False,
        session_id="s1",
    )
    raw = server_event_json(ev)
    back = parse_server_event(json.loads(raw))
    assert isinstance(back, ServerEventStateChange)
    assert back.primary == "LISTENING"


def test_server_latency_report_json() -> None:
    ev = ServerEventLatencyReport(type="latency_report", stage="mic_ingest", ms=1.5, meta={"f": 1})
    d = json.loads(server_event_json(ev))
    assert d["type"] == "latency_report"
    assert d["stage"] == "mic_ingest"


def test_server_interrupted() -> None:
    ev = ServerEventInterrupted(type="interrupted", reason="interrupt")
    assert "interrupted" in server_event_json(ev)


def test_server_response_citations_with_evidence_roundtrip() -> None:
    from app.ws.schemas import ServerEventResponseCitations

    ev = ServerEventResponseCitations(
        type="response_citations",
        citations=[{"document_name": "A.pdf", "chunk_index": 0}],
        response_id="r1",
        evidence_class="partial",
        evidence_decision={"class": "partial", "top_score": 0.6},
    )
    raw = server_event_json(ev)
    back = parse_server_event(json.loads(raw))
    assert isinstance(back, ServerEventResponseCitations)
    assert back.evidence_class == "partial"
    assert back.citations[0]["document_name"] == "A.pdf"


def test_server_response_ui_detail_roundtrip() -> None:
    ev = ServerEventResponseUiDetail(
        type="response_ui_detail",
        text="Long evidence for the transcript pane only.",
        response_id="rid-1",
    )
    raw = server_event_json(ev)
    back = parse_server_event(json.loads(raw))
    assert isinstance(back, ServerEventResponseUiDetail)
    assert back.text == ev.text
    assert back.response_id == "rid-1"


def test_server_room_update_roundtrip() -> None:
    ev = ServerEventRoomUpdate(
        type="room_update",
        session_id="s1",
        kind="room_intel",
        payload={"suggestions": [{"id": "x", "category": "fact_check"}]},
    )
    raw = server_event_json(ev)
    back = parse_server_event(json.loads(raw))
    assert isinstance(back, ServerEventRoomUpdate)
    assert back.kind == "room_intel"
    assert back.payload is not None
