#!/usr/bin/env python3
"""Read-only CLI helper invoked by OPNsense configd actions."""

from __future__ import annotations

import argparse
import json
import os
import sys

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

import aimrd as _aimrd_mod
import config as _config_mod
import egress_guard as _egress_mod
from engine import report_writer as _rw_mod
from engine import state_store as _state_mod
from llm import factory as _llm_factory_mod
from pipeline import prompt_framing as _frame_mod
from notify.email_notifier import EmailNotifier
from notify.telegram_notifier import TelegramNotifier
from notify.viber_notifier import ViberNotifier
from notify.whatsapp_notifier import WhatsAppNotifier


def _cmd_status(cfg: _config_mod.AimrConfig) -> int:
    status_path = os.path.join(cfg.db_dir, "status.json")
    data: dict = {
        "running": False,
        "egress_mode": cfg.egress_mode,
        "disk_usage": _rw_mod.get_disk_usage(cfg.report_dir),
    }
    if os.path.isfile(status_path):
        try:
            with open(status_path, "r", encoding="utf-8") as fh:
                loaded = json.load(fh)
            if isinstance(loaded, dict):
                data.update(loaded)
        except (OSError, ValueError):
            pass
    print(json.dumps(data))
    return 0


def _cmd_list_reports(cfg: _config_mod.AimrConfig, category: str, limit: int, severity: str = "", date_prefix: str = "") -> int:
    items = _rw_mod.list_reports(
        cfg.report_dir,
        category,
        limit=max(1, min(200, limit)),
        severity=severity,
        date_prefix=date_prefix,
    )
    print(json.dumps({"category": category, "reports": items}))
    return 0


def _cmd_get_report(cfg: _config_mod.AimrConfig, category: str, report_id: str, fmt: str) -> int:
    if category not in _rw_mod.REPORT_CATEGORIES:
        print(json.dumps({"error": "invalid category"}))
        return 1
    if fmt not in ("json", "txt", "html"):
        print(json.dumps({"error": "invalid format"}))
        return 1
    if report_id == "latest":
        safe_id = "latest"
    else:
        try:
            safe_id = _rw_mod.sanitize_report_id(report_id)
        except ValueError:
            print(json.dumps({"error": "invalid report_id"}))
            return 1

    target = os.path.join(cfg.report_dir, category, f"{safe_id}.{fmt}")
    if not os.path.isfile(target):
        print(json.dumps({"error": "report not found"}))
        return 1
    with open(target, "r", encoding="utf-8") as fh:
        print(fh.read())
    return 0


def _cmd_health(cfg: _config_mod.AimrConfig) -> int:
    secrets = _config_mod.load_secrets()
    guard = _egress_mod.EgressGuard(cfg.egress_mode, cfg.allowed_endpoints)
    result: dict = {
        "egress_mode": cfg.egress_mode,
        "ollama_configured": bool(cfg.ollama_url or cfg.llm_profiles),
        "ollama_ok": False,
        "ollama_reason": "disabled_or_offline",
        "profiles": sorted(cfg.llm_profiles.keys()),
    }
    if cfg.llm_profiles and cfg.egress_mode != "offline":
        pid = next(iter(cfg.llm_profiles))
        probe = _llm_factory_mod.test_provider_connection(cfg, secrets, guard, pid)
        result["ollama_ok"] = bool(probe.get("ok"))
        result["ollama_reason"] = str(probe.get("reason", ""))
    print(json.dumps(result))
    return 0


def _cmd_check_config(config_path: str) -> int:
    try:
        cfg = _config_mod.load_config(config_path)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1
    print(
        json.dumps(
            {
                "ok": True,
                "enabled": cfg.enabled,
                "egress_mode": cfg.egress_mode,
                "sources": sorted(cfg.log_sources.keys()),
                "schedules": {
                    k: {"enabled": v.enabled, "interval": v.interval, "unit": v.unit, "overlap_policy": v.overlap_policy}
                    for k, v in sorted(cfg.schedules.items())
                },
                "llm_profiles": sorted(cfg.llm_profiles.keys()),
            }
        )
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OPNsense AIMR configd CLI helper")
    parser.add_argument("--config", default=_config_mod.DEFAULT_CONFIG_PATH)
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status")
    sub.add_parser("health")
    sub.add_parser("check-config")
    sub.add_parser("run-once")
    sub.add_parser("disk-usage")
    sub.add_parser("events")
    sub.add_parser("audit")
    sub.add_parser("test-email")
    sub.add_parser("test-whatsapp")
    sub.add_parser("test-telegram")
    sub.add_parser("test-viber")
    sub.add_parser("prompt-defaults")

    p_prev = sub.add_parser("preview-prompt")
    p_prev.add_argument("profile", nargs="?", default="summary")

    p_paudit = sub.add_parser("audit-prompts")
    p_paudit.add_argument("changes_json", nargs="?", default="{}")

    p_tllm = sub.add_parser("test-llm")
    p_tllm.add_argument("profile_id")

    p_list = sub.add_parser("list-reports")
    p_list.add_argument("category")
    p_list.add_argument("limit", nargs="?", type=int, default=50)
    p_list.add_argument("severity", nargs="?", default="")
    p_list.add_argument("date_prefix", nargs="?", default="")

    p_get = sub.add_parser("get-report")
    p_get.add_argument("category")
    p_get.add_argument("report_id")
    p_get.add_argument("format", nargs="?", default="json")

    p_rec = sub.add_parser("rec-status")
    p_rec.add_argument("recommendation_id")
    p_rec.add_argument("status")

    args = parser.parse_args(argv)
    if args.cmd == "check-config":
        return _cmd_check_config(args.config)

    cfg = _config_mod.load_config(args.config)
    secrets = _config_mod.load_secrets()
    guard = _egress_mod.EgressGuard(cfg.egress_mode, cfg.allowed_endpoints)

    if args.cmd == "status":
        return _cmd_status(cfg)
    if args.cmd == "health":
        return _cmd_health(cfg)
    if args.cmd == "disk-usage":
        print(json.dumps(_rw_mod.get_disk_usage(cfg.report_dir)))
        return 0
    if args.cmd == "run-once":
        print(json.dumps(_aimrd_mod.run_once(args.config)))
        return 0
    if args.cmd == "list-reports":
        return _cmd_list_reports(cfg, args.category, args.limit, args.severity, args.date_prefix)
    if args.cmd == "get-report":
        return _cmd_get_report(cfg, args.category, args.report_id, args.format)
    if args.cmd == "test-llm":
        res = _llm_factory_mod.test_provider_connection(cfg, secrets, guard, args.profile_id)
        _state_mod.StateStore(cfg.db_dir).record_audit("test_llm", actor="cli", outcome="ok" if res.get("ok") else "fail", detail=args.profile_id)
        print(json.dumps(res))
        return 0
    if args.cmd == "test-email":
        res = EmailNotifier(cfg.email, secrets, guard).test_email()
        _state_mod.StateStore(cfg.db_dir).record_audit("test_email", actor="cli", outcome=res["status"], detail=res.get("detail", ""))
        print(json.dumps(res))
        return 0
    if args.cmd == "test-whatsapp":
        res = WhatsAppNotifier(cfg.whatsapp, secrets, guard).test_whatsapp()
        _state_mod.StateStore(cfg.db_dir).record_audit("test_whatsapp", actor="cli", outcome=res["status"], detail=res.get("detail", ""))
        print(json.dumps(res))
        return 0
    if args.cmd == "test-telegram":
        res = TelegramNotifier(cfg.telegram, secrets, guard).test_telegram()
        _state_mod.StateStore(cfg.db_dir).record_audit("test_telegram", actor="cli", outcome=res["status"], detail=res.get("detail", ""))
        print(json.dumps(res))
        return 0
    if args.cmd == "test-viber":
        res = ViberNotifier(cfg.viber, secrets, guard).test_viber()
        _state_mod.StateStore(cfg.db_dir).record_audit("test_viber", actor="cli", outcome=res["status"], detail=res.get("detail", ""))
        print(json.dumps(res))
        return 0
    if args.cmd == "events":
        st = _state_mod.StateStore(cfg.db_dir)
        print(json.dumps({"alerts": st.list_alerts(50), "notifications": st.list_notifications(50)}))
        return 0
    if args.cmd == "audit":
        st = _state_mod.StateStore(cfg.db_dir)
        print(json.dumps({"entries": st.list_audit(100)}))
        return 0
    if args.cmd == "rec-status":
        st = _state_mod.StateStore(cfg.db_dir)
        res = st.set_recommendation_status(args.recommendation_id, args.status)
        print(json.dumps(res))
        return 0
    if args.cmd == "prompt-defaults":
        print(
            json.dumps(
                {
                    "max_chars": _frame_mod.MAX_PROMPT_CHARS,
                    "locked_preamble": _frame_mod.LOCKED_SECURITY_PREAMBLE,
                    "locked_contract": _frame_mod.LOCKED_JSON_SCHEMA_CONTRACT,
                    "defaults": _frame_mod.DEFAULT_PROMPTS,
                    "profiles": sorted(_frame_mod.PROFILE_KEY_MAP.keys()),
                }
            )
        )
        return 0
    if args.cmd == "preview-prompt":
        active = _frame_mod.load_prompts(cfg.prompts_path)
        composed = _frame_mod.compose_system_prompt(args.profile, active)
        print(json.dumps({"profile": args.profile, "prompt": composed, "chars": len(composed)}))
        return 0
    if args.cmd == "audit-prompts":
        try:
            changes = json.loads(args.changes_json)
            if not isinstance(changes, dict):
                changes = {}
        except ValueError:
            changes = {}
        summary = ", ".join(f"{k}={v}c" for k, v in sorted(changes.items())) if changes else "updated"
        _state_mod.StateStore(cfg.db_dir).record_audit("prompts_updated", actor="webui", outcome="ok", detail=summary)
        print(json.dumps({"ok": True, "detail": summary}))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
