from __future__ import annotations

import asyncio
import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.db.models import AppConfigRow
from app.models.schemas import AppConfigBody, AppConfigPatchRequest

logger = logging.getLogger(__name__)


class AppConfigRepository(Protocol):
    """App configuration (`architecture.md` §11.1 `app_config`)."""

    storage: str

    async def load(self) -> tuple[AppConfigBody, datetime | None]:
        """Return merged body and last update time (if known)."""

    async def patch(self, patch: AppConfigPatchRequest) -> tuple[AppConfigBody, datetime | None]:
        """Merge patch into stored config and persist."""


def _merge_body(current: dict[str, Any], patch: AppConfigPatchRequest) -> dict[str, Any]:
    base = AppConfigBody.model_validate(current)
    data = base.model_dump()
    if patch.features is not None:
        data["features"] = {**data.get("features", {}), **patch.features}
    if patch.wake_phrase is not None:
        data["wake_phrase"] = patch.wake_phrase
    if patch.speech_style is not None:
        data["speech_style"] = patch.speech_style
    if patch.response_policy is not None:
        data["response_policy"] = patch.response_policy
    if patch.silence_threshold_ms is not None:
        data["silence_threshold_ms"] = patch.silence_threshold_ms
    if patch.stt_chunk_ms is not None:
        data["stt_chunk_ms"] = patch.stt_chunk_ms
    if patch.auto_suggestions is not None:
        data["auto_suggestions"] = patch.auto_suggestions
    if patch.mic_device_id is not None:
        data["mic_device_id"] = patch.mic_device_id
    if patch.speaker_device_id is not None:
        data["speaker_device_id"] = patch.speaker_device_id
    if patch.thresholds is not None:
        data["thresholds"] = {**(data.get("thresholds") or {}), **patch.thresholds}
    return data


class DbBackedAppConfigRepository:
    storage = "postgres"

    def __init__(self, factory: async_sessionmaker[AsyncSession]) -> None:
        self._factory = factory

    async def load(self) -> tuple[AppConfigBody, datetime | None]:
        async with self._factory() as session:
            row = await session.get(AppConfigRow, 1)
            if row is None:
                return AppConfigBody(), None
            return AppConfigBody.model_validate(dict(row.body)), row.updated_at

    async def patch(self, patch: AppConfigPatchRequest) -> tuple[AppConfigBody, datetime | None]:
        async with self._factory() as session:
            row = await session.get(AppConfigRow, 1)
            if row is None:
                row = AppConfigRow(id=1, body={})
                session.add(row)
                await session.flush()
            current = AppConfigBody.model_validate(dict(row.body))
            merged = _merge_body(current.model_dump(), patch)
            row.body = merged
            row.updated_at = datetime.now(UTC)
            await session.flush()
            body = AppConfigBody.model_validate(dict(row.body))
            return body, row.updated_at


class LocalFileAppConfigRepository:
    storage = "local_file"

    def __init__(self, path: Path) -> None:
        self._path = path

    async def load(self) -> tuple[AppConfigBody, datetime | None]:
        def _read() -> tuple[dict[str, Any], datetime | None]:
            if not self._path.exists():
                return {}, None
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            body = raw.get("body", {})
            ts = raw.get("updated_at")
            if ts:
                return body, datetime.fromisoformat(ts.replace("Z", "+00:00"))
            return body, None

        data, ts = await asyncio.to_thread(_read)
        return AppConfigBody.model_validate(data), ts

    async def patch(self, patch: AppConfigPatchRequest) -> tuple[AppConfigBody, datetime | None]:
        current, _ = await self.load()
        merged = _merge_body(current.model_dump(), patch)
        now = datetime.now(UTC)
        payload = {"body": merged, "updated_at": now.isoformat()}

        def _write() -> None:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

        await asyncio.to_thread(_write)
        return AppConfigBody.model_validate(merged), now


def build_app_config_repository(
    settings: Settings, factory: async_sessionmaker[AsyncSession] | None
) -> AppConfigRepository:
    if factory is not None:
        return DbBackedAppConfigRepository(factory)
    path = Path(settings.app_config_local_path)
    logger.info("using local file app_config at %s", path.resolve())
    return LocalFileAppConfigRepository(path)
