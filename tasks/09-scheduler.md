# Task 09: Independent Task Scheduler with Overlap Protection

## Objective
Implement the bounded thread-safe scheduler supporting independent task intervals (`seconds|minutes|hours|days`), overlap protection (`skip`, `coalesce`, `queue_one`), and global concurrency limits, plus unit tests.

## Exact Files
1. `src/opnsense/scripts/OPNsense/Aili/engine/scheduler.py`
2. `tests/test_scheduler.py`

## Contracts
- `engine/scheduler.py`:
  - `@dataclass class ScheduledTask`:
    - `name: str`
    - `interval_seconds: int`
    - `func: Callable[[], object]`
    - `overlap_policy: str = "skip"` (`skip|coalesce|queue_one`)
    - `max_runtime_seconds: int = 120`
  - `class TaskScheduler`:
    - `__init__(self, max_concurrency: int = 2)`
    - `add_task(self, task: ScheduledTask) -> None`
    - `tick(self, now: float | None = None) -> list[str]` — starts any due tasks respecting overlap policy and `max_concurrency`, returning list of task names launched.
    - `wait_idle(self, timeout: float = 5.0) -> bool` — waits for running workers to finish.
    - `get_status(self) -> dict[str, dict]` — per-task `running`, `queued`, `run_count`, `skipped_count`, `error_count`, `last_run`, `last_duration`, `last_error`.
    - `shutdown(self, timeout: float = 5.0) -> None`
  - Overlap semantics:
    - `skip`: if task is currently running when due, increment `skipped_count` and do not run or queue.
    - `coalesce`: if task is currently running when due, mark one coalesced pending run (multiple overdue ticks collapse into 1 follow-up).
    - `queue_one`: if task is currently running when due, enqueue at most 1 follow-up run (further ticks increment `skipped_count`).
  - Task exceptions are isolated (logged into `last_error` / `error_count`, never crash the scheduler).

## Rules & Edge Cases
- Pure Python stdlib only (`threading`, `time`, `dataclasses`, `concurrent.futures`).
- Must prevent overlapping runs even at short intervals (e.g., 1–5 seconds).
- Must enforce `global max_concurrency` across all tasks.

## Out of Scope
- Daemon main loop and signal handling (Task 10).

## Verification Command
`python -m unittest tests.test_scheduler -v`
