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

import ailid as _ailid_mod
import config as _config_mod
import egress_guard as _egress_mod
from engine import report_writer as _rw_mod
from llm import ollama_client as _ollama_mod


def _cmd_status(cfg: _config_mod.AiliConfig) -> int:
    status_path = os.path.join(cfg.db_dir, "status.json")
    data: dict = {"running": False, "egress_mode": cfg.egress_mode}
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


def _cmd_list_reports(cfg: _config_mod.AiliConfig, category: str, limit: int) -> int:
    items = _rw_mod.list_reports(cfg.report_dir, category, limit=max(1, min(200, limit)))
    print(json.dumps({"category": category, "reports": items}))
    return 0


def _cmd_get_report(cfg: _config_mod.AiliConfig, category: str, report_id: str, fmt: str) -> int:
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


def _cmd_health(cfg: _config_mod.AiliConfig) -> int:
    guard = _egress_mod.EgressGuard(cfg.egress_mode, cfg.allowed_endpoints)
    result: dict = {
        "egress_mode": cfg.egress_mode,
        "ollama_configured": bool(cfg.ollama_url),
        "ollama_ok": False,
        "ollama_reason": "disabled_or_offline",
    }
    if cfg.ollama_url and cfg.egress_mode != "offline":
        client = _ollama_mod.OllamaClient(
            base_url=cfg.ollama_url,
            model=cfg.ollama_model,
            egress_guard=guard,
            timeout_seconds=min(cfg.ollama_timeout_seconds, 10),
        )
        ok, reason = client.health_check()
        result["ollama_ok"] = ok
        result["ollama_reason"] = reason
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
                "schedules": sorted(cfg.schedules.keys()),
            }
        )
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OPNsense AILI configd CLI helper")
    parser.add_argument("--config", default=_config_mod.DEFAULT_CONFIG_PATH)
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status")
    sub.add_parser("health")
    sub.add_parser("check-config")
    sub.add_parser("run-once")

    p_list = sub.add_parser("list-reports")
    p_list.add_argument("category")
    p_list.add_argument("limit", nargs="?", type=int, default=50)

    p_get = sub.add_parser("get-report")
    p_get.add_argument("category")
    p_get.add_argument("report_id")
    p_get.add_argument("format", nargs="?", default="json")

    args = parser.parse_args(argv)
    if args.cmd == "check-config":
        return _cmd_check_config(args.config)

    cfg = _config_mod.load_config(args.config)
    if args.cmd == "status":
        return _cmd_status(cfg)
    if args.cmd == "health":
        return _cmd_health(cfg)
    if args.cmd == "run-once":
        print(json.dumps(_ailid_mod.run_once(args.config)))
        return 0
    if args.cmd == "list-reports":
        return _cmd_list_reports(cfg, args.category, args.limit)
    if args.cmd == "get-report":
        return _cmd_get_report(cfg, args.category, args.report_id, args.format)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
