from __future__ import annotations

from app.core.state import SessionFlags
from app.routing.classifier import HeuristicLightweightClassifier
from app.routing.deterministic import DeterministicRouter
from app.routing.ports import LLMRouteFallbackPort, LightweightClassifierPort
from app.routing.types import RouteDecision, RouteTier, RoutingContext, retrieval_needed_for


class QueryRouter:
    """
    3-tier cascade: deterministic → lightweight classifier → LLM fallback
    (`requirements.md` §7.1, `architecture.md` §6.7).
    """

    def __init__(
        self,
        *,
        deterministic: DeterministicRouter | None = None,
        classifier: LightweightClassifierPort | None = None,
        llm_fallback: LLMRouteFallbackPort | None = None,
    ) -> None:
        self._det = deterministic or DeterministicRouter()
        self._clf = classifier or HeuristicLightweightClassifier()
        self._llm = llm_fallback

    async def route(self, text: str, flags: SessionFlags, ctx: RoutingContext) -> RouteDecision:
        d0 = self._det.try_route(text, flags, ctx)
        if d0 is not None:
            return d0

        r1, uncertain = await self._clf.classify(text, flags)
        tier: RouteTier = "classifier"
        llm_used = False
        if uncertain:
            if self._llm is None:
                r1 = "casual_chat"
                tier = "classifier"
            else:
                r1 = await self._llm.classify_route(text, flags)
                tier = "llm_fallback"
                llm_used = True

        return RouteDecision(
            route=r1,
            tier=tier,
            retrieval_needed=retrieval_needed_for(r1),
            llm_fallback_used=llm_used,
        )
