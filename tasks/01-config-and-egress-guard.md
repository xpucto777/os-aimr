# Task 01: Configuration Loader & Egress Guard

## Objective
Create the pure-stdlib configuration loader and strict outbound egress guard for `os-aili`, plus unit tests proving `offline`, `lan_only`, and `restricted_external` enforcement.

## Exact Files
1. `src/opnsense/scripts/OPNsense/Aili/config.py`
2. `src/opnsense/scripts/OPNsense/Aili/egress_guard.py`
3. `tests/test_egress_guard.py`

## Contracts
- `config.py`:
  - `DEFAULT_CONFIG_PATH = "/usr/local/etc/aili/aili.conf"`
  - `DEFAULT_SECRETS_PATH = "/usr/local/etc/aili/secrets.env"`
  - `@dataclass class ScheduleConfig`: `interval: int`, `unit: str` (`seconds|minutes|hours|days`), `overlap_policy: str` (`skip|coalesce|queue_one`), `to_seconds() -> int`.
  - `@dataclass class AiliConfig`:
    - `enabled: bool = True`
    - `egress_mode: str = "offline"` (`offline|lan_only|restricted_external`)
    - `allowed_endpoints: list[str] = field(default_factory=list)`
    - `ollama_url: str = ""`
    - `ollama_model: str = "qwen2.5:7b"`
    - `ollama_timeout_seconds: int = 30`
    - `db_dir: str = "/var/db/aili"`
    - `report_dir: str = "/var/log/aili"`
    - `max_context_bytes: int = 32768`
    - `retention_days: int = 30`
    - `max_reports_per_category: int = 200`
    - `global_concurrency: int = 2`
    - `log_sources: dict[str, str] = field(default_factory=dict)` (defaults to mirrored `/var/log/aili/sources/<name>/latest.log` or daily glob pattern)
    - `schedules: dict[str, ScheduleConfig] = field(default_factory=dict)`
  - `load_config(path: str = DEFAULT_CONFIG_PATH) -> AiliConfig` using `configparser.ConfigParser` (INI format rendered by `configd` template; never parses `/conf/config.xml`).
  - `load_secrets(path: str = DEFAULT_SECRETS_PATH) -> dict[str, str]` parsing `KEY=VALUE` lines, ignoring blank lines and `#` comments.
- `egress_guard.py`:
  - `class EgressBlockedError(PermissionError): pass`
  - `class EgressGuard`:
    - `__init__(self, mode: str = "offline", allowed_endpoints: list[str] | None = None)`
    - `validate_url(self, url: str) -> tuple[str, int]` — returns `(host, port)` if allowed, otherwise raises `EgressBlockedError`.
    - Rules:
      - Only `http` and `https` schemes allowed.
      - `offline`: ALWAYS raises `EgressBlockedError`.
      - `lan_only`: URL origin `(scheme, host, port)` MUST match an entry in `allowed_endpoints` AND `host` must be an RFC1918 IPv4 / loopback / ULA IPv6 literal (`ipaddress.ip_address(host).is_private or is_loopback`). Non-IP hostnames or public IPs raise `EgressBlockedError`.
      - `restricted_external`: URL origin `(scheme, host, port)` MUST exactly match an entry in `allowed_endpoints`.
    - `is_allowed(self, url: str) -> bool` helper catching `EgressBlockedError`.

## Rules & Edge Cases
- Pure Python stdlib only (`configparser`, `dataclasses`, `ipaddress`, `urllib.parse`, `pathlib`).
- Default mode on invalid/unknown mode string must fail closed to `"offline"`.
- Normalize default ports (`http -> 80`, `https -> 443`).
- `ScheduleConfig.to_seconds()` validates `interval >= 1` and valid unit.
- Never allow subprocess/os.system/shell calls.

## Out of Scope
- HTTP client logic (Task 06).
- Any OPNsense PHP/XML files.

## Verification Command
`python -m unittest tests.test_egress_guard -v`
