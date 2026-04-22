from abc import ABC, abstractmethod


class PreviewAdapter(ABC):
    """Evidence / page preview — implementation Phase 4+."""

    @abstractmethod
    async def ready(self) -> bool:
        raise NotImplementedError
