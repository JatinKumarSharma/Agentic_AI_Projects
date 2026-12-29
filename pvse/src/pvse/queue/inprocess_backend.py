"""In-Process Queue Backend - For development and testing."""

import asyncio
import heapq
import logging
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Set, Tuple
from asyncio import PriorityQueue

from pvse.queue.unified import (
    QueueBackend, Job, JobResult, JobStatus, JobPriority, QueueConfig,
)

logger = logging.getLogger(__name__)


@dataclass
class ScheduledJob:
    """Job with scheduling info for priority queue."""
    priority: int  # Negative for max-heap
    scheduled_at: datetime
    job: Job
    sequence: int = 0  # For tiebreaking
    
    def __lt__(self, other: 'ScheduledJob') -> bool:
        if self.priority != other.priority:
            return self.priority < other.priority  # Higher priority first
        if self.scheduled_at != other.scheduled_at:
            return self.scheduled_at < other.scheduled_at
        return self.sequence < other.sequence


class InProcessBackend(QueueBackend):
    """In-process queue backend for development and testing."""
    
    name = "inprocess"
    
    def __init__(self, config: Optional[QueueConfig] = None):
        self.config = config or QueueConfig()
        self._queue: "asyncio.PriorityQueue[Any]" = PriorityQueue()
        self._jobs: Dict[str, Job] = {}
        self._results: Dict[str, JobResult] = {}
        self._scheduled: List[Tuple[datetime, int, str]] = []  # heap of (scheduled_at, sequence, job_id)
        self._running: Dict[str, Job] = {}
        self._workers: Set[str] = set()
        self._sequence = 0
        self._shutdown = False
        self._scheduler_task: Optional[asyncio.Task[None]] = None
        self._worker_semaphore: Optional[asyncio.Semaphore] = None
    
    async def initialize(self) -> None:
        self._worker_semaphore = asyncio.Semaphore(self.config.max_workers)
        self._shutdown = False
        self._scheduler_task = asyncio.create_task(self._scheduler_loop())
        logger.info(f"InProcessBackend initialized with {self.config.max_workers} workers")
    
    async def shutdown(self) -> None:
        self._shutdown = True
        if self._scheduler_task:
            self._scheduler_task.cancel()
            try:
                await self._scheduler_task
            except asyncio.CancelledError:
                pass
        
        # Cancel running jobs
        for job in list(self._running.values()):
            if isinstance(job, asyncio.Task):
                job.cancel()
        self._running.clear()
        
        # running jobs were cleared above
        
        logger.info("InProcessBackend shutdown complete")
    
    async def _scheduler_loop(self) -> None:
        """Background task to move scheduled jobs to ready queue."""
        while not self._shutdown:
            try:
                now = datetime.utcnow()
                
                # Move scheduled jobs to ready queue
                while self._scheduled and self._scheduled[0][0] <= now:
                    _, _, job_id = heapq.heappop(self._scheduled)
                    job = self._jobs.pop(job_id, None)
                    if job:
                        await self._enqueue_ready(job)
                
                await asyncio.sleep(0.1)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Scheduler error: {e}")
                await asyncio.sleep(1)
    
    async def _enqueue_ready(self, job: Job) -> None:
        """Add job to ready queue with priority."""
        self._sequence += 1
        priority = -job.priority.value  # Negative for max-heap
        scheduled_job = ScheduledJob(
            priority=priority,
            scheduled_at=datetime.utcnow(),
            job=job,
            sequence=self._sequence,
        )
        heapq.heappush(self._scheduled, (datetime.utcnow(), self._sequence, job.id))
        self._jobs[job.id] = job
        logger.debug(f"Enqueued job {job.id} ({job.name}) with priority {job.priority}")
    
    async def enqueue(self, job: Job) -> str:
        if job.scheduled_at and job.scheduled_at > datetime.utcnow():
            # Schedule for later
            heapq.heappush(self._scheduled, (job.scheduled_at, self._sequence, job.id))
            self._sequence += 1
            self._jobs[job.id] = job
            logger.debug(f"Scheduled job {job.id} for {job.scheduled_at}")
        else:
            await self._enqueue_ready(job)
        return job.id
    
    async def dequeue(self, worker_id: str, max_jobs: int = 1) -> List[Job]:
        """Dequeue jobs for a worker."""
        self._workers.add(worker_id)
        jobs = []
        
        for _ in range(min(max_jobs, self.config.max_workers)):
            try:
                # Get highest priority job whose scheduled time has arrived
                if self._scheduled:
                    scheduled_at, _, job_id = self._scheduled[0]
                    if scheduled_at > datetime.utcnow():
                        break
                    heapq.heappop(self._scheduled)
                    job = self._jobs.pop(job_id, None)
                    if job:
                        jobs.append(job)
                        self._running[job.id] = job
            except IndexError:
                break
        
        return jobs
    
    async def complete(self, job_id: str, result: JobResult) -> bool:
        self._running.pop(job_id, None)
        self._results[job_id] = result
        logger.debug(f"Job {job_id} completed with status {result.status}")
        return True
    
    async def fail(self, job_id: str, error: str, retry: bool = True) -> bool:
        job = None
        # Check if job is in scheduled queue
        for i, (_, _, jid) in enumerate(self._scheduled):
            if jid == job_id:
                _, _, job_id = self._scheduled.pop(i)
                heapq.heapify(self._scheduled)
                job = self._jobs.pop(job_id)
                break
        
        if not job:
            job = self._running.pop(job_id, None)
        if not job:
            return False
        
        if retry and job.retries > 0:
            # Schedule retry with exponential backoff
            job.retries -= 1
            delay = min(job.retry_delay * (2 ** (3 - job.retries)), job.max_retry_delay)
            job.scheduled_at = datetime.utcnow() + timedelta(seconds=delay)
            await self.enqueue(job)
            logger.info(f"Job {job_id} scheduled for retry in {delay}s (retries left: {job.retries})")
        else:
            # Mark as failed
            result = JobResult(
                job_id=job_id,
                status=JobStatus.FAILED,
                error=error,
                completed_at=datetime.utcnow(),
            )
            self._results[job_id] = result
            logger.warning(f"Job {job_id} failed permanently: {error}")
        
        return True
    
    async def get_result(self, job_id: str) -> Optional[JobResult]:
        return self._results.get(job_id)
    
    async def get_status(self, job_id: str) -> Optional[JobStatus]:
        # Check results first
        if job_id in self._results:
            return self._results[job_id].status
        
        # Check if scheduled
        for _, _, jid in self._scheduled:
            if jid == job_id:
                return JobStatus.QUEUED
        
        # Check if running (in workers)
        # This is a simplification - real implementation would track running jobs
        return None
    
    async def cancel(self, job_id: str) -> bool:
        # Remove from scheduled queue
        for i, (_, _, jid) in enumerate(self._scheduled):
            if jid == job_id:
                self._scheduled.pop(i)
                heapq.heapify(self._scheduled)
                job = self._jobs.pop(job_id, None)
                if job:
                    result = JobResult(
                        job_id=job_id,
                        status=JobStatus.CANCELLED,
                        completed_at=datetime.utcnow(),
                    )
                    self._results[job_id] = result
                    return True
        return False
    
    async def requeue(self, job_id: str) -> bool:
        result = self._results.pop(job_id, None)
        if result:
            job = Job(
                id=job_id,
                name=result.metadata.get("job_name", "requeued"),
                payload=result.output or {},
            )
            await self.enqueue(job)
            return True
        return False
    
    async def get_queue_stats(self) -> Dict[str, Any]:
        queued = len(self._scheduled)
        running = len(self._running)
        completed = sum(1 for r in self._results.values() if r.status == JobStatus.COMPLETED)
        failed = sum(1 for r in self._results.values() if r.status == JobStatus.FAILED)
        
        return {
            "backend": self.name,
            "queued": queued,
            "running": running,
            "completed": completed,
            "failed": failed,
            "workers": len(self._workers),
            "max_workers": self.config.max_workers,
        }
    
    async def health_check(self) -> bool:
        return not self._shutdown


# Alias for backwards compatibility
InProcessBackend = InProcessBackend

__all__ = ['InProcessBackend']