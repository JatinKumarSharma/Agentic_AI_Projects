"""Redis broker connection for the task queue."""

import redis.asyncio as redis

from pvse.config import get_settings

_broker: redis.Redis | None = None


async def get_broker() -> redis.Redis:
    """Get the Redis broker connection."""
    global _broker
    if _broker is None:
        settings = get_settings()
        _broker = redis.from_url(settings.redis_url)  # type: ignore[no-untyped-call]
    return _broker


async def close_broker() -> None:
    """Close the Redis broker connection."""
    global _broker
    if _broker:
        await _broker.close()
        _broker = None


__all__ = ["get_broker", "close_broker"]