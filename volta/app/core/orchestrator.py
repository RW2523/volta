"""
Session orchestrator — central control plane (`architecture.md` §6.6, §7.2, §8).
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from dataclasses import fields
from collections import deque
from contextlib import suppress
from typing import Any, cast

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.event_bus import EventBus
from app.core.notifier import OrchestratorNotifier
from app.core.transcript_hooks import TranscriptHooks
from app.core.priority import EventPriority, classify_event
from app.core.state import PrimaryState, SessionFlags, SessionRuntime
from app.policy.output import ConversationOutputPolicy
from app.routing.deterministic import _norm, _permission_hit, _wake_hit
from app.routing.pipeline import QueryRouter
from app.routing.types import FinalRoute, RouteDecision, RoutingContext
from app.services.llm.protocol import LLMStreamingPort
from app.services.ports import AudioOutputPort
from app.services.rag.grounding_types import GroundingContext, KnowledgeGroundingPort
from app.services.stt.streaming import STTStreamingPort, SttFinal, SttPartial
from app.services.text.clause_buffer import ClauseBuffer
from app.services.tts.protocol import TTSSynthesisPort
from app.services.vad.controller import VadControllerPort, VadEvent

logger = logging.getLogger(__name__)


class SessionOrchestrator:
    """
    Coordinates VAD/STT signals, engine ports, and priority queues.
    Internal pipeline events (VAD/STT) bypass P2/P3 queues; control ingress uses priorities.
    """

    def __init__(
        self,
        session_id: str,
        *,
        vad: VadControllerPort,
        stt: STTStreamingPort,
        tts: TTSSynthesisPort,
        llm: LLMStreamingPort,
        audio: AudioOutputPort,
        notifier: OrchestratorNotifier,
        bus: EventBus | None = None,
        transcript_hooks: TranscriptHooks | None = None,
        query_router: QueryRouter | None = None,
        routing_context: RoutingContext | None = None,
        knowledge_grounding: KnowledgeGroundingPort | None = None,
        room_intel_factory: async_sessionmaker[AsyncSession] | None = None,
        room_session_id: uuid.UUID | None = None,
    ) -> None:
        self.session_id = session_id
        self._vad = vad
        self._stt = stt
        self._tts = tts
        self._llm = llm
        self._audio = audio
        self._notifier = notifier
        self._transcript_hooks = transcript_hooks
        self._bus = bus or EventBus()
        self._rt = SessionRuntime()
        self._q2: deque[tuple[str, dict[str, Any]]] = deque()
        self._q3: deque[tuple[str, dict[str, Any]]] = deque()
        self._drain_lock = asyncio.Lock()
        self._in_speech = False
        self._last_user_utterance: str = ""
        self._routing_ctx = routing_context or RoutingContext()
        self._query_router = query_router or QueryRouter(llm_fallback=llm)  # type: ignore[arg-type]
        self._knowledge_grounding = knowledge_grounding
        self._generation_task: asyncio.Task[None] | None = None
        self._room_intel_factory = room_intel_factory
        self._room_session_uuid = room_session_id

    @property
    def runtime(self) -> SessionRuntime:
        return self._rt

    async def _notify(self) -> None:
        await self._notifier.on_runtime_changed(self._rt)

    async def emit_state(self) -> None:
        """Public hook for transports to push the current runtime snapshot."""
        await self._notify()

    def replace_routing_context(self, ctx: RoutingContext) -> None:
        """Refresh Tier-1 wake / permission hints (typically from client `start`)."""
        self._routing_ctx = ctx

    def _snapshot_output_policy(self, route: FinalRoute) -> None:
        pol = ConversationOutputPolicy.for_route(route, self._rt.flags)
        self._rt.retrieval_requested = pol.invoke_retrieval
        self._rt.output_policy = {
            "spoken_brevity": pol.spoken_brevity,
            "detail_channel": pol.detail_channel,
            "allow_spoken_response": pol.allow_spoken_response,
            "invoke_retrieval": pol.invoke_retrieval,
        }

    async def _bind_route_to_transcript(self, utterance: str, route: str) -> None:
        if self._transcript_hooks is None:
            return
        await self._transcript_hooks.on_user_turn_routed(utterance, route)

    async def _maybe_process_room_intel(self, text: str) -> None:
        if self._room_intel_factory is None or self._room_session_uuid is None:
            return
        t = (text or "").strip()
        if not t:
            return
        from app.repositories.room import process_room_utterance

        async def _emit(payload: dict[str, Any]) -> None:
            await self._notifier.on_room_update(payload)

        await process_room_utterance(
            self._room_intel_factory,
            self._room_session_uuid,
            t,
            emit=_emit,
        )

    async def _run_room_triggered_turn(self) -> None:
        text = (self._last_user_utterance or "").strip()
        if not text or self._rt.primary != PrimaryState.ROOM_PASSIVE:
            return
        self._rt.room_speech_armed = False
        self._rt.hand_raise_pending = False
        self._rt.primary = PrimaryState.ROOM_TRIGGERED
        await self._notify()
        self._rt.primary = PrimaryState.PROCESSING
        self._rt.turn_index += 1
        await self._notify()
        await self._bus.publish(
            "orchestrator",
            {"session_id": self.session_id, "event": "end_of_turn", "turn": self._rt.turn_index},
        )
        decision = await self._query_router.route(text, self._rt.flags, self._routing_ctx)
        await self._post_route_decision(text, decision)

    async def _post_route_decision(self, text: str, decision: RouteDecision) -> None:
        route = cast(FinalRoute, decision.route)
        await self._bind_route_to_transcript(text, decision.route)
        self._rt.last_route = decision.route
        self._rt.last_route_tier = decision.tier
        self._rt.last_llm_route_fallback = decision.llm_fallback_used

        if decision.direct_mode_switch is not None:
            for k, v in decision.direct_mode_switch.items():
                if hasattr(self._rt.flags, k):
                    setattr(self._rt.flags, k, v)
            await self._handle_p2("mode_switch", decision.direct_mode_switch)
            self._snapshot_output_policy(route)
            self._rt.primary = PrimaryState.LISTENING
            if self._rt.flags.room_mode_enabled:
                self._rt.primary = PrimaryState.ROOM_PASSIVE
            await self._notify()
            await self._bus.publish(
                "orchestrator",
                {
                    "session_id": self.session_id,
                    "event": "routing_complete",
                    "route": decision.route,
                    "tier": decision.tier,
                    "retrieval_requested": self._rt.retrieval_requested,
                    "llm_route_fallback": decision.llm_fallback_used,
                },
            )
            return

        if decision.apply_control is not None:
            name, pl = decision.apply_control
            self._snapshot_output_policy(route)
            await self.ingest_control(name, pl)
            if self._rt.primary == PrimaryState.PROCESSING:
                self._rt.primary = PrimaryState.LISTENING
                if self._rt.flags.room_mode_enabled:
                    self._rt.primary = PrimaryState.ROOM_PASSIVE
            await self._notify()
            await self._bus.publish(
                "orchestrator",
                {
                    "session_id": self.session_id,
                    "event": "routing_complete",
                    "route": decision.route,
                    "tier": decision.tier,
                    "retrieval_requested": self._rt.retrieval_requested,
                    "llm_route_fallback": decision.llm_fallback_used,
                },
            )
            return

        if decision.route == "room_control":
            self._snapshot_output_policy(route)
            self._rt.primary = PrimaryState.LISTENING
            if self._rt.flags.room_mode_enabled:
                self._rt.primary = PrimaryState.ROOM_PASSIVE
            await self._notify()
            await self._bus.publish(
                "orchestrator",
                {
                    "session_id": self.session_id,
                    "event": "room_signal",
                    "text": text,
                    "route": decision.route,
                    "tier": decision.tier,
                },
            )
            return

        self._snapshot_output_policy(route)
        await self._bus.publish(
            "orchestrator",
            {
                "session_id": self.session_id,
                "event": "routing_complete",
                "route": decision.route,
                "tier": decision.tier,
                "retrieval_requested": self._rt.retrieval_requested,
                "llm_route_fallback": decision.llm_fallback_used,
            },
        )
        await self.on_route_resolved(decision.route)

    async def wait_generation_finished(self) -> None:
        """Test hook: await the active LLM→TTS generation task if any."""
        if self._generation_task is None:
            return
        with suppress(asyncio.CancelledError):
            await self._generation_task

    async def _abort_generation_task(self) -> None:
        if self._generation_task is None or self._generation_task.done():
            self._generation_task = None
            return
        self._generation_task.cancel()
        with suppress(asyncio.CancelledError):
            await self._generation_task
        self._generation_task = None

    async def _run_generation(self, route: str | None) -> None:
        """Token stream → sentence handoff → TTS PCM → gateway (`architecture.md` §6.11–§6.12)."""
        response_id = str(uuid.uuid4())
        buf = ClauseBuffer()
        ui_bits: list[str] = []
        max_spoken_sentences = 3
        spoken_count = 0
        speech = self._speech_output_allowed()
        tts_started = False
        streamed_parts: list[str] = []
        grounding: GroundingContext | None = None
        if (route or "") == "knowledge" and self._rt.retrieval_requested:
            if self._knowledge_grounding is not None:
                grounding = await self._knowledge_grounding.build(
                    query=self._last_user_utterance, session_id=self.session_id
                )
            else:
                grounding = GroundingContext(
                    evidence_class="none",
                    citations=[],
                    evidence_decision={"class": "none", "reason": "grounding_unconfigured"},
                    evidence_used={"hits": 0},
                    context_text="",
                )
        try:
            await self._notifier.on_response_started(response_id)
            async for chunk in self._llm.stream_tokens(
                user_text=self._last_user_utterance, route=route, grounding=grounding
            ):
                streamed_parts.append(chunk)
                await self._notifier.on_response_text_delta(chunk, response_id)
                for sent in buf.push(chunk):
                    if not speech:
                        ui_bits.append(sent)
                        continue
                    if spoken_count >= max_spoken_sentences:
                        ui_bits.append(sent)
                        continue
                    async for pcm in self._tts.synthesize_utterance_pcm(sent):
                        await self._audio.emit_pcm(pcm)
                        if not tts_started:
                            await self.on_tts_started()
                            tts_started = True
                    spoken_count += 1
            tail = buf.flush()
            if tail:
                if speech and spoken_count < max_spoken_sentences:
                    async for pcm in self._tts.synthesize_utterance_pcm(tail):
                        await self._audio.emit_pcm(pcm)
                        if not tts_started:
                            await self.on_tts_started()
                            tts_started = True
                else:
                    ui_bits.append(tail)
            extra = " ".join(ui_bits).strip()
            if extra:
                await self._notifier.on_response_ui_detail(extra, response_id)
            cit = list(grounding.citations) if grounding else []
            await self._notifier.on_response_citations_payload(
                cit,
                response_id,
                evidence_class=grounding.evidence_class if grounding else None,
                evidence_decision=grounding.evidence_decision if grounding else None,
            )
        finally:
            assistant_text = "".join(streamed_parts).strip()
            if self._transcript_hooks is not None:
                await self._transcript_hooks.on_assistant_response_complete(
                    content=assistant_text,
                    route=route,
                    citations=list(grounding.citations) if grounding else None,
                    evidence_decision=dict(grounding.evidence_decision) if grounding else None,
                    evidence_used=dict(grounding.evidence_used) if grounding else None,
                )
            await self._notifier.on_response_complete_event(response_id)
            await self.on_response_complete()

    def _should_stt_ingest(self) -> bool:
        return self._rt.primary in (
            PrimaryState.LISTENING,
            PrimaryState.PROCESSING,
            PrimaryState.ROOM_PASSIVE,
            PrimaryState.ROOM_TRIGGERED,
        )

    async def apply_client_start(self, flags: SessionFlags) -> None:
        self._rt.flags = flags
        self._vad.reset()
        self._stt.reset_utterance()
        if flags.room_mode_enabled:
            self._rt.primary = PrimaryState.ROOM_PASSIVE
        else:
            self._rt.primary = PrimaryState.LISTENING
        await self._notify()

    async def feed_pcm(self, frame: bytes) -> None:
        for ve in await self._vad.ingest_pcm(frame):
            await self._handle_vad_event(ve)
        if self._should_stt_ingest():
            for se in await self._stt.ingest_pcm(frame):
                await self._handle_stt_event(se)

    async def _handle_vad_event(self, ev: VadEvent) -> None:
        if ev.kind == "speech_start":
            self._in_speech = True
            await self._bus.publish("vad", {"session_id": self.session_id, "event": ev.kind})
            return
        if ev.kind == "speech_end":
            self._in_speech = False
            await self._bus.publish("vad", {"session_id": self.session_id, "event": ev.kind})
            return
        if ev.kind == "barge_in":
            await self._maybe_interruption_cascade("barge_in")
            return
        if ev.kind == "end_of_turn":
            await self.on_end_of_turn()
            return

    async def _handle_stt_event(self, ev: Any) -> None:
        if isinstance(ev, SttPartial):
            await self._notifier.on_transcript_partial(ev.text, ev.segment_id)
            if self._transcript_hooks is not None:
                await self._transcript_hooks.on_stt_partial(ev)
            return
        if isinstance(ev, SttFinal):
            self._last_user_utterance = ev.text
            await self._notifier.on_transcript_final(
                ev.text,
                role="user",
                confidence=ev.confidence,
                timing=ev.timing,
            )
            if self._transcript_hooks is not None:
                await self._transcript_hooks.on_stt_final_user(ev)
            return

    async def on_end_of_turn(self) -> None:
        if self._rt.primary == PrimaryState.LISTENING:
            self._rt.primary = PrimaryState.PROCESSING
            self._rt.turn_index += 1
            await self._notify()
            await self._bus.publish(
                "orchestrator",
                {"session_id": self.session_id, "event": "end_of_turn", "turn": self._rt.turn_index},
            )
            text = (self._last_user_utterance or "").strip()
            if not text:
                return

            decision = await self._query_router.route(text, self._rt.flags, self._routing_ctx)
            await self._post_route_decision(text, decision)
            return
        if self._rt.primary == PrimaryState.ROOM_PASSIVE:
            await self._bus.publish("orchestrator", {"session_id": self.session_id, "event": "end_of_turn_room"})
            text = (self._last_user_utterance or "").strip()
            await self._maybe_process_room_intel(text)
            if text:
                tn = _norm(text)
                if _wake_hit(tn, self._routing_ctx) or _permission_hit(tn, self._routing_ctx):
                    self._rt.room_speech_armed = True
            if self._rt.room_speech_armed and text:
                await self._run_room_triggered_turn()
            return

    async def on_route_resolved(self, route: str | None = None) -> None:
        if self._rt.primary == PrimaryState.PROCESSING:
            self._rt.primary = PrimaryState.GENERATING
            await self._notify()
            await self._bus.publish(
                "orchestrator",
                {"session_id": self.session_id, "event": "route_resolved", "route": route},
            )
            await self._abort_generation_task()
            self._generation_task = asyncio.create_task(self._run_generation(route))

    async def on_tts_started(self) -> None:
        if self._rt.primary != PrimaryState.GENERATING:
            return
        if not self._speech_output_allowed():
            await self._bus.publish(
                "orchestrator",
                {"session_id": self.session_id, "event": "tts_suppressed", "reason": "policy"},
            )
            return
        self._rt.primary = PrimaryState.SPEAKING
        await self._notify()
        await self._bus.publish("orchestrator", {"session_id": self.session_id, "event": "tts_started"})

    async def on_response_complete(self) -> None:
        if self._rt.primary in (PrimaryState.SPEAKING, PrimaryState.GENERATING):
            if self._rt.flags.room_mode_enabled:
                self._rt.primary = PrimaryState.ROOM_PASSIVE
            else:
                self._rt.primary = PrimaryState.LISTENING
            await self._notify()
            await self._bus.publish(
                "orchestrator", {"session_id": self.session_id, "event": "response_complete"}
            )

    def _speech_output_allowed(self) -> bool:
        if self._rt.flags.silent_review_enabled:
            return False
        if self._rt.flags.room_mode_enabled and self._rt.primary == PrimaryState.ROOM_PASSIVE:
            return False
        return self._rt.flags.speech_output_allowed and not self._rt.muted

    async def _maybe_interruption_cascade(self, reason: str) -> None:
        if self._rt.primary not in (
            PrimaryState.PROCESSING,
            PrimaryState.GENERATING,
            PrimaryState.SPEAKING,
        ):
            return
        await self._interruption_cascade(reason)

    async def _interruption_cascade(self, reason: str) -> None:
        """
        Interrupt path (`architecture.md` §7.2), adapted for asyncio generation:
        1) TTS stop
        2) LLM cancel
        3) cancel/await generation task
        4) audio flush
        5) transcript hooks + bus + LISTENING
        """
        self._rt.primary = PrimaryState.INTERRUPTED
        await self._notify()
        await self._tts.stop()
        await self._llm.cancel_generation()
        await self._abort_generation_task()
        await self._audio.flush_output()
        if self._transcript_hooks is not None:
            await self._transcript_hooks.on_interruption(reason)
        self._rt.interrupted_turns_logged += 1
        await self._bus.publish(
            "interruption",
            {
                "session_id": self.session_id,
                "reason": reason,
                "turn": self._rt.turn_index,
            },
        )
        logger.info(
            "interruption cascade complete session=%s reason=%s turn=%s",
            self.session_id,
            reason,
            self._rt.turn_index,
        )
        self._rt.primary = (
            PrimaryState.ROOM_PASSIVE if self._rt.flags.room_mode_enabled else PrimaryState.LISTENING
        )
        await self._notify()

    async def ingest_control(self, name: str, payload: dict[str, Any] | None = None) -> None:
        payload = dict(payload or {})
        if name == "unmute":
            self._rt.muted = False
            await self._notify()
            await self._maybe_drain_queues()
            return
        pr = classify_event(name)
        if pr == EventPriority.P1:
            if name in ("interrupt", "stop", "barge_in"):
                self.clear_lower_priority_queues()
            await self._handle_p1(name, payload)
            await self._maybe_drain_queues()
            return
        if pr == EventPriority.P2:
            self._q2.append((name, payload))
        else:
            self._q3.append((name, payload))
        await self._maybe_drain_queues()

    async def _handle_p1(self, name: str, payload: dict[str, Any]) -> None:
        if name in ("barge_in", "interrupt", "stop"):
            await self._maybe_interruption_cascade(name)
            return
        if name == "mute":
            self._rt.muted = True
            await self._notify()
            if self._rt.primary in (
                PrimaryState.PROCESSING,
                PrimaryState.GENERATING,
                PrimaryState.SPEAKING,
            ):
                await self._interruption_cascade("mute")
            return

    async def _maybe_drain_queues(self) -> None:
        async with self._drain_lock:
            if self._rt.primary not in (
                PrimaryState.IDLE,
                PrimaryState.LISTENING,
                PrimaryState.ROOM_PASSIVE,
            ):
                return
            while self._q2:
                n, p = self._q2.popleft()
                await self._handle_p2(n, p)
            while self._q3:
                n, p = self._q3.popleft()
                await self._handle_p3(n, p)

    async def _handle_p2(self, name: str, payload: dict[str, Any]) -> None:
        if name == "unmute":
            self._rt.muted = False
            await self._notify()
            return
        if name == "mode_switch":
            flag_names = {f.name for f in fields(SessionFlags)}
            for k, v in payload.items():
                if k in flag_names:
                    setattr(self._rt.flags, k, v)
            if self._rt.flags.room_mode_enabled:
                if self._rt.primary == PrimaryState.LISTENING:
                    self._rt.primary = PrimaryState.ROOM_PASSIVE
            else:
                self._rt.room_speech_armed = False
                self._rt.hand_raise_pending = False
                if self._rt.primary in (PrimaryState.ROOM_PASSIVE, PrimaryState.ROOM_TRIGGERED):
                    self._rt.primary = PrimaryState.LISTENING
            await self._bus.publish("orchestrator", {"session_id": self.session_id, "event": "mode_switch", **payload})
            await self._notify()
            return
        if name in ("hand_raise_approve", "room_speak_approve"):
            if not self._rt.flags.room_mode_enabled:
                return
            self._rt.hand_raise_pending = False
            self._rt.room_speech_armed = True
            await self._notify()
            return
        if name == "hand_raise_reject":
            if not self._rt.flags.room_mode_enabled:
                return
            self._rt.hand_raise_pending = False
            await self._notify()
            return
        if name == "room_manual_speak":
            if self._rt.primary != PrimaryState.ROOM_PASSIVE or not self._rt.flags.room_mode_enabled:
                return
            self._last_user_utterance = (payload.get("text") or "").strip()
            self._rt.room_speech_armed = True
            await self.on_end_of_turn()
            return
        if name == "suggestion_speak_approve":
            if self._rt.primary != PrimaryState.ROOM_PASSIVE or not self._rt.flags.room_mode_enabled:
                return
            sid_raw = payload.get("suggestion_id")
            if (
                self._room_intel_factory is None
                or self._room_session_uuid is None
                or not isinstance(sid_raw, str)
            ):
                return
            try:
                sug_id = uuid.UUID(sid_raw)
            except ValueError:
                return
            from app.repositories.room import RoomSuggestionRepository

            async with self._room_intel_factory() as session:
                row = await RoomSuggestionRepository(session).get(sug_id)
                if row is None or row.session_id != self._room_session_uuid:
                    return
                body = (row.body or "").strip()
            if not body:
                return
            self._last_user_utterance = body
            self._rt.room_speech_armed = True
            await self.on_end_of_turn()
            return
        await self._bus.publish("orchestrator", {"session_id": self.session_id, "event": name, **payload})

    async def _handle_p3(self, name: str, payload: dict[str, Any]) -> None:
        if name == "hand_raise_request":
            if not self._rt.flags.room_mode_enabled:
                return
            self._rt.hand_raise_pending = True
            await self._notify()
            await self._notifier.on_room_update({"kind": "hand_raise_pending", "session_id": self.session_id})
            return
        await self._bus.publish("orchestrator", {"session_id": self.session_id, "event": name, **payload})

    def clear_lower_priority_queues(self) -> None:
        """Called when P1 preempts queued work (non-P1 must not run ahead of cascade)."""
        self._q2.clear()
        self._q3.clear()

