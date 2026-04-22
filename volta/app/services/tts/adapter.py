from abc import ABC, abstractmethod


class TTSAdapter(ABC):
    """Kyutai / Kokoro worker client — implementation Phase 2+."""

    @abstractmethod
    async def ready(self) -> bool:
        raise NotImplementedError
