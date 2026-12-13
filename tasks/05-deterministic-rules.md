# Task 05: Deterministic Critical Rules Engine

## Objective
Implement the offline-capable deterministic rules engine with cooldown and deduplication so critical alerts always trigger even when Ollama is offline, plus unit tests.

## Exact Files
1. `src/opnsense/scripts/OPNsense/Aimr/rules/deterministic_rules.py`
2. `tests/test_rules.py`

## Contracts
- `rules/deterministic_rules.py`:
  - `@dataclass class Alert`:
    - `alert_id: str`
    - `rule_id: str`
    - `severity: str` (`critical|high|medium|low`)
    - `title: str`
    - `description: str`
    - `count: int`
    - `first_seen: str`
    - `last_seen: str`
    - `evidence_refs: list[str]`
    - `category: str` (`security|system|nginx`)
    - `to_dict() -> dict`
  - `class DeterministicRulesEngine`:
    - `__init__(self, cooldown_seconds: int = 300)`
    - Built-in rules:
      1. `ssh_auth_burst`: >= 5 failed SSH/sshd auth attempts (`Failed password`, `Invalid user`, `authentication error`) in the batch.
      2. `webgui_auth_burst`: >= 5 failed WebGUI/configd/audit auth failures (`webConfigurator authentication error`, `login failed`).
      3. `suricata_high_severity`: Suricata alert with `severity` in `{1, 2}` or `PRIORITY: 1`/`2` or `ET EXPLOIT`/`MALWARE`.
      4. `nginx_5xx_or_traversal`: >= 5 HTTP 5xx responses OR any path traversal/injection pattern (`../`, `%2e%2e`, `union select`, `<script>`).
      5. `service_crash_or_kernel_panic`: kernel panic, segfault, `core dumped`, `pid ... exited on signal`.
    - `evaluate(self, events: list[dict], now_ts: float | None = None) -> list[Alert]`
      - Applies per-`(rule_id, scope)` cooldown so repeated alerts within `cooldown_seconds` are suppressed.
      - Deduplicates identical rule triggers within a single batch and caps `evidence_refs` to 10 items.

## Rules & Edge Cases
- Pure Python stdlib only.
- Must work with zero network access and zero LLM dependency.
- Handles both `NormalizedEvent` dataclasses (via `vars`/dict) and plain dicts.

## Out of Scope
- Report file writing (Task 07).
- Notification dispatch (Task 10 stubs).

## Verification Command
`python -m unittest tests.test_rules -v`
