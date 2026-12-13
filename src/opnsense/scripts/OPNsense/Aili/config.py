"""Configuration loading for os-aili (100% pure Python stdlib)."""

from __future__ import annotations

import configparser
from dataclasses import dataclass, field

PLUGIN_VERSION = "0.1.0"
SCHEMA_VERSION = "1.0"

DEFAULT_CONFIG_PATH = "/usr/local/etc/aili/aili.conf"
DEFAULT_SECRETS_PATH = "/usr/local/etc/aili/secrets.env"
DEFAULT_PROMPTS_PATH = "/usr/local/etc/aili/prompts.json"

_VALID_UNITS = {"seconds", "minutes", "hours", "days"}
_UNIT_FACTORS = {
    "seconds": 1,
    "minutes": 60,
    "hours": 3600,
    "days": 86400,
}
_VALID_EGRESS_MODES = {"offline", "lan_only", "restricted_external"}
_VALID_OVERLAP = {"skip", "coalesce", "queue_one"}
_VALID_ROUTING = {"off", "all", "critical_only", "0", "1", "true", "false"}

ROUTING_EVENT_TYPES: tuple[str, ...] = (
    "system",
    "security",
    "nginx",
    "summary_system",
    "summary_security",
    "daily",
    "weekly",
    "recommendations",
    "critical_alerts",
)

DEFAULT_LOG_SOURCES: dict[str, str] = {
    "system": "/var/log/aili/sources/system/system_*.log",
    "filter": "/var/log/aili/sources/filter/filter_*.log",
    "audit": "/var/log/aili/sources/audit/audit_*.log",
    "resolver": "/var/log/aili/sources/resolver/resolver_*.log",
    "configd": "/var/log/aili/sources/configd/configd_*.log",
    "lighttpd": "/var/log/aili/sources/lighttpd/lighttpd_*.log",
    "suricata": "/var/log/suricata/eve.json",
    "nginx": "/var/log/nginx/access.log",
}


@dataclass
class ScheduleConfig:
    interval: int
    unit: str
    overlap_policy: str = "skip"
    enabled: bool = True
    max_runtime_sec: int = 120
    llm_profile: str = ""
    quiet_hours: str = ""

    def to_seconds(self) -> int:
        if self.interval < 1:
            raise ValueError(f"interval must be >= 1, got {self.interval}")
        if self.unit not in _VALID_UNITS:
            raise ValueError(f"invalid unit {self.unit!r}; expected one of {sorted(_VALID_UNITS)}")
        return self.interval * _UNIT_FACTORS[self.unit]


@dataclass
class LLMProfileConfig:
    profile_id: str
    provider: str = "ollama"  # ollama|openai_compat|gemini|anthropic
    name: str = ""
    base_url: str = ""
    model: str = "qwen2.5:7b"
    api_key_env: str = ""
    auth_header: str = ""
    temperature: float = 0.1
    max_tokens: int = 1024
    max_context_bytes: int = 32768
    timeout_seconds: int = 30
    retries: int = 1
    enabled: bool = True
    fallback_profile_id: str = ""


@dataclass
class EmailConfig:
    enabled: bool = False
    mode: str = "local_postfix"  # local_postfix|external_smtp|authenticated_smtp
    host: str = "127.0.0.1"
    port: int = 25
    tls_mode: str = "none"  # none|starttls|smtps
    username: str = ""
    password_env: str = "SMTP_PASSWORD"
    sender: str = "aili@localhost"
    recipients: list[str] = field(default_factory=list)
    subject_prefix: str = "[OPNsense-AILI]"
    timeout_seconds: int = 15
    retries: int = 1
    allow_local_postfix_offline: bool = False


@dataclass
class WhatsAppConfig:
    enabled: bool = False
    api_base_url: str = "https://graph.facebook.com/v27.0"
    waba_id: str = ""
    phone_number_id: str = ""
    access_token_env: str = "WHATSAPP_ACCESS_TOKEN"
    recipient_numbers: list[str] = field(default_factory=list)
    template_name: str = "hello_world"
    template_language: str = "en_US"
    timeout_seconds: int = 15
    retries: int = 1


@dataclass
class TelegramConfig:
    enabled: bool = False
    api_base_url: str = "https://api.telegram.org"
    bot_token_env: str = "TELEGRAM_BOT_TOKEN"
    chat_ids: list[str] = field(default_factory=list)
    parse_mode: str = "HTML"  # HTML | plain
    disable_notification: bool = False
    timeout_seconds: int = 15
    retries: int = 1


@dataclass
class ViberConfig:
    enabled: bool = False
    api_base_url: str = "https://chatapi.viber.com"
    auth_token_env: str = "VIBER_AUTH_TOKEN"
    sender_name: str = "OPNsense AILI"
    receiver_ids: list[str] = field(default_factory=list)
    timeout_seconds: int = 15
    retries: int = 1


@dataclass
class RoutingRule:
    event_type: str
    email: str = "off"     # off|all|critical_only|0|1
    whatsapp: str = "off"  # off|all|critical_only|0|1
    telegram: str = "off"  # off|all|critical_only|0|1
    viber: str = "off"     # off|all|critical_only|0|1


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
    prompts_path: str = DEFAULT_PROMPTS_PATH
    max_context_bytes: int = 32768
    retention_days: int = 30
    max_reports_per_category: int = 200
    disk_quota_mb: int = 256
    global_concurrency: int = 2
    batch_size: int = 500
    log_sources: dict[str, str] = field(default_factory=dict)
    schedules: dict[str, ScheduleConfig] = field(default_factory=dict)
    llm_profiles: dict[str, LLMProfileConfig] = field(default_factory=dict)
    email: EmailConfig = field(default_factory=EmailConfig)
    whatsapp: WhatsAppConfig = field(default_factory=WhatsAppConfig)
    telegram: TelegramConfig = field(default_factory=TelegramConfig)
    viber: ViberConfig = field(default_factory=ViberConfig)
    routing: dict[str, RoutingRule] = field(default_factory=dict)


def _split_list(raw: str) -> list[str]:
    items: list[str] = []
    for chunk in raw.replace(",", "\n").splitlines():
        val = chunk.strip()
        if val:
            items.append(val)
    return items


def _parse_bool(raw: str, default: bool = False) -> bool:
    if raw is None:
        return default
    return str(raw).strip().lower() in ("1", "true", "yes", "on")


def _parse_int(raw: str, default: int, minimum: int | None = None, maximum: int | None = None) -> int:
    try:
        val = int(str(raw).strip())
    except (TypeError, ValueError):
        val = default
    if minimum is not None:
        val = max(minimum, val)
    if maximum is not None:
        val = min(maximum, val)
    return val


def _parse_float(raw: str, default: float, minimum: float = 0.0, maximum: float = 2.0) -> float:
    try:
        val = float(str(raw).strip())
    except (TypeError, ValueError):
        val = default
    return max(minimum, min(maximum, val))


def _parse_schedule_value(raw: str) -> ScheduleConfig | None:
    # Support both "60 seconds skip" and "60:seconds:skip" formats.
    text = raw.strip()
    if not text:
        return None
    parts = [p.strip() for p in (text.split(":") if ":" in text else text.split()) if p.strip()]
    if len(parts) < 2:
        return None
    try:
        interval = int(parts[0])
    except ValueError:
        return None
    unit = parts[1].lower()
    if unit not in _VALID_UNITS or interval < 1:
        return None
    overlap = parts[2].lower() if len(parts) >= 3 and parts[2].lower() in _VALID_OVERLAP else "skip"
    return ScheduleConfig(interval=interval, unit=unit, overlap_policy=overlap)


def load_config(path: str = DEFAULT_CONFIG_PATH) -> AiliConfig:
    """Load configuration from an INI file; fails closed on invalid values."""
    parser = configparser.ConfigParser()
    parser.read(path, encoding="utf-8")

    def _get(section: str, key: str, fallback: str = "") -> str:
        try:
            return parser.get(section, key)
        except (configparser.Error, KeyError):
            return fallback

    egress_mode = _get("general", "egress_mode", "offline").strip().lower()
    if egress_mode not in _VALID_EGRESS_MODES:
        egress_mode = "offline"

    allowed_endpoints = _split_list(_get("general", "allowed_endpoints", ""))

    # Accept both [sources] (rendered by OPNsense template) and legacy [log_sources].
    log_sources: dict[str, str] = {}
    for sec_name in ("sources", "log_sources"):
        if parser.has_section(sec_name):
            for name, src in parser.items(sec_name):
                src_val = src.strip()
                if src_val:
                    log_sources[name.strip()] = src_val

    schedules: dict[str, ScheduleConfig] = {}
    if parser.has_section("schedules"):
        for name in parser.options("schedules"):
            sc = _parse_schedule_value(_get("schedules", name, ""))
            if sc is not None:
                schedules[name] = sc

    # Optional rich schedule metadata sections: [schedule:<name>]
    for section in parser.sections():
        if section.startswith("schedule:"):
            name = section.split(":", 1)[1].strip()
            if not name:
                continue
            sc = schedules.get(name) or ScheduleConfig(interval=300, unit="seconds")
            sc.enabled = _parse_bool(_get(section, "enabled", "1"), True)
            if parser.has_option(section, "interval"):
                sc.interval = _parse_int(_get(section, "interval", str(sc.interval)), sc.interval, 1, 86400)
            if parser.has_option(section, "unit"):
                u = _get(section, "unit", sc.unit).strip().lower()
                if u in _VALID_UNITS:
                    sc.unit = u
            if parser.has_option(section, "overlap_policy"):
                ov = _get(section, "overlap_policy", sc.overlap_policy).strip().lower()
                if ov in _VALID_OVERLAP:
                    sc.overlap_policy = ov
            sc.max_runtime_sec = _parse_int(_get(section, "max_runtime_sec", "120"), 120, 5, 3600)
            sc.llm_profile = _get(section, "llm_profile", "").strip()
            sc.quiet_hours = _get(section, "quiet_hours", "").strip()
            schedules[name] = sc

    # Multi-provider LLM profiles: [llm:<profile_id>]
    llm_profiles: dict[str, LLMProfileConfig] = {}
    for section in parser.sections():
        if section.startswith("llm:"):
            pid = section.split(":", 1)[1].strip()
            if not pid:
                continue
            llm_profiles[pid] = LLMProfileConfig(
                profile_id=pid,
                provider=_get(section, "provider", "ollama").strip().lower(),
                name=_get(section, "name", pid).strip(),
                base_url=_get(section, "base_url", "").strip(),
                model=_get(section, "model", "qwen2.5:7b").strip(),
                api_key_env=_get(section, "api_key_env", "").strip(),
                auth_header=_get(section, "auth_header", "").strip(),
                temperature=_parse_float(_get(section, "temperature", "0.1"), 0.1, 0.0, 2.0),
                max_tokens=_parse_int(_get(section, "max_tokens", "1024"), 1024, 64, 8192),
                max_context_bytes=_parse_int(_get(section, "max_context_bytes", "32768"), 32768, 1024, 262144),
                timeout_seconds=_parse_int(_get(section, "timeout_seconds", "30"), 30, 3, 300),
                retries=_parse_int(_get(section, "retries", "1"), 1, 0, 5),
                enabled=_parse_bool(_get(section, "enabled", "1"), True),
                fallback_profile_id=_get(section, "fallback_profile_id", "").strip(),
            )

    # Backward-compatible Ollama settings from [general] or [ollama].
    ollama_url = (_get("general", "ollama_url", "") or _get("ollama", "url", "")).strip()
    ollama_model = (_get("general", "ollama_model", "") or _get("ollama", "model", "qwen2.5:7b")).strip()
    ollama_timeout = _parse_int(
        _get("general", "ollama_timeout_seconds", "") or _get("ollama", "timeout_seconds", "30"),
        30,
        3,
        300,
    )
    if ollama_url and "default_ollama" not in llm_profiles:
        llm_profiles["default_ollama"] = LLMProfileConfig(
            profile_id="default_ollama",
            provider="ollama",
            name="Default Ollama",
            base_url=ollama_url,
            model=ollama_model,
            timeout_seconds=ollama_timeout,
            max_context_bytes=_parse_int(_get("general", "max_context_bytes", "32768"), 32768, 1024, 262144),
        )

    db_dir = (_get("general", "db_dir", "") or _get("storage", "db_dir", "/var/db/aili")).strip()
    report_dir = (_get("general", "report_dir", "") or _get("storage", "report_dir", "/var/log/aili")).strip()
    max_context_bytes = _parse_int(
        _get("general", "max_context_bytes", "") or _get("llm", "max_context_bytes", "32768"),
        32768,
        1024,
        262144,
    )
    retention_days = _parse_int(
        _get("general", "retention_days", "") or _get("retention", "retention_days", "30"),
        30,
        1,
        365,
    )
    max_reports_per_category = _parse_int(
        _get("general", "max_reports_per_category", "") or _get("retention", "max_reports_per_category", "200"),
        200,
        10,
        5000,
    )
    disk_quota_mb = _parse_int(
        _get("general", "disk_quota_mb", "") or _get("retention", "disk_quota_mb", "256"),
        256,
        16,
        10240,
    )
    global_concurrency = _parse_int(
        _get("general", "global_concurrency", "") or _get("llm", "global_concurrency", "2"),
        2,
        1,
        8,
    )
    batch_size = _parse_int(_get("general", "batch_size", "500"), 500, 50, 5000)

    email_cfg = EmailConfig(
        enabled=_parse_bool(_get("email", "enabled", "0"), False),
        mode=_get("email", "mode", "local_postfix").strip().lower(),
        host=_get("email", "host", "127.0.0.1").strip(),
        port=_parse_int(_get("email", "port", "25"), 25, 1, 65535),
        tls_mode=_get("email", "tls_mode", "none").strip().lower(),
        username=_get("email", "username", "").strip(),
        password_env=_get("email", "password_env", "SMTP_PASSWORD").strip(),
        sender=_get("email", "sender", "aili@localhost").strip(),
        recipients=_split_list(_get("email", "recipients", "")),
        subject_prefix=_get("email", "subject_prefix", "[OPNsense-AILI]").strip(),
        timeout_seconds=_parse_int(_get("email", "timeout_seconds", "15"), 15, 3, 120),
        retries=_parse_int(_get("email", "retries", "1"), 1, 0, 5),
        allow_local_postfix_offline=_parse_bool(_get("email", "allow_local_postfix_offline", "0"), False),
    )

    wa_cfg = WhatsAppConfig(
        enabled=_parse_bool(_get("whatsapp", "enabled", "0"), False),
        api_base_url=_get("whatsapp", "api_base_url", "https://graph.facebook.com/v27.0").strip(),
        waba_id=_get("whatsapp", "waba_id", "").strip(),
        phone_number_id=_get("whatsapp", "phone_number_id", "").strip(),
        access_token_env=_get("whatsapp", "access_token_env", "WHATSAPP_ACCESS_TOKEN").strip(),
        recipient_numbers=_split_list(_get("whatsapp", "recipient_numbers", "")),
        template_name=_get("whatsapp", "template_name", "hello_world").strip(),
        template_language=_get("whatsapp", "template_language", "en_US").strip(),
        timeout_seconds=_parse_int(_get("whatsapp", "timeout_seconds", "15"), 15, 3, 120),
        retries=_parse_int(_get("whatsapp", "retries", "1"), 1, 0, 5),
    )

    tg_cfg = TelegramConfig(
        enabled=_parse_bool(_get("telegram", "enabled", "0"), False),
        api_base_url=_get("telegram", "api_base_url", "https://api.telegram.org").strip(),
        bot_token_env=_get("telegram", "bot_token_env", "TELEGRAM_BOT_TOKEN").strip(),
        chat_ids=_split_list(_get("telegram", "chat_ids", "")),
        parse_mode=_get("telegram", "parse_mode", "HTML").strip(),
        disable_notification=_parse_bool(_get("telegram", "disable_notification", "0"), False),
        timeout_seconds=_parse_int(_get("telegram", "timeout_seconds", "15"), 15, 3, 120),
        retries=_parse_int(_get("telegram", "retries", "1"), 1, 0, 5),
    )

    vb_cfg = ViberConfig(
        enabled=_parse_bool(_get("viber", "enabled", "0"), False),
        api_base_url=_get("viber", "api_base_url", "https://chatapi.viber.com").strip(),
        auth_token_env=_get("viber", "auth_token_env", "VIBER_AUTH_TOKEN").strip(),
        sender_name=_get("viber", "sender_name", "OPNsense AILI").strip()[:28],
        receiver_ids=_split_list(_get("viber", "receiver_ids", "")),
        timeout_seconds=_parse_int(_get("viber", "timeout_seconds", "15"), 15, 3, 120),
        retries=_parse_int(_get("viber", "retries", "1"), 1, 0, 5),
    )

    routing: dict[str, RoutingRule] = {}
    if parser.has_section("routing"):
        for event_type, val in parser.items("routing"):
            parts = [p.strip().lower() for p in val.split(",") if p.strip()]
            em = parts[0] if len(parts) >= 1 and parts[0] in _VALID_ROUTING else "off"
            wa = parts[1] if len(parts) >= 2 and parts[1] in _VALID_ROUTING else "off"
            tg = parts[2] if len(parts) >= 3 and parts[2] in _VALID_ROUTING else "off"
            vb = parts[3] if len(parts) >= 4 and parts[3] in _VALID_ROUTING else "off"
            routing[event_type.strip().lower()] = RoutingRule(
                event_type=event_type.strip().lower(),
                email=em,
                whatsapp=wa,
                telegram=tg,
                viber=vb,
            )

    return AiliConfig(
        enabled=_parse_bool(_get("general", "enabled", "0"), False),
        egress_mode=egress_mode,
        allowed_endpoints=allowed_endpoints,
        ollama_url=ollama_url,
        ollama_model=ollama_model,
        ollama_timeout_seconds=ollama_timeout,
        db_dir=db_dir,
        report_dir=report_dir,
        max_context_bytes=max_context_bytes,
        retention_days=retention_days,
        max_reports_per_category=max_reports_per_category,
        disk_quota_mb=disk_quota_mb,
        global_concurrency=global_concurrency,
        batch_size=batch_size,
        log_sources=log_sources,
        schedules=schedules,
        llm_profiles=llm_profiles,
        email=email_cfg,
        whatsapp=wa_cfg,
        telegram=tg_cfg,
        viber=vb_cfg,
        routing=routing,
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
                secrets[key.strip()] = value.strip().strip('"').strip("'")
    except OSError:
        return {}
    return secrets
