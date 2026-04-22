"""
WebSocket `/ws/audio` JSON contracts (`architecture.md` §10.2).

Binary frames: int16 little-endian mono PCM at SAMPLE_RATE_HZ (see `app.ws.constants`).
"""

from __future__ import annotations

from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Discriminator, Field, TypeAdapter

# --- Client → server (control JSON) ---


class ClientMessageStart(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: Literal["start"] = "start"
    session_id: str | None = None
    silent_review_enabled: bool = False
    room_mode_enabled: bool = False
    speech_output_allowed: bool = True
    manual_verify_active: bool = False
    rules_enabled: bool = False
    wake_phrase: str | None = None


class ClientMessageStop(BaseModel):
    type: Literal["stop"] = "stop"


class ClientMessageInterrupt(BaseModel):
    type: Literal["interrupt"] = "interrupt"


class ClientMessageMute(BaseModel):
    type: Literal["mute"] = "mute"


class ClientMessageUnmute(BaseModel):
    type: Literal["unmute"] = "unmute"


class ClientMessageModeSwitch(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: Literal["mode_switch"] = "mode_switch"
    target_mode: str | None = None


class ClientMessageManualVerify(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: Literal["manual_verify"] = "manual_verify"


class ClientMessageHandRaiseApprove(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: Literal["hand_raise_approve"] = "hand_raise_approve"


class ClientMessageHandRaiseReject(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: Literal["hand_raise_reject"] = "hand_raise_reject"


class ClientMessageHandRaiseRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: Literal["hand_raise_request"] = "hand_raise_request"


class ClientMessageRoomManualSpeak(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: Literal["room_manual_speak"] = "room_manual_speak"
    text: str = ""


class ClientMessageSuggestionSpeakApprove(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: Literal["suggestion_speak_approve"] = "suggestion_speak_approve"
    suggestion_id: str


ClientControlMessage = Annotated[
    Union[
        ClientMessageStart,
        ClientMessageStop,
        ClientMessageInterrupt,
        ClientMessageMute,
        ClientMessageUnmute,
        ClientMessageModeSwitch,
        ClientMessageManualVerify,
        ClientMessageHandRaiseApprove,
        ClientMessageHandRaiseReject,
        ClientMessageHandRaiseRequest,
        ClientMessageRoomManualSpeak,
        ClientMessageSuggestionSpeakApprove,
    ],
    Discriminator("type"),
]

_client_adapter: TypeAdapter[ClientControlMessage] = TypeAdapter(ClientControlMessage)


def parse_client_control_message(data: dict[str, Any]) -> ClientControlMessage:
    return _client_adapter.validate_python(data)


# --- Server → client (JSON text events) ---


class ServerEventStateChange(BaseModel):
    type: Literal["state_change"] = "state_change"
    primary: str | None = None
    muted: bool | None = None
    speech_output_allowed: bool | None = None
    session_id: str | None = None
    flags: dict[str, Any] | None = None
    hand_raise_pending: bool | None = None
    room_speech_armed: bool | None = None


class ServerEventTranscriptPartial(BaseModel):
    type: Literal["transcript_partial"] = "transcript_partial"
    text: str
    segment_id: str | None = None
    is_final: bool = False


class ServerEventTranscriptFinal(BaseModel):
    type: Literal["transcript_final"] = "transcript_final"
    text: str
    turn_id: str | None = None
    role: Literal["user", "assistant"] = "user"
    confidence: float | None = None
    timing: dict[str, Any] | None = None


class ServerEventResponseStart(BaseModel):
    type: Literal["response_start"] = "response_start"
    response_id: str | None = None


class ServerEventResponseText(BaseModel):
    type: Literal["response_text"] = "response_text"
    text: str
    response_id: str | None = None


class ServerEventResponseCitations(BaseModel):
    type: Literal["response_citations"] = "response_citations"
    citations: list[dict[str, Any]] = Field(default_factory=list)
    response_id: str | None = None
    evidence_class: str | None = None
    evidence_decision: dict[str, Any] | None = None


class ServerEventResponseUiDetail(BaseModel):
    """Long-form / evidence text for the UI only (not read aloud by default TTS)."""

    type: Literal["response_ui_detail"] = "response_ui_detail"
    text: str
    response_id: str | None = None


class ServerEventResponseComplete(BaseModel):
    type: Literal["response_complete"] = "response_complete"
    response_id: str | None = None


class ServerEventInterrupted(BaseModel):
    type: Literal["interrupted"] = "interrupted"
    reason: str | None = None


class ServerEventSuggestion(BaseModel):
    type: Literal["suggestion"] = "suggestion"
    payload: dict[str, Any] = Field(default_factory=dict)


class ServerEventCorrectionCard(BaseModel):
    type: Literal["correction_card"] = "correction_card"
    payload: dict[str, Any] = Field(default_factory=dict)


class ServerEventSourcePreviewReady(BaseModel):
    type: Literal["source_preview_ready"] = "source_preview_ready"
    document_id: str | None = None
    chunk_index: int | None = None


class ServerEventLatencyReport(BaseModel):
    type: Literal["latency_report"] = "latency_report"
    stage: str
    ms: float
    meta: dict[str, Any] = Field(default_factory=dict)


class ServerEventError(BaseModel):
    type: Literal["error"] = "error"
    code: str | None = None
    message: str


class ServerEventRoomUpdate(BaseModel):
    """Rolling room intel / hand-raise signals (`requirements.md` §5.5)."""

    type: Literal["room_update"] = "room_update"
    session_id: str | None = None
    kind: str | None = None
    payload: dict[str, Any] | None = None


ServerJsonEvent = Annotated[
    Union[
        ServerEventStateChange,
        ServerEventTranscriptPartial,
        ServerEventTranscriptFinal,
        ServerEventResponseStart,
        ServerEventResponseText,
        ServerEventResponseCitations,
        ServerEventResponseUiDetail,
        ServerEventResponseComplete,
        ServerEventInterrupted,
        ServerEventSuggestion,
        ServerEventCorrectionCard,
        ServerEventSourcePreviewReady,
        ServerEventLatencyReport,
        ServerEventRoomUpdate,
        ServerEventError,
    ],
    Discriminator("type"),
]


_server_event_adapter: TypeAdapter[ServerJsonEvent] = TypeAdapter(ServerJsonEvent)


def server_event_json(event: ServerJsonEvent) -> str:
    return event.model_dump_json(exclude_none=True)


def parse_server_event(data: dict[str, Any]) -> ServerJsonEvent:
    """Round-trip helper for tests and future gateway normalization."""
    return _server_event_adapter.validate_python(data)
