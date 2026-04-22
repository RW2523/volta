from __future__ import annotations

from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Protocol

from app.services.ports import LLMControlPort

if TYPE_CHECKING:
    from app.services.rag.grounding_types import GroundingContext


class LLMStreamingPort(LLMControlPort, Protocol):
    """TensorRT-LLM–style streaming contract (`architecture.md` §6.10)."""

    async def stream_tokens(
        self,
        *,
        user_text: str,
        route: str | None,
        grounding: "GroundingContext | None" = None,
    ) -> AsyncIterator[str]:
        """Yield incremental text chunks (tokens or pseudo-tokens)."""
