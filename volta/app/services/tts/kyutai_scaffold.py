"""Kyutai TTS primary adapter scaffold (`architecture.md` §6.12)."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator

from app.services.stubs import EngineCallLog
from app.ws.constants import BYTES_PER_SAMPLE, CHANNELS

logger = logging.getLogger(__name__)

_FRAME_SAMPLES = 160  # 10 ms @ 16 kHz mono
_FRAME_BYTES = _FRAME_SAMPLES * BYTES_PER_SAMPLE * CHANNELS


class KyutaiTtsScaffold:
    """Yields silent PCM frames as a stand-in until Kyutai streaming is integrated."""

    def __init__(self, log: EngineCallLog, *, label: str = "kyutai") -> None:
        self._log = log
        self._label = label
        self._stop = asyncio.Event()

    async def stop(self) -> None:
        self._stop.set()
        self._log.calls.append(f"tts.{self._label}.stop")

    def _reset_stop(self) -> None:
        self._stop = asyncio.Event()

    async def synthesize_utterance_pcm(self, text: str) -> AsyncIterator[bytes]:
        self._reset_stop()
        self._log.calls.append(f"tts.{self._label}.utterance_start")
        nframes = min(80, max(4, len(text) // 4 + 4))
        silent = b"\x00\x00" * _FRAME_SAMPLES * CHANNELS
        for i in range(nframes):
            if self._stop.is_set():
                logger.info("kyutai scaffold utterance cancelled")
                break
            yield silent
            await asyncio.sleep(0)
        self._log.calls.append(f"tts.{self._label}.utterance_end")
