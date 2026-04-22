from abc import ABC, abstractmethod


class VADAdapter(ABC):
    """Silero / optional WebRTC pre-gate — implementation Phase 2+."""

    @abstractmethod
    async def ready(self) -> bool:
        raise NotImplementedError
