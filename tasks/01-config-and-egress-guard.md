# Task 01: Configuration Loader & Egress Guard

## Objective
Create `config.py`, `egress_guard.py`, and `tests/test_egress_guard.py` using pure Python stdlib. Write ONE file per tool call and keep each file concise (< 120 lines).

## Exact Files
1. `src/opnsense/scripts/OPNsense/Aimr/config.py`
2. `src/opnsense/scripts/OPNsense/Aimr/egress_guard.py`
3. `tests/test_egress_guard.py`

## Contracts
- `config.py`:
  - `DEFAULT_CONFIG_PATH = "/usr/local/etc/aimr/aimr.conf"`
  - `DEFAULT_SECRETS_PATH = "/usr/local/etc/aimr/secrets.env"`
  - `@dataclass class ScheduleConfig`: `interval: int`, `unit: str` (`seconds|minutes|hours|days`), `overlap_policy: str = "skip"`, `to_seconds() -> int` (validates `interval >= 1` and valid unit).
  - `@dataclass class AimrConfig`: `enabled: bool = True`, `egress_mode: str = "offline"`, `allowed_endpoints: list[str]`, `ollama_url: str = ""`, `ollama_model: str = "qwen2.5:7b"`, `ollama_timeout_seconds: int = 30`, `db_dir: str = "/var/db/aimr"`, `report_dir: str = "/var/log/aimr"`, `max_context_bytes: int = 32768`, `retention_days: int = 30`, `max_reports_per_category: int = 200`, `global_concurrency: int = 2`, `log_sources: dict[str, str]`, `schedules: dict[str, ScheduleConfig]`.
  - `load_config(path: str = DEFAULT_CONFIG_PATH) -> AimrConfig` using `configparser.ConfigParser`. Invalid `egress_mode` fails closed to `"offline"`.
  - `load_secrets(path: str = DEFAULT_SECRETS_PATH) -> dict[str, str]` parsing `KEY=VALUE` lines.
- `egress_guard.py`:
  - `class EgressBlockedError(PermissionError): pass`
  - `class EgressGuard`:
    - `__init__(self, mode: str = "offline", allowed_endpoints: list[str] | None = None)`
    - `validate_url(self, url: str) -> tuple[str, int]` — allows only `http`/`https`; `offline` always raises `EgressBlockedError`; `lan_only` requires exact origin `(scheme, host, port)` in `allowed_endpoints` AND `host` is a private/loopback IP literal via `ipaddress.ip_address`; `restricted_external` requires exact origin match in `allowed_endpoints`.
    - `is_allowed(self, url: str) -> bool`

## Rules & Edge Cases
- Pure Python stdlib only. Default ports: `http -> 80`, `https -> 443`. No subprocess/shell calls.
- Write `config.py`, then `egress_guard.py`, then `tests/test_egress_guard.py` (keep each file short and clean).

## Out of Scope
- HTTP client logic or OPNsense PHP/XML files.

## Verification Command
`python -m unittest tests.test_egress_guard -v`
