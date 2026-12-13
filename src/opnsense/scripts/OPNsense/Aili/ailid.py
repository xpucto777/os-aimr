#!/usr/bin/env python3
"""OPNsense AI Log Intelligence daemon (strictly read-only, unprivileged)."""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

# Support both direct script execution and package import.
if __package__ in (None, ""):
    import config as _config_mod
    import egress_guard as _egress_mod
    from collector import log_collector as _collector_mod
    from engine import recommender as _rec_mod
    from engine import report_writer as _rw_mod
    from engine import scheduler as _sched_mod
    from llm import ollama_client as _ollama_mod
    from notify import stubs as _notify_mod
    from pipeline import normalizer as _norm_mod
    from pipeline import prompt_framing as _frame_mod
    from rules import deterministic_rules as _rules_mod
else:
    from . import config as _config_mod
    from . import egress_guard as _egress_mod
    from .collector import log_collector as _collector_mod
    from .engine import recommender as _rec_mod
    from .engine import report_writer as _rw_mod
    from .engine import scheduler as _sched_mod
    from .llm import ollama_client as _ollama_mod
    from .notify import stubs as _notify_mod
    from .pipeline import normalizer as _norm_mod
    from .pipeline import prompt_framing as _frame_mod
    from .rules import deterministic_rules as _rules_mod


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _report_id(prefix: str) -> str:
    return f"{prefix}_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"


def _atomic_write_json(path: str, payload: dict) -> None:
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, mode=0o750, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(dir=directory, prefix=".status-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
        os.chmod(tmp_path, 0o640)
        os.replace(tmp_path, path)
    except OSError:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise


def _event_to_dict(ev: _norm_mod.NormalizedEvent) -> dict:
    return {
        "event_id": ev.event_id,
        "source": ev.source,
        "timestamp": ev.timestamp,
        "host": ev.host,
        "app": ev.app,
        "severity": ev.severity,
        "message": ev.message,
        "raw_ref": ev.raw_ref,
        "count": ev.count,
        "redactions": ev.redactions,
        "metadata": ev.metadata,
    }


class AiliDaemon:
    """Coordinates read-only collection, rules, optional local LLM, and reports."""

    def __init__(self, cfg: _config_mod.AiliConfig) -> None:
        self.cfg = cfg
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._recent_events: list[dict] = []
        self._recent_alerts: list[dict] = []
        self._ollama_status = "disabled"

        os.makedirs(cfg.db_dir, mode=0o750, exist_ok=True)
        _rw_mod.ensure_report_dirs(cfg.report_dir)

        self.egress = _egress_mod.EgressGuard(cfg.egress_mode, cfg.allowed_endpoints)
        ckpt_path = os.path.join(cfg.db_dir, "checkpoints.json")
        self.collector = _collector_mod.LogCollector(ckpt_path)
        self.collector.load_checkpoints()
        self.rules = _rules_mod.DeterministicRulesEngine(cooldown_seconds=300)
        self.notifiers = _notify_mod.get_default_notifiers()

        self.ollama: _ollama_mod.OllamaClient | None = None
        if cfg.ollama_url and cfg.egress_mode != "offline":
            candidate = _ollama_mod.OllamaClient(
                base_url=cfg.ollama_url,
                model=cfg.ollama_model,
                egress_guard=self.egress,
                timeout_seconds=cfg.ollama_timeout_seconds,
            )
            if self.egress.is_allowed(f"{cfg.ollama_url.rstrip('/')}/api/chat"):
                self.ollama = candidate
                self._ollama_status = "configured"
            else:
                self._ollama_status = "blocked_by_egress_guard"

        self.scheduler = _sched_mod.TaskScheduler(max_concurrency=cfg.global_concurrency)
        self._register_tasks()

    def _sched_seconds(self, name: str, default_seconds: int) -> tuple[int, str]:
        sc = self.cfg.schedules.get(name)
        if sc is None:
            return default_seconds, "skip"
        try:
            return sc.to_seconds(), sc.overlap_policy
        except ValueError:
            return default_seconds, "skip"

    def _register_tasks(self) -> None:
        c_sec, c_ov = self._sched_seconds("collect", 60)
        sec_sec, sec_ov = self._sched_seconds("security", 300)
        sys_sec, sys_ov = self._sched_seconds("system", 300)
        sum_sec, sum_ov = self._sched_seconds("summary", 900)
        rec_sec, rec_ov = self._sched_seconds("recommendations", 1800)

        self.scheduler.add_task(_sched_mod.ScheduledTask("collect_and_alert", c_sec, self.task_collect_and_alert, c_ov))
        self.scheduler.add_task(_sched_mod.ScheduledTask("security_report", sec_sec, self.task_security_report, sec_ov))
        self.scheduler.add_task(_sched_mod.ScheduledTask("system_report", sys_sec, self.task_system_report, sys_ov))
        self.scheduler.add_task(_sched_mod.ScheduledTask("summary_report", sum_sec, self.task_summary_report, sum_ov))
        self.scheduler.add_task(_sched_mod.ScheduledTask("recommendations", rec_sec, self.task_recommendations, rec_ov))

    def _resolve_sources(self) -> dict[str, str]:
        resolved: dict[str, str] = {}
        for name, pattern in self.cfg.log_sources.items():
            path = _collector_mod.resolve_latest_path(pattern)
            if path:
                resolved[name] = path
        return resolved

    def task_collect_and_alert(self) -> dict:
        sources = self._resolve_sources()
        raw_lines = self.collector.poll_all(sources)
        self.collector.save_checkpoints()

        normalized = [
            _norm_mod.normalize_line(
                line.source,
                line.raw,
                f"{line.path}:{line.line_no}",
                line.collected_at,
            )
            for line in raw_lines
        ]
        deduped = _norm_mod.deduplicate_events(normalized, max_events=500)
        event_dicts = [_event_to_dict(ev) for ev in deduped]
        alerts = self.rules.evaluate(event_dicts)
        alert_dicts = [a.to_dict() for a in alerts]

        with self._lock:
            self._recent_events = (self._recent_events + event_dicts)[-500:]
            if alert_dicts:
                self._recent_alerts = (self._recent_alerts + alert_dicts)[-100:]

        if alert_dicts:
            for a in alert_dicts:
                for notifier in self.notifiers:
                    notifier.send(a)
            payload = {
                "generated_at": _utc_now(),
                "severity": "critical" if any(a["severity"] == "critical" for a in alert_dicts) else "high",
                "summary": f"Deterministic rules triggered {len(alert_dicts)} alert(s).",
                "analysis_mode": "deterministic",
                "alerts": alert_dicts,
                "findings": [],
                "recommendations": [],
            }
            _rw_mod.write_atomic_report(self.cfg.report_dir, "alerts", _report_id("alerts"), payload)

        state_path = os.path.join(self.cfg.db_dir, "state.json")
        _atomic_write_json(
            state_path,
            {
                "updated_at": _utc_now(),
                "resolved_sources": sorted(sources.keys()),
                "collected_lines": len(raw_lines),
                "deduped_events": len(deduped),
                "alerts_triggered": len(alert_dicts),
            },
        )
        return {"lines": len(raw_lines), "alerts": len(alert_dicts)}

    def _build_category_report(self, category: str, sources_filter: set[str] | None) -> dict:
        with self._lock:
            events = [
                e for e in self._recent_events
                if sources_filter is None or e.get("source") in sources_filter
            ]
            alerts = [
                a for a in self._recent_alerts
                if category == "summary" or a.get("category") == category
            ]

        framed = _frame_mod.build_bounded_prompt(
            events,
            max_context_bytes=self.cfg.max_context_bytes,
            task_label=category,
        )
        analysis_mode = "deterministic"
        summary = f"Observed {len(events)} deduplicated event(s) and {len(alerts)} alert(s) in '{category}'."
        severity = "info"
        if any(a.get("severity") == "critical" for a in alerts):
            severity = "critical"
        elif any(a.get("severity") == "high" for a in alerts):
            severity = "high"
        elif alerts:
            severity = "medium"
        findings: list[dict] = []
        recommendations: list[str] = []

        if self.ollama is not None and events:
            try:
                llm_out = self.ollama.analyze(str(framed["system"]), str(framed["user"]))
                summary = llm_out["summary"]
                severity = llm_out["severity"]
                findings = llm_out["findings"]
                recommendations = llm_out["recommendations"]
                analysis_mode = "ollama_enriched"
                self._ollama_status = "ok"
            except _ollama_mod.OllamaError as exc:
                self._ollama_status = f"fallback: {exc}"

        payload = {
            "generated_at": _utc_now(),
            "severity": severity,
            "summary": summary,
            "analysis_mode": analysis_mode,
            "event_count": len(events),
            "prompt_injection_flags": framed["injection_flags"],
            "alerts": alerts[-25:],
            "findings": findings,
            "recommendations": recommendations,
        }
        _rw_mod.write_atomic_report(self.cfg.report_dir, category, _report_id(category), payload)
        return payload

    def task_security_report(self) -> dict:
        return self._build_category_report("security", {"audit", "filter", "suricata"})

    def task_system_report(self) -> dict:
        return self._build_category_report("system", {"system", "configd", "resolver", "lighttpd"})

    def task_summary_report(self) -> dict:
        res = self._build_category_report("summary", None)
        _rw_mod.apply_retention(
            self.cfg.report_dir,
            max_age_days=self.cfg.retention_days,
            max_reports_per_category=self.cfg.max_reports_per_category,
        )
        return res

    def task_recommendations(self) -> dict:
        payload = _rec_mod.generate_recommendations(self.cfg.report_dir)
        _rw_mod.write_atomic_report(self.cfg.report_dir, "recommendations", _report_id("rec"), payload)
        return payload

    def write_status(self) -> dict:
        status = {
            "pid": os.getpid(),
            "running": True,
            "egress_mode": self.cfg.egress_mode,
            "ollama_status": self._ollama_status,
            "last_tick": _utc_now(),
            "scheduler": self.scheduler.get_status(),
        }
        _atomic_write_json(os.path.join(self.cfg.db_dir, "status.json"), status)
        return status

    def run_once(self) -> dict:
        collect_res = self.task_collect_and_alert()
        self.task_security_report()
        self.task_system_report()
        self.task_summary_report()
        rec_res = self.task_recommendations()
        status = self.write_status()
        self.scheduler.shutdown(timeout=2.0)
        return {
            "status": "ok",
            "egress_mode": self.cfg.egress_mode,
            "ollama_status": self._ollama_status,
            "collect": collect_res,
            "recommendations": len(rec_res.get("recommendations", [])),
            "last_tick": status["last_tick"],
        }

    def run_forever(self) -> None:
        def _handle_stop(_signum: int, _frame: object) -> None:
            self._stop_event.set()

        signal.signal(signal.SIGTERM, _handle_stop)
        signal.signal(signal.SIGINT, _handle_stop)

        try:
            while not self._stop_event.is_set():
                self.scheduler.tick()
                self.write_status()
                self._stop_event.wait(timeout=1.0)
        finally:
            self.scheduler.shutdown(timeout=5.0)
            status = self.write_status()
            status["running"] = False
            _atomic_write_json(os.path.join(self.cfg.db_dir, "status.json"), status)


def run_once(config_path: str = _config_mod.DEFAULT_CONFIG_PATH) -> dict:
    cfg = _config_mod.load_config(config_path)
    return AiliDaemon(cfg).run_once()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OPNsense AI Log Intelligence daemon")
    parser.add_argument("--config", default=_config_mod.DEFAULT_CONFIG_PATH)
    parser.add_argument("--once", action="store_true", help="Run one cycle across all tasks and exit")
    args = parser.parse_args(argv)

    cfg = _config_mod.load_config(args.config)
    daemon = AiliDaemon(cfg)
    if args.once:
        result = daemon.run_once()
        print(json.dumps(result))
        return 0
    daemon.run_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
