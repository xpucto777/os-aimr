"""Configuration loading for Aili (pure stdlib)."""

from __future__ import annotations

import configparser
from dataclasses import dataclass, field

DEFAULT_CONFIG_PATH = "/usr/local/etc/aili/aili.conf"
DEFAULT_SECRETS_PATH = "/usr/local/etc/aili/secrets.env"

_VALID_UNITS = {"seconds", "minutes", "hours", "days"}
_UNIT_FACTORS = {
    "seconds": 1,
    "minutes": 60,
    "hours": 3600,
    "days": 86400,
}
_VALID_EGRESS_MODES = {"offline", "lan_only", "restricted_external"}


@dataclass
class ScheduleConfig:
    interval: int
    unit: str
    overlap_policy: str = "skip"

    def to_seconds(self) -> int:
        if self.interval < 1:
            raise ValueError(f"interval must be >= 1, got {self.interval}")
        if self.unit not in _VALID_UNITS:
            raise ValueError(f"invalid unit {self.unit!r}; expected one of {sorted(_VALID_UNITS)}")
        return self.interval * _UNIT_FACTORS[self.unit]


@dataclass
class AiliConfig:
    enabled: bool = True
    egress_mode: str = "offline"
    allowed_endpoints: list[str] = field(default_factory=list)
    ollama_url: str = ""
    ollama_model: str = "qwen2.5:7b"
    ollama_timeout_seconds: int = 30
    db_dir: str = "/var/db/aili"
    report_dir: str = "/var/log/aili"
    max_context_bytes: int = 32768
    retention_days: int = 30
    max_reports_per_category: int = 200
    global_concurrency: int = 2
    log_sources: dict[str, str] = field(default_factory=dict)
    schedules: dict[str, ScheduleConfig] = field(default_factory=dict)


def load_config(path: str = DEFAULT_CONFIG_PATH) -> AiliConfig:
    """Load configuration from an INI file; fails closed on invalid values."""
    parser = configparser.ConfigParser()
    parser.read(path, encoding="utf-8")

    def _get(section: str, key: str, fallback):
        try:
            return parser.get(section, key)
        except (configparser.Error, KeyError):
            return fallback

    egress_mode = _get("general", "egress_mode", "offline").strip()
    if egress_mode not in _VALID_EGRESS_MODES:
        egress_mode = "offline"  # fail closed

    allowed_raw = _get("general", "allowed_endpoints", "")
    allowed_endpoints = [e.strip() for e in allowed_raw.splitlines() if e.strip()]

    log_sources: dict[str, str] = {}
    if parser.has_section("log_sources"):
        for name, src in parser.items("log_sources"):
            log_sources[name] = src

    schedules: dict[str, ScheduleConfig] = {}
    if parser.has_section("schedules"):
        for name in parser.options("schedules"):
            raw = _get("schedules", name, "")
            # Format: interval:unit[:overlap_policy], e.g. "6:hours" or "30:minutes:skip"
            parts = [p.strip() for p in raw.split(":") if p.strip()]
            if len(parts) < 2:
                continue
            try:
                schedules[name] = ScheduleConfig(
                    interval=int(parts[0]),
                    unit=parts[1],
                    overlap_policy=parts[2] if len(parts) > 2 else "skip",
                )
            except ValueError:
                continue

    return AiliConfig(
        enabled=_get("general", "enabled", "1").strip().lower() in ("1", "true", "yes", "on"),
        egress_mode=egress_mode,
        allowed_endpoints=allowed_endpoints,
        ollama_url=_get("ollama", "url", ""),
        ollama_model=_get("ollama", "model", "qwen2.5:7b"),
        ollama_timeout_seconds=int(_get("ollama", "timeout_seconds", "30")),
        db_dir=_get("storage", "db_dir", "/var/db/aili"),
        report_dir=_get("storage", "report_dir", "/var/log/aili"),
        max_context_bytes=int(_get("llm", "max_context_bytes", "32768")),
        retention_days=int(_get("retention", "retention_days", "30")),
        max_reports_per_category=int(_get("retention", "max_reports_per_category", "200")),
        global_concurrency=int(_get("llm", "global_concurrency", "2")),
        log_sources=log_sources,
        schedules=schedules,
    )


def load_secrets(path: str = DEFAULT_SECRETS_PATH) -> dict[str, str]:
    """Parse a KEY=VALUE secrets file; blank lines and # comments are skipped."""
    secrets: dict[str, str] = {}
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                secrets[key.strip()] = value.strip()
    except FileNotFoundError:
        return {}
    return secrets
