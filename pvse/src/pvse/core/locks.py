"""Distributed locking using Redis for scene render serialization."""

import uuid
from typing import Any, Optional

import redis.asyncio as redis

from pvse.config import get_settings


class DistributedLock:
    """Redis-based distributed lock with TTL."""

    def __init__(self, lock_key: str, ttl_seconds: int = 300) -> None:
        self._lock_key = f"lock:{lock_key}"
        self._ttl = ttl_seconds
        self._token = str(uuid.uuid4())
        self._redis: Optional[redis.Redis] = None
        self._acquired = False

    async def __aenter__(self) -> "DistributedLock":
        settings = get_settings()
        self._redis = redis.from_url(settings.redis_url)  # type: ignore[no-untyped-call]
        acquired = await self._redis.set(
            self._lock_key,
            self._token,
            nx=True,
            ex=self._ttl,
        )
        self._acquired = bool(acquired)
        if not self._acquired:
            await self._redis.close()
            self._redis = None
            raise TimeoutError(f"Could not acquire lock: {self._lock_key}")
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        if self._acquired and self._redis:
            # Only release if we still hold the lock (token check)
            lua_script = """
            if redis.call("get", KEYS[1]) == ARGV[1] then
                return redis.call("del", KEYS[1])
            else
                return 0
            end
            """
            await self._redis.eval(lua_script, 1, self._lock_key, self._token)  # type: ignore[misc]
            await self._redis.close()


def scene_render_lock(scene_id: str) -> DistributedLock:
    """Create a distributed lock for scene rendering."""
    return DistributedLock(f"scene_render:{scene_id}", ttl_seconds=3600)


__all__ = ["DistributedLock", "scene_render_lock"]