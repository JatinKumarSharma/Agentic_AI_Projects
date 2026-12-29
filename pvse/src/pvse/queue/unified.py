"""Unified Queue Abstraction - Single API over Celery/Temporal/In-Process backends."""

import asyncio
import json
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from functools import wraps
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, TypeVar, Generic
import logging

logger = logging.getLogger(__name__)


class JobStatus(str, Enum):
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"


class JobPriority(int, Enum):
    LOW = 0
    NORMAL = 50
    HIGH = 100
    CRITICAL = 200


@dataclass
class Job:
    """A unit of work to be executed."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)
    priority: JobPriority = JobPriority.NORMAL
    retries: int = 3
    retry_delay: float = 1.0  # seconds
    max_retry_delay: float = 300.0  # 5 minutes
    timeout: Optional[float] = None  # seconds
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    scheduled_at: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "payload": self.payload,
            "priority": self.priority.value,
            "retries": self.retries,
            "retry_delay": self.retry_delay,
            "max_retry_delay": self.max_retry_delay,
            "timeout": self.timeout,
            "tags": self.tags,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
            "scheduled_at": self.scheduled_at.isoformat() if self.scheduled_at else None,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Job':
        job = cls(
            id=data.get("id", str(uuid.uuid4())),
            name=data.get("name", ""),
            payload=data.get("payload", {}),
            priority=JobPriority(data.get("priority", JobPriority.NORMAL.value)),
            retries=data.get("retries", 3),
            retry_delay=data.get("retry_delay", 1.0),
            max_retry_delay=data.get("max_retry_delay", 300.0),
            timeout=data.get("timeout"),
            tags=data.get("tags", []),
            metadata=data.get("metadata", {}),
        )
        if "created_at" in data:
            job.created_at = datetime.fromisoformat(data["created_at"])
        if data.get("scheduled_at"):
            job.scheduled_at = datetime.fromisoformat(data["scheduled_at"])
        return job


@dataclass
class JobResult:
    """Result of a job execution."""
    job_id: str
    status: JobStatus
    output: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_seconds: float = 0.0
    attempts: int = 1
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "job_id": self.job_id,
            "status": self.status.value,
            "output": self.output,
            "error": self.error,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "duration_seconds": self.duration_seconds,
            "attempts": self.attempts,
            "metadata": self.metadata,
        }


class QueueBackend(ABC):
    """Abstract base class for queue backends."""
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Backend identifier."""
        pass
    
    @abstractmethod
    async def enqueue(self, job: Job) -> str:
        """Enqueue a job for execution. Returns job ID."""
        pass
    
    @abstractmethod
    async def initialize(self) -> None:
        """Set up backend resources before first use."""
        pass

    @abstractmethod
    async def dequeue(self, worker_id: str, max_jobs: int = 1) -> List[Job]:
        """Dequeue jobs for a worker."""
        pass
    
    @abstractmethod
    async def complete(self, job_id: str, result: JobResult) -> bool:
        """Mark job as completed with result."""
        pass
    
    @abstractmethod
    async def fail(self, job_id: str, error: str, retry: bool = True) -> bool:
        """Mark job as failed, optionally schedule retry."""
        pass
    
    @abstractmethod
    async def get_result(self, job_id: str) -> Optional[JobResult]:
        """Get job result."""
        pass
    
    @abstractmethod
    async def get_status(self, job_id: str) -> Optional[JobStatus]:
        """Get job status."""
        pass
    
    @abstractmethod
    async def cancel(self, job_id: str) -> bool:
        """Cancel a pending/running job."""
        pass
    
    @abstractmethod
    async def requeue(self, job_id: str) -> bool:
        """Requeue a failed/completed job."""
        pass
    
    @abstractmethod
    async def get_queue_stats(self) -> Dict[str, Any]:
        """Get queue statistics."""
        pass
    
    @abstractmethod
    async def health_check(self) -> bool:
        """Check if backend is healthy."""
        pass

    @abstractmethod
    async def shutdown(self) -> None:
        """Shut down the backend and release resources."""
        pass


class QueueConfig:
    """Configuration for queue backend."""
    
    def __init__(
        self,
        backend: str = "inprocess",  # inprocess, celery, temporal
        # Celery settings
        celery_broker_url: str = "redis://localhost:6379/0",
        celery_result_backend: str = "redis://localhost:6379/0",
        # Temporal settings
        temporal_host: str = "localhost:7233",
        temporal_namespace: str = "default",
        # In-process settings
        max_workers: int = 4,
        default_timeout: float = 3600.0,
    ):
        self.backend = backend
        self.celery_broker_url = celery_broker_url
        self.celery_result_backend = celery_result_backend
        self.temporal_host = temporal_host
        self.temporal_namespace = temporal_namespace
        self.max_workers = max_workers
        self.default_timeout = default_timeout


class UnifiedQueue:
    """Unified queue interface - single API over multiple backends."""
    
    def __init__(self, config: Optional[QueueConfig] = None):
        self.config = config or QueueConfig()
        self._backend: Optional[QueueBackend] = None
        self._initialized = False
    
    async def initialize(self) -> None:
        """Initialize the selected backend."""
        if self._initialized:
            return
        
        if self.config.backend == "celery":
            from .celery_backend import CeleryBackend  # type: ignore[import-untyped]
            self._backend = CeleryBackend(
                broker_url=self.config.celery_broker_url,
                result_backend=self.config.celery_result_backend,
            )
        elif self.config.backend == "temporal":
            from .temporal_backend import TemporalBackend  # type: ignore[import-untyped]
            self._backend = TemporalBackend(
                host=self.config.temporal_host,
                namespace=self.config.temporal_namespace,
            )
        else:  # inprocess
            from .inprocess_backend import InProcessBackend
            self._backend = InProcessBackend(config=self.config)
        
        assert self._backend is not None
        await self._backend.initialize()
        self._initialized = True
        logger.info(f"Queue initialized with backend: {self.config.backend}")
    
    @property
    def backend(self) -> QueueBackend:
        if not self._initialized:
            raise RuntimeError("Queue not initialized. Call initialize() first.")
        assert self._backend is not None
        return self._backend
    
    async def enqueue(self, job: Job) -> str:
        """Enqueue a job."""
        if not self._initialized:
            await self.initialize()
        return await self.backend.enqueue(job)
    
    async def enqueue_batch(self, jobs: List[Job]) -> List[str]:
        """Enqueue multiple jobs efficiently."""
        if not self._initialized:
            await self.initialize()
        
        # Default: sequential enqueue (backends can override)
        job_ids = []
        for job in jobs:
            job_id = await self.backend.enqueue(job)
            job_ids.append(job_id)
        return job_ids
    
    async def get_result(self, job_id: str) -> Optional[JobResult]:
        if not self._initialized:
            await self.initialize()
        return await self.backend.get_result(job_id)
    
    async def get_status(self, job_id: str) -> Optional[JobStatus]:
        if not self._initialized:
            await self.initialize()
        return await self.backend.get_status(job_id)
    
    async def cancel(self, job_id: str) -> bool:
        if not self._initialized:
            await self.initialize()
        return await self.backend.cancel(job_id)
    
    async def requeue(self, job_id: str) -> bool:
        if not self._initialized:
            await self.initialize()
        return await self.backend.requeue(job_id)
    
    async def wait_for_result(
        self, 
        job_id: str, 
        timeout: Optional[float] = None,
        poll_interval: float = 1.0,
    ) -> JobResult:
        """Wait for job completion and return result."""
        start_time = asyncio.get_event_loop().time()
        
        while True:
            result = await self.get_result(job_id)
            if result and result.status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED):
                return result
            
            if timeout and (asyncio.get_event_loop().time() - start_time) > timeout:
                raise asyncio.TimeoutError(f"Job {job_id} timed out after {timeout}s")
            
            await asyncio.sleep(1.0)
    
    async def get_stats(self) -> Dict[str, Any]:
        if not self._initialized:
            await self.initialize()
        return await self.backend.get_queue_stats()
    
    async def health_check(self) -> bool:
        if not self._initialized:
            await self.initialize()
        return await self.backend.health_check()
    
    async def shutdown(self) -> None:
        if self._backend is not None:
            await self._backend.shutdown()
        self._initialized = False


# Job decorator for easy job creation
def job(
    name: str = "",
    priority: JobPriority = JobPriority.NORMAL,
    retries: int = 3,
    timeout: Optional[float] = None,
    tags: Optional[List[str]] = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorator to create a job from a function."""
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            # This would be used with a job registry
            pass
        return wrapper
    return decorator


class JobRegistry:
    """Registry for job handlers."""
    
    def __init__(self) -> None:
        self._handlers: Dict[str, Callable[..., Any]] = {}

    def register(self, name: str, handler: Callable[..., Any]) -> None:
        self._handlers[name] = handler

    def get(self, name: str) -> Optional[Callable[..., Any]]:
        return self._handlers.get(name)
    
    def list_jobs(self) -> List[str]:
        return list(self._handlers.keys())


# Global queue instance
_queue_instance: Optional[UnifiedQueue] = None


def get_queue(config: Optional[QueueConfig] = None) -> UnifiedQueue:
    global _queue_instance
    if _queue_instance is None:
        _queue_instance = UnifiedQueue(config)
    return _queue_instance


def set_queue(queue: UnifiedQueue) -> None:
    global _queue_instance
    _queue_instance = queue


async def enqueue_job(job: Job) -> str:
    """Convenience function to enqueue a job."""
    queue = get_queue()
    return await queue.enqueue(job)


async def wait_for_job(job_id: str, timeout: Optional[float] = None) -> JobResult:
    """Wait for a job to complete."""
    queue = get_queue()
    return await queue.wait_for_result(job_id, timeout)


# Context manager for job execution
class JobContext:
    """Context manager for job execution with automatic result handling."""
    
    def __init__(self, job: Job, queue: UnifiedQueue):
        self.job = job
        self.queue = queue
        self.result: Optional[JobResult] = None
        self._start_time: Optional[datetime] = None
    
    async def __aenter__(self) -> 'JobContext':
        self._start_time = datetime.utcnow()
        return self
    
    async def __aexit__(
        self,
        exc_type: Optional[type],
        exc_val: Optional[BaseException],
        exc_tb: Optional[Any],
    ) -> None:
        completed_at = datetime.utcnow()
        duration = (completed_at - self._start_time).total_seconds() if self._start_time else 0
        
        if exc_type is not None:
            self.result = JobResult(
                job_id=self.job.id,
                status=JobStatus.FAILED,
                error=str(exc_val),
                started_at=self._start_time,
                completed_at=completed_at,
                duration_seconds=duration,
            )
            await self.queue.backend.fail(self.job.id, str(exc_val), retry=False)
        else:
            self.result = JobResult(
                job_id=self.job.id,
                status=JobStatus.COMPLETED,
                started_at=self._start_time,
                completed_at=completed_at,
                duration_seconds=duration,
            )
            await self.queue.backend.complete(self.job.id, self.result)


async def run_job(job: Job, handler: Callable[..., Any]) -> JobResult:
    """Run a job with a handler function."""
    queue = get_queue()
    async with JobContext(job, queue) as ctx:
        output = await handler(job.payload)
    assert ctx.result is not None
    if ctx.result is not None and ctx.result.status == JobStatus.COMPLETED:
        ctx.result.output = output
    return ctx.result


# Worker base class
class BaseWorker:
    """Base class for queue workers."""
    
    def __init__(self, queue: UnifiedQueue, worker_id: str = "", max_jobs: int = 1):
        self.queue = queue
        self.worker_id = worker_id or f"worker-{uuid.uuid4().hex[:8]}"
        self.max_jobs = max_jobs
        self._running = False
        self._handlers: Dict[str, Callable[..., Any]] = {}

    def register_handler(
        self, job_name: str, handler: Callable[..., Any]
    ) -> None:
        self._handlers[job_name] = handler
    
    async def start(self) -> None:
        self._running = True
        while self._running:
            try:
                jobs = await self.queue.backend.dequeue(self.worker_id, self.max_jobs)
                for job in jobs:
                    await self._process_job(job)
                if not jobs:
                    await asyncio.sleep(0.05)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Worker error: {e}")
                await asyncio.sleep(1)
    
    async def _process_job(self, job: Job) -> None:
        handler = self._handlers.get(job.name)
        if not handler:
            logger.warning(f"No handler for job: {job.name}")
            await self.queue.backend.fail(job.id, f"No handler for {job.name}")
            return
        
        try:
            result = await handler(job.payload)
            await self.queue.backend.complete(job.id, JobResult(
                job_id=job.id,
                status=JobStatus.COMPLETED,
                output=result,
                completed_at=datetime.utcnow(),
            ))
        except Exception as e:
            logger.error(f"Job {job.id} failed: {e}")
            await self.queue.backend.fail(job.id, str(e), retry=True)
    
    async def stop(self) -> None:
        self._running = False


# Global job registry
_job_registry: Optional[JobRegistry] = None


def get_job_registry() -> JobRegistry:
    global _job_registry
    if _job_registry is None:
        _job_registry = JobRegistry()
    return _job_registry


def register_job(name: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorator to register a job handler."""
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        registry = get_job_registry()
        registry.register(name, func)
        return func
    return decorator


__all__ = [
    'JobStatus',
    'JobPriority',
    'Job',
    'JobResult',
    'QueueBackend',
    'QueueConfig',
    'UnifiedQueue',
    'BaseWorker',
    'JobRegistry',
    'JobContext',
    'get_queue',
    'set_queue',
    'enqueue_job',
    'wait_for_job',
    'run_job',
    'get_job_registry',
    'register_job',
]