# Task 03: Log Normalizer, Deduplicator & Secret Redactor

## Objective
Implement RFC 5424/JSON/generic log normalization with bounded deduplication and secret redaction, plus unit tests.

## Exact Files
1. `src/opnsense/scripts/OPNsense/Aimr/pipeline/normalizer.py`
2. `src/opnsense/scripts/OPNsense/Aimr/pipeline/redactor.py`
3. `tests/test_normalizer_redactor.py`

## Contracts
- `pipeline/redactor.py`:
  - `redact_text(text: str) -> str`: redacts secrets, replacing matched values with `[REDACTED]`:
    - Bearer/Basic `Authorization` headers
    - `Cookie` / `Set-Cookie` headers
    - Query/form/JSON keys: `password`, `passwd`, `pwd`, `secret`, `token`, `api_key`, `apikey`, `access_token`, `session`, `sessionid`, `phpsessid`, `auth`
    - Private key blocks (`-----BEGIN ... PRIVATE KEY-----`)
    - Long hex/base64-like tokens following `=` or `:` when labeled
  - `redact_event_fields(message: str) -> tuple[str, int]` returning `(redacted_message, redaction_count)`.
- `pipeline/normalizer.py`:
  - `@dataclass class NormalizedEvent`:
    - `event_id: str` (deterministic short SHA-256 of normalized key)
    - `source: str`
    - `timestamp: str`
    - `host: str`
    - `app: str`
    - `severity: str` (`emergency|alert|critical|error|warning|notice|info|debug`)
    - `message: str` (redacted)
    - `raw_ref: str` (e.g., `path:line_no`)
    - `count: int = 1`
    - `redactions: int = 0`
    - `metadata: dict[str, str] = field(default_factory=dict)`
  - `parse_rfc5424(line: str) -> dict[str, str] | None` — parses OPNsense 26.7 `<PRI>1 TIMESTAMP HOST APP PID MSGID [SD] MSG` format.
  - `normalize_line(source: str, raw: str, raw_ref: str, collected_at: str) -> NormalizedEvent` — supports RFC 5424, JSON lines (e.g., Suricata `eve.json`), and generic fallback. Applies `redact_event_fields`.
  - `deduplicate_events(events: list[NormalizedEvent], max_events: int = 500) -> list[NormalizedEvent]` — merges identical `(source, app, severity, message)` events while incrementing `count` and preserving first/latest metadata, capped at `max_events`.

## Rules & Edge Cases
- Pure Python stdlib only.
- Strip ASCII control characters (except space/tab) from `message` before storing.
- Map RFC 5424 `PRI % 8` to syslog severity name accurately (`0=emergency` .. `7=debug`).
- Handle malformed UTF-8/empty/oversized lines cleanly.

## Out of Scope
- Prompt-injection framing (Task 04).
- Detection rules (Task 05).

## Verification Command
`python -m unittest tests.test_normalizer_redactor -v`
