"""Event emission for inter-service communication."""

import json
from typing import Any, Dict, Optional
from uuid import UUID

import redis.asyncio as redis

from pvse.config import get_settings


class EventEmitter:
    """Emits events to Redis for inter-service communication."""

    def __init__(self) -> None:
        self._redis: Optional[redis.Redis] = None

    async def start(self) -> None:
        """Initialize Redis connection."""
        settings = get_settings()
        self._redis = redis.from_url(settings.redis_url)  # type: ignore[no-untyped-call]

    async def stop(self) -> None:
        """Close Redis connection."""
        if self._redis:
            await self._redis.close()

    async def emit(
        self,
        channel: str,
        event_type: str,
        payload: Dict[str, Any],
        actor_id: Optional[UUID] = None,
    ) -> None:
        """Emit an event to a Redis channel."""
        if not self._redis:
            return
        event = {
            "event_type": event_type,
            "payload": payload,
            "actor_id": str(actor_id) if actor_id else None,
        }
        await self._redis.publish(channel, json.dumps(event))


event_emitter = EventEmitter()


__all__ = ["event_emitter", "EventEmitter"]