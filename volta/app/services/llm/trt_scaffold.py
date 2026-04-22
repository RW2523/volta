"""
TensorRT-LLM local adapter scaffold — extends dev StubLLM with a richer stream.

Target stack: TensorRT-LLM + Llama 3.1 8B Instruct NVFP4/FP4 (`architecture.md` §6.10).
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from typing import Any

from app.services.stubs import EngineCallLog, StubLLM

logger = logging.getLogger(__name__)


class TensorRtLlmScaffold(StubLLM):
    """Production-named scaffold; swap `stream_tokens` body for TRT-LLM client calls."""

    async def stream_tokens(
        self,
        *,
        user_text: str,
        route: str | None,
        grounding: Any = None,
    ) -> AsyncIterator[str]:
        self._cancel.clear()
        if grounding is not None:
            async for t in super().stream_tokens(user_text=user_text, route=route, grounding=grounding):
                if self._cancel.is_set():
                    logger.info("TensorRtLlmScaffold stream cancelled")
                    return
                yield t
            return
        r = route or "casual_chat"
        spoken = (
            f"TRT scaffold ({r}). Short spoken layer. "
            f"I heard: {user_text[:100]!r}. "
            "One more sentence for prosody."
        )
        ui_only = (
            " UI-only tail: this sentence would not be sent to TTS under the default "
            "short spoken policy when the budget is exhausted."
        )
        for piece in (spoken + ui_only).split():
            if self._cancel.is_set():
                logger.info("TensorRtLlmScaffold stream cancelled")
                break
            yield piece + " "
            await asyncio.sleep(0)
