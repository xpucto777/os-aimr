"""Unit tests for TaskScheduler overlap protection and concurrency limits."""

import threading
import time
import unittest

from src.opnsense.scripts.OPNsense.Aili.engine.scheduler import ScheduledTask, TaskScheduler


class TestScheduler(unittest.TestCase):
    def test_skip_prevents_overlap_at_short_interval(self) -> None:
        gate = threading.Event()
        active = 0
        max_active = 0
        lock = threading.Lock()

        def slow_job():
            nonlocal active, max_active
            with lock:
                active += 1
                max_active = max(max_active, active)
            gate.wait(timeout=1.0)
            with lock:
                active -= 1

        sched = TaskScheduler(max_concurrency=2)
        sched.add_task(ScheduledTask("short_job", interval_seconds=5, func=slow_job, overlap_policy="skip"))

        self.assertEqual(sched.tick(now=10.0), ["short_job"])
        # Due again while still running -> must skip
        self.assertEqual(sched.tick(now=15.0), [])
        self.assertEqual(sched.tick(now=20.0), [])

        gate.set()
        self.assertTrue(sched.wait_idle(timeout=2.0))
        st = sched.get_status()["short_job"]
        self.assertEqual(max_active, 1)
        self.assertEqual(st["run_count"], 1)
        self.assertEqual(st["skipped_count"], 2)
        sched.shutdown()

    def test_coalesce_runs_exactly_one_followup(self) -> None:
        gate = threading.Event()
        calls = 0
        lock = threading.Lock()

        def job():
            nonlocal calls
            with lock:
                calls += 1
            if calls == 1:
                gate.wait(timeout=1.0)

        sched = TaskScheduler(max_concurrency=1)
        sched.add_task(ScheduledTask("c_job", interval_seconds=5, func=job, overlap_policy="coalesce"))

        sched.tick(now=10.0)
        sched.tick(now=15.0)
        sched.tick(now=20.0)
        gate.set()
        self.assertTrue(sched.wait_idle(timeout=2.0))
        self.assertEqual(calls, 2)
        sched.shutdown()

    def test_task_exception_isolated(self) -> None:
        def boom():
            raise RuntimeError("isolated failure")

        sched = TaskScheduler(max_concurrency=1)
        sched.add_task(ScheduledTask("bad", interval_seconds=5, func=boom))
        sched.tick(now=1.0)
        self.assertTrue(sched.wait_idle(timeout=2.0))
        st = sched.get_status()["bad"]
        self.assertEqual(st["error_count"], 1)
        self.assertIn("isolated failure", st["last_error"])
        sched.shutdown()


if __name__ == "__main__":
    unittest.main()
