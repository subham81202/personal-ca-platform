from __future__ import annotations

import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.errors import build_error_body


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach defense-in-depth HTTP security headers to every API response."""

    def __init__(self, app, *, is_production: bool = False) -> None:
        super().__init__(app)
        self._is_production = is_production

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        if self._is_production:
            response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """In-memory sliding-window rate limiter (use Redis-backed limiter for multi-replica prod)."""

    def __init__(self, app, *, max_requests_per_minute: int = 120) -> None:
        super().__init__(app)
        if max_requests_per_minute < 1:
            raise ValueError("Rate limit must be positive")
        self._limit = max_requests_per_minute
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._last_cleanup = time.monotonic()

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.url.path.endswith("/health"):
            return await call_next(request)
        client_key = request.client.host if request.client else "unknown"
        now = time.monotonic()
        if now - self._last_cleanup >= 60:
            for key in list(self._buckets):
                if now - self._buckets[key][-1] >= 60:
                    del self._buckets[key]
            self._last_cleanup = now
        bucket = self._buckets[client_key]
        while bucket and now - bucket[0] > 60.0:
            bucket.popleft()
        if len(bucket) >= self._limit:
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": "60"},
                content=build_error_body(
                    code="RATE_LIMIT_EXCEEDED",
                    message="Too many requests; please retry shortly.",
                ),
            )
        bucket.append(now)
        return await call_next(request)
