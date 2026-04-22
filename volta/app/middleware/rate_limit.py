"""Simple in-memory rate limits for upload/search/review (`requirements.md` §10)."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from collections.abc import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp

from app.config import Settings, get_settings


def _client_key(request: Request) -> str:
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _within_limit(timestamps: deque[float], now: float, window_s: float, max_events: int) -> bool:
    while timestamps and now - timestamps[0] > window_s:
        timestamps.popleft()
    if len(timestamps) >= max_events:
        return False
    timestamps.append(now)
    return True


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Per-IP sliding window. Disabled when the corresponding setting is 0.
    """

    def __init__(self, app: ASGIApp, settings_factory: Callable[[], Settings] = get_settings) -> None:
        super().__init__(app)
        self._settings_factory = settings_factory
        self._uploads: dict[str, deque[float]] = defaultdict(deque)
        self._search: dict[str, deque[float]] = defaultdict(deque)
        self._review: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next: Callable[[Request], object]) -> Response:
        if request.method != "POST":
            return await call_next(request)

        path = request.url.path
        settings = self._settings_factory()
        now = time.monotonic()
        window = 60.0
        key = _client_key(request)

        if (
            "/knowledge/upload" in path or "/rules/upload" in path
        ) and settings.rate_limit_uploads_per_minute > 0:
            if not _within_limit(
                self._uploads[key],
                now,
                window,
                settings.rate_limit_uploads_per_minute,
            ):
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Upload rate limit exceeded; retry after one minute."},
                    headers={"Retry-After": "60"},
                )

        if "/knowledge/search" in path and settings.rate_limit_search_per_minute > 0:
            if not _within_limit(
                self._search[key],
                now,
                window,
                settings.rate_limit_search_per_minute,
            ):
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Search rate limit exceeded; retry after one minute."},
                    headers={"Retry-After": "60"},
                )

        if "/review/" in path and settings.rate_limit_review_per_minute > 0:
            if not _within_limit(
                self._review[key],
                now,
                window,
                settings.rate_limit_review_per_minute,
            ):
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Review rate limit exceeded; retry after one minute."},
                    headers={"Retry-After": "60"},
                )

        return await call_next(request)
