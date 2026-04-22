"""
Audio-gateway scaffold: PCM from TTS → WebSocket binary (`architecture.md` §6.3, §10.2).

P1 interrupt/stop/mute preempts via orchestrator cascade before further `emit_pcm` calls.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

import logging

logger = logging.getLogger(__name__)


class WsPcmGateway:
    def __init__(self, send_bytes: Callable[[bytes], Awaitable[None]]) -> None:
        self._send = send_bytes

    async def emit_pcm(self, frame: bytes) -> None:
        if not frame:
            return
        await self._send(frame)

    async def flush_output(self) -> None:
        """No client-side buffer in this scaffold; orchestrator stops TTS first."""
        logger.debug("pcm gateway flush (no-op buffer)")
