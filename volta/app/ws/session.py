from __future__ import annotations

import logging
import uuid
from typing import Any

from fastapi import WebSocket
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.orchestrator import SessionOrchestrator
from app.core.state import SessionFlags
from app.core.transcript_hooks import TranscriptHooks
from app.routing.types import RoutingContext
from app.services.rag.grounding_types import KnowledgeGroundingPort
from app.services.audio.ws_pcm_gateway import WsPcmGateway
from app.services.llm.trt_scaffold import TensorRtLlmScaffold
from app.services.stt.streaming import NemotronSttStub
from app.services.stubs import EngineCallLog
from app.services.tts.kokoro_scaffold import KokoroTtsScaffold
from app.services.tts.kyutai_scaffold import KyutaiTtsScaffold
from app.services.tts.tiered_tts import TieredTtsEngine
from app.services.vad.controller import SileroVadStub
from app.ws.constants import MAX_MIC_FRAME_BYTES, SAMPLE_RATE_HZ
from app.ws.notifier import WsOrchestratorNotifier
from app.ws.schemas import (
    ClientControlMessage,
    ClientMessageHandRaiseApprove,
    ClientMessageHandRaiseReject,
    ClientMessageHandRaiseRequest,
    ClientMessageInterrupt,
    ClientMessageManualVerify,
    ClientMessageModeSwitch,
    ClientMessageMute,
    ClientMessageRoomManualSpeak,
    ClientMessageStart,
    ClientMessageStop,
    ClientMessageSuggestionSpeakApprove,
    ClientMessageUnmute,
    ServerEventError,
    ServerEventInterrupted,
    ServerEventLatencyReport,
    server_event_json,
)

logger = logging.getLogger(__name__)


class WsAudioSession:
    """WebSocket session wired to the session orchestrator (Phase 4 control spine)."""

    def __init__(
        self,
        websocket: WebSocket,
        session_id: str,
        *,
        transcript_hooks: TranscriptHooks | None = None,
        knowledge_grounding: KnowledgeGroundingPort | None = None,
        room_intel_factory: async_sessionmaker[AsyncSession] | None = None,
        room_session_id: uuid.UUID | None = None,
    ) -> None:
        self._ws = websocket
        self._session_id = session_id
        self._hooks = transcript_hooks
        self._log = EngineCallLog()
        self._llm = TensorRtLlmScaffold(self._log)
        self._tts = TieredTtsEngine(KyutaiTtsScaffold(self._log), KokoroTtsScaffold(self._log))

        async def _send_pcm(data: bytes) -> None:
            await self._ws.send_bytes(data)

        self._audio = WsPcmGateway(_send_pcm)
        self._vad = SileroVadStub()
        self._stt = NemotronSttStub()

        async def _emit(ev: Any) -> None:
            await self._send_json_event(ev)

        self._orch = SessionOrchestrator(
            session_id,
            vad=self._vad,
            stt=self._stt,
            tts=self._tts,
            llm=self._llm,
            audio=self._audio,
            notifier=WsOrchestratorNotifier(session_id, _emit),
            transcript_hooks=transcript_hooks,
            knowledge_grounding=knowledge_grounding,
            room_intel_factory=room_intel_factory,
            room_session_id=room_session_id,
        )
        self._mic_frames = 0
        self._last_latency_frame = 0

    @property
    def engine_call_log(self) -> EngineCallLog:
        """Test hook: verify interruption cascade ordering."""
        return self._log

    @property
    def orchestrator(self) -> SessionOrchestrator:
        return self._orch

    async def _send_json_event(self, event: Any) -> None:
        await self._ws.send_text(server_event_json(event))

    async def send_state(self) -> None:
        await self._orch.emit_state()

    async def on_start(self, msg: ClientMessageStart) -> None:
        sid = msg.session_id or self._session_id
        self._session_id = sid
        flags = SessionFlags(
            silent_review_enabled=msg.silent_review_enabled,
            room_mode_enabled=msg.room_mode_enabled,
            speech_output_allowed=msg.speech_output_allowed,
            manual_verify_active=msg.manual_verify_active,
            rules_enabled=msg.rules_enabled,
        )
        self._orch.replace_routing_context(RoutingContext.from_wake_phrase(msg.wake_phrase))
        await self._orch.apply_client_start(flags)

    async def on_priority_control(self, msg: ClientMessageStop | ClientMessageInterrupt) -> None:
        name = "stop" if isinstance(msg, ClientMessageStop) else "interrupt"
        await self._send_json_event(
            ServerEventInterrupted(
                type="interrupted",
                reason=name,
            )
        )
        await self._orch.ingest_control(name, {})

    async def on_mute(self, _msg: ClientMessageMute) -> None:
        await self._orch.ingest_control("mute", {})

    async def on_unmute(self, _msg: ClientMessageUnmute) -> None:
        await self._orch.ingest_control("unmute", {})

    async def on_pcm_frame(self, data: memoryview | bytes) -> None:
        if len(data) > MAX_MIC_FRAME_BYTES:
            await self._send_json_event(
                ServerEventError(
                    type="error",
                    code="frame_too_large",
                    message=f"PCM frame exceeds {MAX_MIC_FRAME_BYTES} bytes",
                )
            )
            return
        await self._orch.feed_pcm(bytes(data))
        self._mic_frames += 1
        if self._mic_frames - self._last_latency_frame >= 50:
            self._last_latency_frame = self._mic_frames
            meta = {
                "frames": self._mic_frames,
                "sample_rate_hz": SAMPLE_RATE_HZ,
            }
            await self._send_json_event(
                ServerEventLatencyReport(
                    type="latency_report",
                    stage="mic_ingest",
                    ms=0.0,
                    meta=meta,
                )
            )
            if self._hooks is not None:
                await self._hooks.on_latency("mic_ingest", 0.0, meta)

    async def not_implemented(self, kind: str) -> None:
        await self._send_json_event(
            ServerEventError(
                type="error",
                code="not_implemented",
                message=f"{kind} is not implemented in this phase",
            )
        )

    async def on_mode_switch(self, msg: ClientMessageModeSwitch) -> None:
        # include explicit False for flags like `source_preview_open` (exclude_none would drop them).
        payload = msg.model_dump(exclude={"type"}, exclude_none=False)
        await self._orch.ingest_control("mode_switch", payload)

    async def on_manual_verify(self) -> None:
        await self.not_implemented("manual_verify")

    async def on_hand_raise_approve(self) -> None:
        await self._orch.ingest_control("hand_raise_approve", {})

    async def on_hand_raise_reject(self) -> None:
        await self._orch.ingest_control("hand_raise_reject", {})

    async def on_hand_raise_request(self) -> None:
        await self._orch.ingest_control("hand_raise_request", {})

    async def on_room_manual_speak(self, msg: ClientMessageRoomManualSpeak) -> None:
        await self._orch.ingest_control("room_manual_speak", {"text": msg.text})

    async def on_suggestion_speak_approve(self, msg: ClientMessageSuggestionSpeakApprove) -> None:
        await self._orch.ingest_control("suggestion_speak_approve", {"suggestion_id": msg.suggestion_id})

    async def dispatch_control(self, msg: ClientControlMessage) -> None:
        if isinstance(msg, ClientMessageStart):
            await self.on_start(msg)
        elif isinstance(msg, (ClientMessageStop, ClientMessageInterrupt)):
            await self.on_priority_control(msg)
        elif isinstance(msg, ClientMessageMute):
            await self.on_mute(msg)
        elif isinstance(msg, ClientMessageUnmute):
            await self.on_unmute(msg)
        elif isinstance(msg, ClientMessageModeSwitch):
            await self.on_mode_switch(msg)
        elif isinstance(msg, ClientMessageManualVerify):
            await self.on_manual_verify()
        elif isinstance(msg, ClientMessageHandRaiseApprove):
            await self.on_hand_raise_approve()
        elif isinstance(msg, ClientMessageHandRaiseReject):
            await self.on_hand_raise_reject()
        elif isinstance(msg, ClientMessageHandRaiseRequest):
            await self.on_hand_raise_request()
        elif isinstance(msg, ClientMessageRoomManualSpeak):
            await self.on_room_manual_speak(msg)
        elif isinstance(msg, ClientMessageSuggestionSpeakApprove):
            await self.on_suggestion_speak_approve(msg)
        else:
            await self._send_json_event(
                ServerEventError(type="error", code="unknown_control", message="unhandled control")
            )
