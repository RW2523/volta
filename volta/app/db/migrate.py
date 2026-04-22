"""Run Alembic upgrades synchronously (uses psycopg, not asyncpg)."""

from __future__ import annotations

import logging
from pathlib import Path

from alembic import command
from alembic.config import Config

logger = logging.getLogger(__name__)


def _alembic_ini_path() -> Path:
    return Path(__file__).resolve().parents[2] / "alembic.ini"


def alembic_sync_url(async_url: str) -> str:
    """Alembic offline/online runner uses a sync driver."""
    if "+asyncpg" in async_url:
        return async_url.replace("+asyncpg", "+psycopg", 1)
    if async_url.startswith("postgresql://"):
        return "postgresql+psycopg://" + async_url.removeprefix("postgresql://")
    if async_url.startswith("postgres://"):
        return "postgresql+psycopg://" + async_url.removeprefix("postgres://")
    return async_url


def upgrade_head(database_url_async: str) -> None:
    ini = _alembic_ini_path()
    if not ini.exists():
        logger.warning("alembic.ini missing at %s; skipping migrations", ini)
        return
    cfg = Config(str(ini))
    sync_url = alembic_sync_url(database_url_async)
    cfg.set_main_option("sqlalchemy.url", sync_url)
    command.upgrade(cfg, "head")
    logger.info("alembic upgrade head applied")
