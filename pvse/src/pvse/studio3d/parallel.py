"""Process-pool helper for rendering frame ranges across CPU cores."""

from __future__ import annotations

import multiprocessing
import os
import sys
from collections import deque
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from typing import Any, Callable, Iterator, Optional, Sequence, Tuple


class ParallelUnavailable(RuntimeError):
    """The process pool could not be started; the caller should render serially."""


def default_worker_count() -> int:
    raw = os.environ.get("PVSE_RENDER_WORKERS")
    if raw:
        try:
            return max(1, int(raw))
        except ValueError:
            pass
    return max(1, min(8, os.cpu_count() or 1))


def _main_is_importable() -> bool:
    main = sys.modules.get("__main__")
    path = getattr(main, "__file__", None)
    return bool(path) and not str(path).startswith("<") and os.path.exists(str(path))


def _mp_context() -> Any:
    if sys.platform == "win32":
        if not _main_is_importable():
            raise ParallelUnavailable("the main module cannot be imported by worker processes")
        return multiprocessing.get_context("spawn")
    if _main_is_importable():
        return multiprocessing.get_context("forkserver")
    try:
        return multiprocessing.get_context("fork")
    except ValueError as exc:
        raise ParallelUnavailable(str(exc)) from exc


def frames_per_chunk(width: int, height: int) -> int:
    return max(1, min(16, 2_000_000 // max(1, width * height)))


def run_parallel(
    tasks: Sequence[Any],
    worker_fn: Callable[[Any], Any],
    init_fn: Optional[Callable[..., None]],
    init_args: Tuple[Any, ...],
    should_cancel: Optional[Callable[[], bool]] = None,
    workers: Optional[int] = None,
) -> Iterator[Tuple[Any, Any]]:
    """Run worker_fn over tasks in a process pool, yielding (task, result) in task order.

    init_fn receives init_args followed by a multiprocessing.Event that workers check
    to stop early; worker_fn must read it from the module-level state init_fn sets.
    """
    count = max(1, workers or default_worker_count())
    context = _mp_context()
    cancel_event = context.Event()
    try:
        pool = ProcessPoolExecutor(
            max_workers=count,
            mp_context=context,
            initializer=init_fn,
            initargs=tuple(init_args) + (cancel_event,),
        )
    except (OSError, ValueError, NotImplementedError) as exc:
        raise ParallelUnavailable(str(exc)) from exc
    pool_errors = (EOFError, OSError, ConnectionError, ValueError, BrokenProcessPool)
    try:
        pending: deque[Any] = deque()
        queue = iter(tasks)
        delivered = 0

        def fill() -> None:
            while len(pending) < count * 2:
                try:
                    task = next(queue)
                except StopIteration:
                    return
                pending.append((task, pool.submit(worker_fn, task)))

        try:
            fill()
        except pool_errors as exc:
            raise ParallelUnavailable(str(exc)) from exc
        while pending:
            if should_cancel is not None and should_cancel():
                cancel_event.set()
                for _, future in pending:
                    future.cancel()
                raise RuntimeError("Render cancelled")
            task, future = pending[0]
            done, _ = wait([future], timeout=0.25, return_when=FIRST_COMPLETED)
            if not done:
                continue
            pending.popleft()
            try:
                result = future.result()
            except pool_errors as exc:
                if delivered == 0:
                    raise ParallelUnavailable(str(exc)) from exc
                raise RuntimeError(f"A render worker stopped unexpectedly: {exc}") from exc
            delivered += 1
            yield task, result
            try:
                fill()
            except pool_errors as exc:
                raise RuntimeError(f"A render worker stopped unexpectedly: {exc}") from exc
    finally:
        cancel_event.set()
        try:
            pool.shutdown(wait=True, cancel_futures=True)
        except (EOFError, OSError, BrokenProcessPool):
            pass
