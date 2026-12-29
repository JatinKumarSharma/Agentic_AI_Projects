"""Rate limiting middleware using Redis.

In Phase 0, this is a lightweight in-memory implementation.
Phase 1+ will use Redis for distributed rate limiting.
"""

import os
import time
from collections import defaultdict
from typing import Any, Callable, Dict, List

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.status import HTTP_429_TOO_MANY_REQUESTS


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple in-memory rate limiter.

    Tracks requests per API key with a sliding window. The local owner
    (``api_key == "local"``, loopback in local mode) is not limited: the
    Studio UI polls and loads previews from it continuously.
    """

    def __init__(self, app: Any, requests_per_minute: int | None = None) -> None:
        super().__init__(app)
        self.requests_per_minute = requests_per_minute or int(
            os.environ.get("PVSE_RATE_LIMIT_PER_MINUTE", "600")
        )
        self._requests: Dict[str, List[float]] = defaultdict(list)

    async def dispatch(self, request: Request, call_next: Callable[..., Any]) -> Any:
        api_key = getattr(request.state, "api_key", "anonymous")
        if api_key == "local":
            return await call_next(request)
        now = time.time()

        # Clean old entries (older than 60 seconds)
        self._requests[api_key] = [
            t for t in self._requests[api_key] if now - t < 60
        ]

        if len(self._requests[api_key]) >= self.requests_per_minute:
            return JSONResponse(
                status_code=HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "type": "https://pvse.dev/problems/rate-limited",
                    "title": "Rate Limited",
                    "status": 429,
                    "detail": f"Maximum {self.requests_per_minute} requests per minute",
                    "instance": request.url.path,
                },
            )

        self._requests[api_key].append(now)
        return await call_next(request)


__all__ = ["RateLimitMiddleware"]
