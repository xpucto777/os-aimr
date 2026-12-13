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
from datetime import datetime, timezone

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

if __package__ in (None, ""):
    import config as _config_mod
    import egress_guard as _egress_mod
    from collector import log_collector as _collector_mod
    from engine import alert_engine as _alert_mod
    from engine import recommender as _rec_mod
    from engine import report_writer as _rw_mod
    from engine import scheduler as _sched_mod
    from engine import state_store as _state_mod
    from llm import base as _llm_base_mod
    from llm import factory as _llm_factory_mod
    from notify import router as _router_mod
    from pipeline import normalizer as _norm_mod
    from pipeline import prompt_framing as _frame_mod
    from rules import deterministic_rules as _rules_mod
else:
    from . import config as _config_mod
    from . import egress_guard as _egress_mod
    from .collector import log_collector as _collector_mod
    from .engine import alert_engine as _alert_mod
    from .engine import recommender as _rec_mod
    from .engine import report_writer as _rw_mod
    from .engine import scheduler as _sched_mod
    from .engine import state_store as _state_mod
    from .llm import base as _llm_base_mod
    from .llm import factory as _llm_factory_mod
    from .notify import router as _router_mod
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


class AimrDaemon:
    """Coordinates read-only collection, deterministic alerts, multi-LLM, reports, and notifications."""

    def __init__(self, cfg: _config_mod.AimrConfig, secrets: dict[str, str] | None = None) -> None:
        self.cfg = cfg
        self.secrets = secrets if secrets is not None else _config_mod.load_secrets()
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._recent_events: list[dict] = []
        self._recent_alerts: list[dict] = []
        self._collection_gaps: list[dict] = []
        self._active_sources: list[str] = []
        self._llm_status = "disabled"

        os.makedirs(cfg.db_dir, mode=0o750, exist_ok=True)
        _rw_mod.ensure_report_dirs(cfg.report_dir)

        self.state = _state_mod.StateStore(cfg.db_dir)
        self.egress = _egress_mod.EgressGuard(cfg.egress_mode, cfg.allowed_endpoints)
        self.router = _router_mod.NotificationRouter(cfg, self.secrets, self.egress, self.state)
        self.alert_engine = _alert_mod.AlertEngine(self.state, self.router, cooldown_seconds=300)

        ckpt_path = os.path.join(cfg.db_dir, "checkpoints.json")
        self.collector = _collector_mod.LogCollector(ckpt_path)
        self.collector.load_checkpoints()
        self.prompts = _frame_mod.load_prompts(cfg.prompts_path)
        self.rules = _rules_mod.DeterministicRulesEngine(cooldown_seconds=300)

        if cfg.llm_profiles and cfg.egress_mode != "offline":
            self._llm_status = "configured"
        elif cfg.llm_profiles and cfg.egress_mode == "offline":
            self._llm_status = "blocked_by_egress_guard"

        self.scheduler = _sched_mod.TaskScheduler(max_concurrency=cfg.global_concurrency)
        self._register_tasks()

    def _sched_cfg(self, name: str, default_seconds: int) -> tuple[int, str, int]:
        sc = self.cfg.schedules.get(name)
        if sc is None:
            return default_seconds, "skip", 120
        try:
            return sc.to_seconds(), sc.overlap_policy, sc.max_runtime_sec
        except ValueError:
            return default_seconds, "skip", 120

    def _register_tasks(self) -> None:
        task_defs = (
            ("collect_and_alert", "collect", 60, self.task_collect_and_alert),
            ("system_report", "system", 300, self.task_system_report),
            ("security_report", "security", 300, self.task_security_report),
            ("nginx_report", "nginx", 600, self.task_nginx_report),
            ("summary_system_report", "summary_system", 21600, self.task_summary_system_report),
            ("summary_security_report", "summary_security", 21600, self.task_summary_security_report),
            ("daily_report", "daily", 86400, self.task_daily_report),
            ("weekly_report", "weekly", 604800, self.task_weekly_report),
            ("recommendations", "recommendations", 1800, self.task_recommendations),
        )
        for task_name, cfg_key, default_sec, fn in task_defs:
            sc = self.cfg.schedules.get(cfg_key)
            if sc is not None and not sc.enabled:
                continue
            sec, ov, max_rt = self._sched_cfg(cfg_key, default_sec)
            self.scheduler.add_task(_sched_mod.ScheduledTask(task_name, sec, fn, ov, max_rt))

    def _resolve_sources(self) -> tuple[dict[str, str], list[dict]]:
        resolved: dict[str, str] = {}
        gaps: list[dict] = []
        sources_cfg = self.cfg.log_sources or _config_mod.DEFAULT_LOG_SOURCES
        for name, pattern in sources_cfg.items():
            path = _collector_mod.resolve_latest_path(pattern)
            if path:
                resolved[name] = path
            else:
                gaps.append({"source": name, "status": "source_unavailable", "reason": "no matching readable file"})
        return resolved, gaps

    def task_collect_and_alert(self) -> dict:
        sources, gaps = self._resolve_sources()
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
        deduped = _norm_mod.deduplicate_events(normalized, max_events=self.cfg.batch_size)
        event_dicts = [_event_to_dict(ev) for ev in deduped]
        raw_alerts = [a.to_dict() for a in self.rules.evaluate(event_dicts)]
        emitted_alerts = self.alert_engine.process_alerts(raw_alerts) if raw_alerts else []

        with self._lock:
            self._active_sources = sorted(sources.keys())
            self._collection_gaps = gaps
            self._recent_events = (self._recent_events + event_dicts)[-500:]
            if emitted_alerts:
                self._recent_alerts = (self._recent_alerts + emitted_alerts)[-100:]

        if emitted_alerts:
            payload = {
                "severity": "critical" if any(a["severity"] == "critical" for a in emitted_alerts) else "high",
                "summary": f"Deterministic rules triggered {len(emitted_alerts)} alert(s).",
                "sources": {"active": sorted(sources.keys()), "collection_gaps": gaps},
                "execution": {"analysis_mode": "deterministic", "llm_status": self._llm_status, "llm_profile": "", "limitations": []},
                "alerts": emitted_alerts,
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
                "collection_gaps": gaps,
                "collected_lines": len(raw_lines),
                "deduped_events": len(deduped),
                "alerts_triggered": len(emitted_alerts),
            },
        )
        return {"lines": len(raw_lines), "alerts": len(emitted_alerts), "gaps": len(gaps)}

    def _select_profile_id(self, category: str) -> str:
        sc = self.cfg.schedules.get(category)
        if sc and sc.llm_profile and sc.llm_profile in self.cfg.llm_profiles:
            return sc.llm_profile
        for pid, prof in self.cfg.llm_profiles.items():
            if prof.enabled:
                return pid
        return ""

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
            active_src = list(self._active_sources)
            gaps = list(self._collection_gaps)

        framed = _frame_mod.build_bounded_prompt(
            events,
            max_context_bytes=self.cfg.max_context_bytes,
            task_label=category,
            prompts=self.prompts,
        )
        analysis_mode = "deterministic"
        llm_status = self._llm_status
        used_profile = ""
        limitations: list[str] = []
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

        profile_id = self._select_profile_id(category)
        if profile_id and self.cfg.egress_mode != "offline" and events:
            try:
                llm_out, used_profile = _llm_factory_mod.analyze_with_fallback(
                    self.cfg,
                    self.secrets,
                    self.egress,
                    profile_id,
                    str(framed["system"]),
                    str(framed["user"]),
                )
                summary = llm_out["summary"]
                severity = llm_out["severity"]
                findings = [_rw_mod.normalize_finding(f, detection_source="llm") for f in llm_out["findings"]]
                recommendations = llm_out["recommendations"]
                analysis_mode = "llm_enriched"
                llm_status = "ok"
                self._llm_status = "ok"
            except _llm_base_mod.LLMError as exc:
                llm_status = "fallback"
                self._llm_status = f"fallback: {exc}"
                limitations.append(f"LLM unavailable ({exc}); deterministic report emitted.")
        elif not profile_id:
            limitations.append("No active LLM profile configured; deterministic analysis only.")
        elif self.cfg.egress_mode == "offline":
            limitations.append("egress_mode=offline; LLM calls blocked by policy.")

        payload = {
            "generated_at": _utc_now(),
            "severity": severity,
            "summary": summary,
            "analysis_mode": analysis_mode,
            "sources": {"active": active_src, "collection_gaps": gaps},
            "execution": {
                "analysis_mode": analysis_mode,
                "llm_status": llm_status,
                "llm_profile": used_profile,
                "limitations": limitations,
            },
            "event_count": len(events),
            "prompt_injection_flags": framed["injection_flags"],
            "alerts": alerts[-25:],
            "findings": findings,
            "recommendations": recommendations,
        }
        _rw_mod.write_atomic_report(self.cfg.report_dir, category, _report_id(category), payload)
        self.router.dispatch(category, f"{category.title()} Report ({severity})", summary, severity=severity)
        return payload

    def task_security_report(self) -> dict:
        return self._build_category_report("security", {"audit", "filter", "suricata"})

    def task_system_report(self) -> dict:
        return self._build_category_report("system", {"system", "configd", "resolver", "lighttpd"})

    def task_nginx_report(self) -> dict:
        return self._build_category_report("nginx", {"nginx"})

    def task_summary_system_report(self) -> dict:
        return self._build_category_report("summary", {"system", "configd", "resolver", "lighttpd"})

    def task_summary_security_report(self) -> dict:
        return self._build_category_report("summary", {"audit", "filter", "suricata", "nginx"})

    def task_daily_report(self) -> dict:
        return self.task_summary_report()

    def task_weekly_report(self) -> dict:
        return self.task_summary_report()

    def task_summary_report(self) -> dict:
        res = self._build_category_report("summary", None)
        _rw_mod.apply_retention(
            self.cfg.report_dir,
            max_age_days=self.cfg.retention_days,
            max_reports_per_category=self.cfg.max_reports_per_category,
            disk_quota_mb=self.cfg.disk_quota_mb,
        )
        return res

    def task_recommendations(self) -> dict:
        existing_statuses = self.state.get_recommendation_statuses()
        payload = _rec_mod.generate_recommendations(self.cfg.report_dir, existing_statuses=existing_statuses)
        _rw_mod.write_atomic_report(self.cfg.report_dir, "recommendations", _report_id("rec"), payload)
        return payload

    def write_status(self) -> dict:
        status = {
            "pid": os.getpid(),
            "running": True,
            "egress_mode": self.cfg.egress_mode,
            "ollama_status": self._llm_status,
            "llm_status": self._llm_status,
            "active_sources": self._active_sources,
            "collection_gaps": self._collection_gaps,
            "disk_usage": _rw_mod.get_disk_usage(self.cfg.report_dir),
            "last_tick": _utc_now(),
            "scheduler": self.scheduler.get_status(),
        }
        _atomic_write_json(os.path.join(self.cfg.db_dir, "status.json"), status)
        return status

    def run_once(self) -> dict:
        self.state.record_audit("run_once", actor="cli", outcome="started")
        collect_res = self.task_collect_and_alert()
        self.task_security_report()
        self.task_system_report()
        self.task_summary_report()
        rec_res = self.task_recommendations()
        status = self.write_status()
        self.scheduler.shutdown(timeout=2.0)
        self.state.record_audit("run_once", actor="cli", outcome="ok", detail=f"lines={collect_res['lines']}")
        return {
            "status": "ok",
            "egress_mode": self.cfg.egress_mode,
            "ollama_status": self._llm_status,
            "llm_status": self._llm_status,
            "collect": collect_res,
            "recommendations": len(rec_res.get("recommendations", [])),
            "last_tick": status["last_tick"],
        }

    def run_forever(self) -> None:
        def _handle_stop(_signum: int, _frame: object) -> None:
            self._stop_event.set()

        signal.signal(signal.SIGTERM, _handle_stop)
        signal.signal(signal.SIGINT, _handle_stop)
        self.state.record_audit("daemon_start", actor="aimrd", outcome="ok", detail=f"egress={self.cfg.egress_mode}")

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
            self.state.record_audit("daemon_stop", actor="aimrd", outcome="ok")


def run_once(config_path: str = _config_mod.DEFAULT_CONFIG_PATH) -> dict:
    cfg = _config_mod.load_config(config_path)
    return AimrDaemon(cfg).run_once()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OPNsense AI Log Intelligence daemon")
    parser.add_argument("--config", default=_config_mod.DEFAULT_CONFIG_PATH)
    parser.add_argument("--once", action="store_true", help="Run one cycle across all tasks and exit")
    args = parser.parse_args(argv)

    cfg = _config_mod.load_config(args.config)
    daemon = AimrDaemon(cfg)
    if args.once:
        result = daemon.run_once()
        print(json.dumps(result))
        return 0
    daemon.run_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
