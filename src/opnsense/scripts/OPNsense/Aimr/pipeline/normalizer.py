"""RFC 5424, JSON, and generic log normalization with bounded deduplication."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field

from .redactor import redact_event_fields

_SEVERITY_NAMES = (
    "emergency",
    "alert",
    "critical",
    "error",
    "warning",
    "notice",
    "info",
    "debug",
)

_RFC5424_RE = re.compile(
    r"^<(?P<pri>\d{1,3})>1\s+"
    r"(?P<ts>\S+)\s+"
    r"(?P<host>\S+)\s+"
    r"(?P<app>\S+)\s+"
    r"(?P<pid>\S+)\s+"
    r"(?P<msgid>\S+)\s+"
    r"(?P<sd>-|(?:\[[^\]]*\])+)\s*"
    r"(?P<msg>.*)$"
)

_CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


@dataclass
class NormalizedEvent:
    event_id: str
    source: str
    timestamp: str
    host: str
    app: str
    severity: str
    message: str
    raw_ref: str
    count: int = 1
    redactions: int = 0
    metadata: dict[str, str] = field(default_factory=dict)


def _strip_ctrl(value: str) -> str:
    return _CTRL_CHARS_RE.sub("", value)


def _pri_to_severity(pri_str: str) -> str:
    try:
        pri = int(pri_str)
    except ValueError:
        return "info"
    return _SEVERITY_NAMES[pri % 8]


def _make_event_id(source: str, app: str, severity: str, message: str) -> str:
    key = f"{source}|{app}|{severity}|{message}".encode("utf-8", errors="replace")
    return hashlib.sha256(key).hexdigest()[:16]


def parse_rfc5424(line: str) -> dict[str, str] | None:
    """Parse OPNsense RFC 5424 syslog line, returning dict or None."""
    match = _RFC5424_RE.match(line.strip())
    if not match:
        return None
    d = match.groupdict()
    d["severity"] = _pri_to_severity(d["pri"])
    return d


def _normalize_severity(raw_sev: object) -> str:
    if isinstance(raw_sev, int):
        if raw_sev <= 1:
            return "critical"
        if raw_sev == 2:
            return "high" if False else "error"
        if raw_sev == 3:
            return "warning"
        return "info"
    if isinstance(raw_sev, str):
        low = raw_sev.strip().lower()
        if low in _SEVERITY_NAMES:
            return low
    return "info"


def normalize_line(
    source: str,
    raw: str,
    raw_ref: str,
    collected_at: str,
) -> NormalizedEvent:
    """Normalize a raw log line (RFC 5424, JSON, or generic) with redaction."""
    cleaned = _strip_ctrl(raw.strip())
    host = "-"
    app = source
    severity = "info"
    timestamp = collected_at
    message = cleaned
    metadata: dict[str, str] = {}

    if not cleaned:
        return NormalizedEvent(
            event_id=_make_event_id(source, app, severity, ""),
            source=source,
            timestamp=timestamp,
            host=host,
            app=app,
            severity=severity,
            message="",
            raw_ref=raw_ref,
        )

    rfc = parse_rfc5424(cleaned)
    if rfc is not None:
        timestamp = rfc["ts"] if rfc["ts"] != "-" else collected_at
        host = rfc["host"]
        app = rfc["app"]
        severity = rfc["severity"]
        message = rfc["msg"]
        if rfc["pid"] != "-":
            metadata["pid"] = rfc["pid"]
        if rfc["sd"] != "-":
            metadata["sd"] = rfc["sd"][:256]
    elif cleaned.startswith("{") and cleaned.endswith("}"):
        try:
            obj = json.loads(cleaned)
            if isinstance(obj, dict):
                timestamp = str(obj.get("timestamp") or obj.get("ts") or collected_at)
                host = str(obj.get("host") or "-")
                app = str(obj.get("app") or obj.get("event_type") or source)
                if "alert" in obj and isinstance(obj["alert"], dict):
                    alert_obj = obj["alert"]
                    severity = _normalize_severity(alert_obj.get("severity", "warning"))
                    message = str(alert_obj.get("signature") or cleaned)
                    if "signature_id" in alert_obj:
                        metadata["sid"] = str(alert_obj["signature_id"])
                    if "severity" in alert_obj:
                        metadata["suricata_severity"] = str(alert_obj["severity"])
                else:
                    severity = _normalize_severity(obj.get("severity") or obj.get("level"))
                    message = str(obj.get("message") or obj.get("msg") or cleaned)
                if "src_ip" in obj:
                    metadata["src_ip"] = str(obj["src_ip"])
                if "dest_ip" in obj:
                    metadata["dest_ip"] = str(obj["dest_ip"])
                if "status" in obj:
                    metadata["status"] = str(obj["status"])
        except ValueError:
            pass

    message, redactions = redact_event_fields(_strip_ctrl(message))
    return NormalizedEvent(
        event_id=_make_event_id(source, app, severity, message),
        source=source,
        timestamp=timestamp,
        host=host,
        app=app,
        severity=severity,
        message=message,
        raw_ref=raw_ref,
        redactions=redactions,
        metadata=metadata,
    )


def deduplicate_events(
    events: list[NormalizedEvent],
    max_events: int = 500,
) -> list[NormalizedEvent]:
    """Merge identical (source, app, severity, message) events with a cap."""
    merged: dict[tuple[str, str, str, str], NormalizedEvent] = {}
    for ev in events:
        key = (ev.source, ev.app, ev.severity, ev.message)
        existing = merged.get(key)
        if existing is None:
            merged[key] = NormalizedEvent(
                event_id=ev.event_id,
                source=ev.source,
                timestamp=ev.timestamp,
                host=ev.host,
                app=ev.app,
                severity=ev.severity,
                message=ev.message,
                raw_ref=ev.raw_ref,
                count=ev.count,
                redactions=ev.redactions,
                metadata=dict(ev.metadata),
            )
        else:
            existing.count += ev.count
            existing.redactions += ev.redactions
            existing.metadata["latest_timestamp"] = ev.timestamp
            existing.metadata["latest_ref"] = ev.raw_ref
            if len(merged) > max_events:
                continue

    return list(merged.values())[:max_events]
