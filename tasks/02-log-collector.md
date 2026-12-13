# Task 02: Read-Only Incremental Log Collector

## Objective
Implement the read-only incremental log collector with durable inode/offset checkpoints and safe rotation/truncation handling, plus unit tests.

## Exact Files
1. `src/opnsense/scripts/OPNsense/Aili/collector/log_collector.py`
2. `tests/test_collector.py`

## Contracts
- `collector/log_collector.py`:
  - `@dataclass class Checkpoint`: `source: str`, `path: str`, `inode: int`, `offset: int`, `fingerprint: str` (first 64 bytes SHA-256 hex or `""`).
  - `@dataclass class RawLogLine`: `source: str`, `path: str`, `line_no: int`, `raw: str`, `collected_at: str` (UTC ISO-8601).
  - `class LogCollector`:
    - `__init__(self, checkpoint_path: str, max_bytes_per_poll: int = 1048576, max_line_bytes: int = 8192)`
    - `load_checkpoints() -> None` (loads JSON from `checkpoint_path`; starts fresh if missing/corrupt).
    - `save_checkpoints() -> None` (atomic write: write temp file in same dir + `os.replace`).
    - `poll_source(self, source: str, path: str) -> list[RawLogLine]`
      - Opens `path` strictly read-only (`"rb"`).
      - Handles missing file or `PermissionError` gracefully (returns `[]`, never raises).
      - Handles **rotation** (inode changed OR file header fingerprint changed) by resetting offset to `0`.
      - Handles **truncation** (`file_size < checkpoint.offset`) by resetting offset to `0`.
      - Tracks only **complete** newline-terminated lines so partial trailing writes are re-read next poll.
      - Caps read bytes to `max_bytes_per_poll` and truncates individual lines longer than `max_line_bytes`.
    - `poll_all(self, sources: dict[str, str]) -> list[RawLogLine]` — polls all configured sources independently; failure on one source never stops others.
    - `resolve_latest_path(path_or_glob: str) -> str | None` — supports explicit path or glob pattern returning newest matching file by `mtime`.

## Rules & Edge Cases
- Pure Python stdlib only (`dataclasses`, `glob`, `hashlib`, `json`, `os`, `pathlib`, `datetime`).
- Never modify, truncate, or change permissions on any input log file.
- Guarantee zero lost lines and zero duplicate lines across normal appends, rotations, truncations, and partial-line writes.

## Out of Scope
- Log normalization or redaction (Task 03).
- Daemon loop or scheduler (Tasks 09–10).

## Verification Command
`python -m unittest tests.test_collector -v`
