"""Thread-safe task scheduler with overlap protection and concurrency cap."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass


@dataclass
class ScheduledTask:
    name: str
    interval_seconds: int
    func: Callable[[], object]
    overlap_policy: str = "skip"  # skip | coalesce | queue_one
    max_runtime_seconds: int = 120


@dataclass
class _TaskState:
    task: ScheduledTask
    next_due: float
    running: bool = False
    queued: bool = False
    run_count: int = 0
    skipped_count: int = 0
    error_count: int = 0
    last_run: float | None = None
    last_duration: float = 0.0
    last_error: str = ""


class TaskScheduler:
    """Runs independent tasks on configurable intervals without overlapping."""

    def __init__(self, max_concurrency: int = 2) -> None:
        self.max_concurrency = max(1, int(max_concurrency))
        self._lock = threading.Lock()
        self._states: dict[str, _TaskState] = {}
        self._active_workers = 0
        self._executor = ThreadPoolExecutor(max_workers=self.max_concurrency, thread_name_prefix="aili-sched")
        self._shutdown = False

    def add_task(self, task: ScheduledTask) -> None:
        policy = task.overlap_policy if task.overlap_policy in ("skip", "coalesce", "queue_one") else "skip"
        interval = max(1, int(task.interval_seconds))
        normalized = ScheduledTask(
            name=task.name,
            interval_seconds=interval,
            func=task.func,
            overlap_policy=policy,
            max_runtime_seconds=max(1, int(task.max_runtime_seconds)),
        )
        with self._lock:
            self._states[normalized.name] = _TaskState(task=normalized, next_due=0.0)

    def _run_wrapper(self, name: str) -> None:
        start = time.monotonic()
        err = ""
        try:
            with self._lock:
                func = self._states[name].task.func
            func()
        except Exception as exc:  # isolate task failures
            err = f"{type(exc).__name__}: {exc}"
        finally:
            duration = time.monotonic() - start
            should_relaunch = False
            with self._lock:
                st = self._states[name]
                st.run_count += 1
                st.last_run = time.time()
                st.last_duration = round(duration, 4)
                if err:
                    st.error_count += 1
                    st.last_error = err
                if st.queued and not self._shutdown:
                    st.queued = False
                    should_relaunch = True
                else:
                    st.running = False
                    self._active_workers -= 1
            if should_relaunch:
                self._executor.submit(self._run_wrapper, name)

    def tick(self, now: float | None = None) -> list[str]:
        """Launch due tasks respecting overlap policy and global max_concurrency."""
        ts = time.monotonic() if now is None else float(now)
        launched: list[str] = []
        to_submit: list[str] = []

        with self._lock:
            if self._shutdown:
                return []
            for name, st in self._states.items():
                if ts < st.next_due:
                    continue
                if st.running:
                    if st.task.overlap_policy == "skip":
                        st.skipped_count += 1
                    elif st.task.overlap_policy == "coalesce":
                        st.queued = True
                    elif st.task.overlap_policy == "queue_one":
                        if not st.queued:
                            st.queued = True
                        else:
                            st.skipped_count += 1
                    st.next_due = ts + st.task.interval_seconds
                    continue

                if self._active_workers >= self.max_concurrency:
                    st.skipped_count += 1
                    continue

                st.running = True
                st.next_due = ts + st.task.interval_seconds
                self._active_workers += 1
                to_submit.append(name)
                launched.append(name)

        for name in to_submit:
            self._executor.submit(self._run_wrapper, name)
        return launched

    def wait_idle(self, timeout: float = 5.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self._lock:
                if self._active_workers == 0:
                    return True
            time.sleep(0.02)
        with self._lock:
            return self._active_workers == 0

    def get_status(self) -> dict[str, dict]:
        with self._lock:
            return {
                name: {
                    "interval_seconds": st.task.interval_seconds,
                    "overlap_policy": st.task.overlap_policy,
                    "running": st.running,
                    "queued": st.queued,
                    "run_count": st.run_count,
                    "skipped_count": st.skipped_count,
                    "error_count": st.error_count,
                    "last_run": st.last_run,
                    "last_duration": st.last_duration,
                    "last_error": st.last_error,
                }
                for name, st in self._states.items()
            }

    def shutdown(self, timeout: float = 5.0) -> None:
        with self._lock:
            self._shutdown = True
        self.wait_idle(timeout=timeout)
        self._executor.shutdown(wait=False)
