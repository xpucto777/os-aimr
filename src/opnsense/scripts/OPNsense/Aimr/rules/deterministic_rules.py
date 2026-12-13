"""Offline-capable deterministic critical rules engine (pure stdlib)."""

from __future__ import annotations

import hashlib
import re
import time
from dataclasses import asdict, dataclass

_SSH_FAIL_RE = re.compile(
    r"(?i)(?:failed password|invalid user|authentication error|failed publickey)"
)
_WEBGUI_FAIL_RE = re.compile(
    r"(?i)(?:webconfigurator authentication error|login failed|unauthorized access)"
)
_SURICATA_HIGH_RE = re.compile(
    r"(?i)(?:\bpriority\s*[:=]\s*[12]\b|\bet\s+(?:exploit|malware|trojan)\b)"
)
_NGINX_TRAVERSAL_RE = re.compile(
    r"(?i)(?:\.\./|%2e%2e|union\s+select|<script>|/etc/passwd)"
)
_NGINX_5XX_RE = re.compile(r'\s5\d{2}\s|\bstatus[=:]\s*5\d{2}\b')
_CRASH_RE = re.compile(
    r"(?i)(?:kernel panic|segfault|core dumped|pid\s+\d+.*exited on signal)"
)


@dataclass
class Alert:
    alert_id: str
    rule_id: str
    severity: str
    title: str
    description: str
    count: int
    first_seen: str
    last_seen: str
    evidence_refs: list[str]
    category: str

    def to_dict(self) -> dict:
        return asdict(self)


def _as_dict(event: object) -> dict:
    if isinstance(event, dict):
        return event
    if hasattr(event, "__dict__"):
        return vars(event)
    return {"message": str(event)}


def _alert_id(rule_id: str, scope: str, ts: str) -> str:
    raw = f"{rule_id}|{scope}|{ts}".encode("utf-8", errors="replace")
    return hashlib.sha256(raw).hexdigest()[:16]


class DeterministicRulesEngine:
    """Evaluates critical security and system rules without any LLM dependency."""

    def __init__(self, cooldown_seconds: int = 300) -> None:
        self.cooldown_seconds = max(0, int(cooldown_seconds))
        self._last_fired: dict[tuple[str, str], float] = {}

    def _can_fire(self, rule_id: str, scope: str, now_ts: float) -> bool:
        key = (rule_id, scope)
        prev = self._last_fired.get(key)
        if prev is not None and (now_ts - prev) < self.cooldown_seconds:
            return False
        self._last_fired[key] = now_ts
        return True

    def _build_alert(
        self,
        rule_id: str,
        scope: str,
        severity: str,
        title: str,
        description: str,
        category: str,
        matches: list[dict],
        now_ts: float,
    ) -> Alert | None:
        if not matches or not self._can_fire(rule_id, scope, now_ts):
            return None
        timestamps = [str(m.get("timestamp", "")) for m in matches if m.get("timestamp")]
        refs = [str(m.get("raw_ref", "")) for m in matches if m.get("raw_ref")]
        # Preserve unique evidence refs capped at 10.
        unique_refs = list(dict.fromkeys(refs))[:10]
        count = sum(max(1, int(m.get("count", 1))) for m in matches)
        first_seen = timestamps[0] if timestamps else ""
        last_seen = timestamps[-1] if timestamps else first_seen
        return Alert(
            alert_id=_alert_id(rule_id, scope, last_seen or str(int(now_ts))),
            rule_id=rule_id,
            severity=severity,
            title=title,
            description=description,
            count=count,
            first_seen=first_seen,
            last_seen=last_seen,
            evidence_refs=unique_refs,
            category=category,
        )

    def evaluate(self, events: list[object], now_ts: float | None = None) -> list[Alert]:
        """Evaluate all deterministic rules against a batch of events."""
        ts = time.time() if now_ts is None else float(now_ts)
        dicts = [_as_dict(ev) for ev in events]

        ssh_matches: list[dict] = []
        webgui_matches: list[dict] = []
        suricata_matches: list[dict] = []
        nginx_5xx_matches: list[dict] = []
        nginx_traversal_matches: list[dict] = []
        crash_matches: list[dict] = []

        for ev in dicts:
            msg = str(ev.get("message", ""))
            app = str(ev.get("app", "")).lower()
            source = str(ev.get("source", "")).lower()
            meta = ev.get("metadata") or {}

            if ("sshd" in app or "audit" in source or "ssh" in msg.lower()) and _SSH_FAIL_RE.search(msg):
                ssh_matches.append(ev)

            if _WEBGUI_FAIL_RE.search(msg):
                webgui_matches.append(ev)

            suri_sev = str(meta.get("suricata_severity", ""))
            if ("suricata" in source or "suricata" in app) and (
                suri_sev in ("1", "2") or _SURICATA_HIGH_RE.search(msg)
            ):
                suricata_matches.append(ev)
            elif _SURICATA_HIGH_RE.search(msg):
                suricata_matches.append(ev)

            if "nginx" in source or "nginx" in app or "lighttpd" in source:
                if _NGINX_TRAVERSAL_RE.search(msg):
                    nginx_traversal_matches.append(ev)
                status = str(meta.get("status", ""))
                if status.startswith("5") or _NGINX_5XX_RE.search(msg):
                    nginx_5xx_matches.append(ev)

            if _CRASH_RE.search(msg):
                crash_matches.append(ev)

        alerts: list[Alert] = []

        ssh_total = sum(max(1, int(m.get("count", 1))) for m in ssh_matches)
        if ssh_total >= 5:
            a = self._build_alert(
                "ssh_auth_burst",
                "global",
                "high",
                "SSH authentication failure burst",
                f"Detected {ssh_total} failed SSH authentication attempts in batch.",
                "security",
                ssh_matches,
                ts,
            )
            if a:
                alerts.append(a)

        web_total = sum(max(1, int(m.get("count", 1))) for m in webgui_matches)
        if web_total >= 5:
            a = self._build_alert(
                "webgui_auth_burst",
                "global",
                "high",
                "WebGUI authentication failure burst",
                f"Detected {web_total} failed WebGUI login attempts in batch.",
                "security",
                webgui_matches,
                ts,
            )
            if a:
                alerts.append(a)

        if suricata_matches:
            a = self._build_alert(
                "suricata_high_severity",
                "global",
                "critical",
                "High-severity IDS/IPS alert",
                f"Detected {len(suricata_matches)} high-severity Suricata alert(s).",
                "security",
                suricata_matches,
                ts,
            )
            if a:
                alerts.append(a)

        nginx_5xx_total = sum(max(1, int(m.get("count", 1))) for m in nginx_5xx_matches)
        if nginx_traversal_matches or nginx_5xx_total >= 5:
            combined = nginx_traversal_matches + (nginx_5xx_matches if nginx_5xx_total >= 5 else [])
            sev = "high" if nginx_traversal_matches else "medium"
            a = self._build_alert(
                "nginx_5xx_or_traversal",
                "global",
                sev,
                "Web server 5xx spike or attack payload",
                "Detected path traversal/injection payload or repeated HTTP 5xx responses.",
                "nginx",
                combined,
                ts,
            )
            if a:
                alerts.append(a)

        if crash_matches:
            a = self._build_alert(
                "service_crash_or_kernel_panic",
                "global",
                "critical",
                "Service crash or kernel panic detected",
                f"Detected {len(crash_matches)} crash/panic event(s).",
                "system",
                crash_matches,
                ts,
            )
            if a:
                alerts.append(a)

        return alerts
