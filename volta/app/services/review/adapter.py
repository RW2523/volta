from abc import ABC, abstractmethod


class ReviewAdapter(ABC):
    """Silent review / manual verify — implementation Phase 6+."""

    @abstractmethod
    async def ready(self) -> bool:
        raise NotImplementedError
