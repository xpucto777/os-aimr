# Task 02: Read-Only Incremental Log Collector

## Objective
Create `log_collector.py` and `tests/test_collector.py` using pure Python stdlib. Write ONE file per tool call and keep each file concise (< 140 lines).

## Exact Files
1. `src/opnsense/scripts/OPNsense/Aimr/collector/log_collector.py`
2. `tests/test_collector.py`

## Contracts
- `collector/log_collector.py`:
  - `@dataclass class Checkpoint`: `source: str`, `path: str`, `inode: int`, `offset: int`, `fingerprint: str` (first 64 bytes SHA-256 hex or `""`).
  - `@dataclass class RawLogLine`: `source: str`, `path: str`, `line_no: int`, `raw: str`, `collected_at: str` (UTC ISO-8601).
  - `resolve_latest_path(path_or_glob: str) -> str | None` — returns explicit path if file exists, or newest glob match by `mtime`.
  - `class LogCollector`:
    - `__init__(self, checkpoint_path: str, max_bytes_per_poll: int = 1048576, max_line_bytes: int = 8192)`
    - `load_checkpoints() -> None` (JSON load; starts fresh if missing/corrupt).
    - `save_checkpoints() -> None` (atomic temp file in same dir + `os.replace`).
    - `poll_source(self, source: str, path: str) -> list[RawLogLine]` — opens `"rb"`; handles missing/`PermissionError` by returning `[]`; resets offset to `0` on inode change, header fingerprint change, or truncation (`size < offset`); advances offset only across complete `\n`-terminated lines; caps bytes to `max_bytes_per_poll` and truncates lines > `max_line_bytes`.
    - `poll_all(self, sources: dict[str, str]) -> list[RawLogLine]` — polls each source independently.

## Rules & Edge Cases
- Pure Python stdlib only. Never modify input log files.
- Zero lost lines and zero duplicate lines across appends, rotations, truncations, and partial traimrng writes.

## Out of Scope
- Normalization/redaction or scheduler.

## Verification Command
`python -m unittest tests.test_collector -v`
