from fastapi import APIRouter

from app.api.v1 import config_route, health, knowledge, metrics, notes_api, review_api, rules_library, session_rules, sessions, source_preview

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(metrics.router, tags=["metrics"])
api_router.include_router(config_route.router, tags=["config"])
api_router.include_router(sessions.router, tags=["sessions"])
api_router.include_router(session_rules.router, tags=["session-rules"])
api_router.include_router(knowledge.router, tags=["knowledge"])
api_router.include_router(source_preview.router, tags=["source-preview"])
api_router.include_router(rules_library.router, tags=["rules"])
api_router.include_router(review_api.router, tags=["review"])
api_router.include_router(notes_api.router, tags=["notes"])
