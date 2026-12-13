"""Human-only recommendation engine analyzing prior reports (pure stdlib)."""

from __future__ import annotations

import json
import os
from collections import defaultdict
from datetime import datetime, timezone

_SOURCE_CATEGORIES = ("security", "system", "nginx", "alerts", "summary")

_RULE_GUIDANCE: dict[str, tuple[str, str, list[str]]] = {
    "ssh_auth_burst": (
        "high",
        "Harden SSH access against brute-force attempts",
        [
            "Enforce SSH key-only authentication and disable password logins.",
            "Restrict SSH access to a dedicated management VLAN/subnet.",
            "Review lockout logs and consider tighter rate limiting on port 22.",
        ],
    ),
    "webgui_auth_burst": (
        "high",
        "Harden OPNsense WebGUI administration access",
        [
            "Restrict WebGUI access strictly to trusted admin interfaces/IPs.",
            "Enable MFA/TOTP for administrator accounts.",
            "Audit recent authentication failures in System -> Log Files -> Audit.",
        ],
    ),
    "suricata_high_severity": (
        "critical",
        "Investigate recurring high-severity IDS/IPS alerts",
        [
            "Inspect the referenced Suricata SIDs and source/destination IPs.",
            "Verify whether exposed services are patched and minimally exposed.",
            "Confirm if any rule should be escalated from alert to drop after review.",
        ],
    ),
    "nginx_5xx_or_traversal": (
        "high",
        "Review web server 5xx errors and attack payloads",
        [
            "Check upstream backend health and application error logs.",
            "Verify reverse-proxy request filtering and path normalization rules.",
            "Confirm sensitive paths and admin endpoints are not publicly reachable.",
        ],
    ),
    "service_crash_or_kernel_panic": (
        "critical",
        "Investigate service crashes or kernel instability",
        [
            "Inspect crash dumps, memory pressure, and storage health (SMART/ZFS).",
            "Verify recent package or firmware updates for known regressions.",
            "Review affected daemon configuration and restart history.",
        ],
    ),
}


def _collect_prior_reports(report_dir: str, lookback_limit: int) -> list[dict]:
    collected: list[dict] = []
    if not os.path.isdir(report_dir):
        return collected
    for cat in _SOURCE_CATEGORIES:
        cat_dir = os.path.join(report_dir, cat)
        if not os.path.isdir(cat_dir):
            continue
        files: list[tuple[float, str]] = []
        for name in os.listdir(cat_dir):
            if not name.endswith(".json") or name == "latest.json" or name.startswith("."):
                continue
            full = os.path.join(cat_dir, name)
            try:
                files.append((os.stat(full).st_mtime, full))
            except OSError:
                continue
        files.sort(key=lambda pair: pair[0], reverse=True)
        for _, full in files[: max(1, int(lookback_limit))]:
            try:
                with open(full, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict):
                    data.setdefault("report_id", os.path.splitext(os.path.basename(full))[0])
                    collected.append(data)
            except (OSError, ValueError):
                continue
    return collected


def generate_recommendations(report_dir: str, lookback_limit: int = 30) -> dict:
    """Analyze prior JSON reports only and return human-review-only guidance."""
    reports = _collect_prior_reports(report_dir, lookback_limit)
    rule_hits: dict[str, list[str]] = defaultdict(list)
    injection_reports: list[str] = []

    for rep in reports:
        rid = str(rep.get("report_id", "unknown"))
        for alert in rep.get("alerts") or []:
            if isinstance(alert, dict) and alert.get("rule_id"):
                rule_id = str(alert["rule_id"])
                if rid not in rule_hits[rule_id]:
                    rule_hits[rule_id].append(rid)

        flags = rep.get("prompt_injection_flags") or []
        if flags and rid not in injection_reports:
            injection_reports.append(rid)

    recommendations: list[dict] = []
    for rule_id, rids in sorted(rule_hits.items()):
        if rule_id in _RULE_GUIDANCE:
            priority, title, steps = _RULE_GUIDANCE[rule_id]
            recommendations.append(
                {
                    "title": title,
                    "priority": priority,
                    "rationale": f"Rule '{rule_id}' triggered across {len(rids)} prior report(s).",
                    "evidence_report_ids": rids[:10],
                    "manual_steps": steps,
                }
            )

    if injection_reports:
        recommendations.append(
            {
                "title": "Prompt-injection patterns observed in log inputs",
                "priority": "high",
                "rationale": (
                    f"Suspicious instruction-like strings appeared in {len(injection_reports)} "
                    "prior report(s)."
                ),
                "evidence_report_ids": injection_reports[:10],
                "manual_steps": [
                    "Keep AILI egress_mode set to 'offline' or strictly 'lan_only'.",
                    "Confirm log parsers treat all external inputs strictly as untrusted data.",
                    "Inspect the source client IPs generating suspicious HTTP/syslog payloads.",
                ],
            }
        )

    severity = "info"
    if any(r["priority"] == "critical" for r in recommendations):
        severity = "critical"
    elif any(r["priority"] == "high" for r in recommendations):
        severity = "high"

    summary = (
        f"Generated {len(recommendations)} human-review recommendation(s) from "
        f"{len(reports)} prior report(s)."
        if recommendations
        else f"No recurring issues requiring action across {len(reports)} prior report(s)."
    )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_report_count": len(reports),
        "severity": severity,
        "summary": summary,
        "analysis_mode": "deterministic_historical",
        "execution_allowed": False,
        "recommendations": recommendations,
    }
