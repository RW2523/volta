from abc import ABC, abstractmethod


class RulesAdapter(ABC):
    """Rules evaluation — implementation Phase 6+."""

    @abstractmethod
    async def ready(self) -> bool:
        raise NotImplementedError
