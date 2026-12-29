"""Worker pool management for sandbox render containers."""

from typing import Any, Dict, List, Optional


class WorkerPool:
    """Manages a pool of sandbox render workers."""

    def __init__(self, max_workers: int = 4):
        self._max_workers = max_workers
        self._workers: Dict[str, dict[str, Any]] = {}
        self._queue: List[str] = []

    async def acquire(self) -> Optional[str]:
        """Acquire a worker ID. Returns None if pool is full."""
        if len(self._workers) >= self._max_workers:
            return None
        worker_id = f"worker_{len(self._workers) + 1}"
        self._workers[worker_id] = {
            "id": worker_id,
            "status": "idle",
        }
        return worker_id

    async def release(self, worker_id: str) -> None:
        """Release a worker back to the pool."""
        if worker_id in self._workers:
            self._workers[worker_id]["status"] = "idle"

    async def get_stats(self) -> dict[str, Any]:
        """Get pool statistics."""
        active = sum(1 for w in self._workers.values() if w["status"] == "busy")
        return {
            "active": active,
            "max": self._max_workers,
            "idle": len(self._workers) - active,
        }


__all__ = ["WorkerPool"]