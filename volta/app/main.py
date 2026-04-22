from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.middleware.rate_limit import RateLimitMiddleware
from app.ws import ws_audio_router
from app.config import Settings, get_settings
import app.db.models  # noqa: F401 — register ORM tables for metadata.create_all
from app.db.base import Base
from app.db.engine import create_async_engine_from_settings, create_session_factory
from app.db.migrate import upgrade_head
from app.logging_config import configure_logging
from app.repositories.app_config import build_app_config_repository
from app.services.knowledge.embed import build_embedder
from app.services.knowledge.qdrant_store import build_qdrant_client, ensure_knowledge_collection
from app.services.metrics import get_metrics_registry

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info("%s starting", settings.app_name)

    engine = create_async_engine_from_settings(settings)
    factory = create_session_factory(engine) if engine is not None else None

    if settings.database_url:
        if "sqlite" in settings.database_url.lower():
            assert engine is not None
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
        else:
            await asyncio.to_thread(upgrade_head, settings.database_url)

    app.state.db_engine = engine
    app.state.async_session_factory = factory
    app.state.app_config_repository = build_app_config_repository(settings, factory)
    app.state.metrics_registry = get_metrics_registry()

    qdrant = build_qdrant_client(settings.qdrant_url)
    app.state.qdrant_client = qdrant
    if qdrant is not None:
        emb = build_embedder(settings)
        await asyncio.to_thread(ensure_knowledge_collection, qdrant, vector_size=emb.dim)

    yield

    if engine is not None:
        await engine.dispose()
    logger.info("%s shutting down", settings.app_name)


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(title=settings.app_name, lifespan=lifespan)
    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    application.add_middleware(RateLimitMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins or ["http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Content-Type",
            "Authorization",
            "X-Volta-Actor",
            "X-Volta-Token",
            "X-Requested-With",
        ],
    )
    application.include_router(api_router, prefix="/api/v1")
    application.include_router(ws_audio_router)
    return application


app = create_app()
