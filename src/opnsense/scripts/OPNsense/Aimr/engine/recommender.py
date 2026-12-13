"""Human-only recommendation engine analyzing prior reports (Schema 1.0)."""

from __future__ import annotations

import hashlib
import json
import os
from collections import defaultdict
from datetime import datetime, timezone

SCHEMA_VERSION = "1.0"
_SOURCE_CATEGORIES = ("security", "system", "nginx", "alerts", "summary")
VALID_REC_STATUSES = ("new", "recurring", "acknowledged", "resolved", "no_longer_observed")

_RULE_GUIDANCE: dict[str, dict[str, object]] = {
    "ssh_auth_burst": {
        "severity": "high",
        "priority": "p2",
        "finding": "Recurring SSH authentication failure bursts",
        "suggested_action": "Harden SSH access against brute-force attempts",
        "expected_benefit": "Reduces brute-force exposure and unauthorized access risk.",
        "risk_and_side_effects": "Disabling password logins can lock out operators without verified SSH keys.",
        "validation": "Verify key-based SSH login in a separate session before disabling passwords.",
        "manual_steps": [
            "Enforce SSH key-only authentication and disable password logins.",
            "Restrict SSH access to a dedicated management VLAN/subnet.",
            "Review lockout logs and consider tighter rate limiting on port 22.",
        ],
    },
    "webgui_auth_burst": {
        "severity": "high",
        "priority": "p2",
        "finding": "Recurring WebGUI authentication failure bursts",
        "suggested_action": "Harden OPNsense WebGUI administration access",
        "expected_benefit": "Protects firewall management plane from credential stuffing.",
        "risk_and_side_effects": "Restricting source IPs incorrectly could block legitimate remote admin access.",
        "validation": "Confirm admin access from trusted management workstation after applying.",
        "manual_steps": [
            "Restrict WebGUI access strictly to trusted admin interfaces/IPs.",
            "Enable MFA/TOTP for administrator accounts.",
            "Audit recent authentication failures in System -> Log Files -> Audit.",
        ],
    },
    "suricata_high_severity": {
        "severity": "critical",
        "priority": "p1",
        "finding": "Recurring high-severity IDS/IPS alerts",
        "suggested_action": "Investigate recurring high-severity Suricata alerts",
        "expected_benefit": "Identifies active exploitation or malware activity early.",
        "risk_and_side_effects": "Promoting noisy alerts to drop mode can disrupt legitimate traffic.",
        "validation": "Correlate referenced SIDs and hosts with expected network traffic before blocking.",
        "manual_steps": [
            "Inspect the referenced Suricata SIDs and source/destination IPs.",
            "Verify whether exposed services are patched and minimally exposed.",
            "Confirm if any rule should be escalated from alert to drop after review.",
        ],
    },
    "nginx_5xx_or_traversal": {
        "severity": "high",
        "priority": "p2",
        "finding": "Recurring web server 5xx spikes or attack payloads",
        "suggested_action": "Review web server 5xx errors and attack payloads",
        "expected_benefit": "Improves backend stability and blocks path-traversal/injection probes.",
        "risk_and_side_effects": "Overly strict filtering rules may reject legitimate query parameters.",
        "validation": "Replay representative benign requests after updating proxy/WAF rules.",
        "manual_steps": [
            "Check upstream backend health and application error logs.",
            "Verify reverse-proxy request filtering and path normalization rules.",
            "Confirm sensitive paths and admin endpoints are not publicly reachable.",
        ],
    },
    "service_crash_or_kernel_panic": {
        "severity": "critical",
        "priority": "p1",
        "finding": "Service crashes or kernel instability observed",
        "suggested_action": "Investigate service crashes or kernel panic events",
        "expected_benefit": "Prevents recurring downtime and potential firewall instability.",
        "risk_and_side_effects": "Reboots or updates require a scheduled maintenance window.",
        "validation": "Verify clean daemon stability and ZFS/SMART health after remediation.",
        "manual_steps": [
            "Inspect crash dumps, memory pressure, and storage health (SMART/ZFS).",
            "Verify recent package or firmware updates for known regressions.",
            "Review affected daemon configuration and restart history.",
        ],
    },
}


def _make_rec_id(fingerprint: str) -> str:
    return f"rec_{hashlib.sha256(fingerprint.encode('utf-8')).hexdigest()[:16]}"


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


def generate_recommendations(
    report_dir: str,
    lookback_limit: int = 30,
    existing_statuses: dict[str, str] | None = None,
) -> dict:
    """Analyze prior JSON reports only and return Schema 1.0 human-only guidance."""
    reports = _collect_prior_reports(report_dir, lookback_limit)
    status_map = existing_statuses or {}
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
        meta = _RULE_GUIDANCE.get(rule_id)
        if not meta:
            continue
        fingerprint = f"{rule_id}:hardening"
        rec_id = _make_rec_id(fingerprint)
        prior_status = status_map.get(rec_id, "")
        if prior_status in ("acknowledged", "resolved"):
            status = prior_status
        else:
            status = "recurring" if len(rids) > 1 else "new"

        recommendations.append(
            {
                "recommendation_id": rec_id,
                "fingerprint": fingerprint,
                "finding": str(meta["finding"]),
                "title": str(meta["suggested_action"]),
                "rationale": f"Rule '{rule_id}' triggered across {len(rids)} prior report(s).",
                "evidence": {"report_ids": rids[:10], "occurrence_count": len(rids)},
                "evidence_report_ids": rids[:10],
                "severity": str(meta["severity"]),
                "priority": str(meta["priority"]),
                "suggested_action": str(meta["suggested_action"]),
                "expected_benefit": str(meta["expected_benefit"]),
                "risk_and_side_effects": str(meta["risk_and_side_effects"]),
                "validation": str(meta["validation"]),
                "manual_steps": list(meta["manual_steps"]),
                "status": status,
                "auto_executed": False,
            }
        )

    if injection_reports:
        fp = "prompt_injection_flags:isolation"
        rec_id = _make_rec_id(fp)
        prior_status = status_map.get(rec_id, "")
        status = prior_status if prior_status in ("acknowledged", "resolved") else (
            "recurring" if len(injection_reports) > 1 else "new"
        )
        recommendations.append(
            {
                "recommendation_id": rec_id,
                "fingerprint": fp,
                "finding": "Prompt-injection patterns observed in log inputs",
                "title": "Prompt-injection patterns observed in log inputs",
                "rationale": (
                    f"Suspicious instruction-like strings appeared in {len(injection_reports)} "
                    "prior report(s)."
                ),
                "evidence": {"report_ids": injection_reports[:10], "occurrence_count": len(injection_reports)},
                "evidence_report_ids": injection_reports[:10],
                "severity": "high",
                "priority": "p2",
                "suggested_action": "Verify egress isolation and untrusted-log handling",
                "expected_benefit": "Prevents prompt-injection attempts from leaking data or steering analysis.",
                "risk_and_side_effects": "Keeping offline/lan_only mode limits cloud LLM availability.",
                "validation": "Confirm egress_mode and inspect source client IPs generating suspicious payloads.",
                "manual_steps": [
                    "Keep AIMR egress_mode set to 'offline' or strictly 'lan_only'.",
                    "Confirm log parsers treat all external inputs strictly as untrusted data.",
                    "Inspect the source client IPs generating suspicious HTTP/syslog payloads.",
                ],
                "status": status,
                "auto_executed": False,
            }
        )

    severity = "info"
    if any(r["severity"] == "critical" for r in recommendations):
        severity = "critical"
    elif any(r["severity"] == "high" for r in recommendations):
        severity = "high"

    summary = (
        f"Generated {len(recommendations)} human-review recommendation(s) from "
        f"{len(reports)} prior report(s)."
        if recommendations
        else f"No recurring issues requiring action across {len(reports)} prior report(s)."
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_report_count": len(reports),
        "severity": severity,
        "summary": summary,
        "analysis_mode": "deterministic_historical",
        "execution_allowed": False,
        "auto_executed": False,
        "recommendations": recommendations,
    }
