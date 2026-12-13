# Task 07: Atomic Local Report Writer & Retention Manager

## Objective
Implement atomic JSON, HTML, and TXT report writing under `/var/log/aimr/{system,security,nginx,summary,recommendations,alerts,archive}/` with XSS-safe HTML escaping and retention caps, plus unit tests.

## Exact Files
1. `src/opnsense/scripts/OPNsense/Aimr/engine/report_writer.py`
2. `tests/test_report_writer.py`

## Contracts
- `engine/report_writer.py`:
  - `REPORT_CATEGORIES = ("system", "security", "nginx", "summary", "recommendations", "alerts", "archive")`
  - `ensure_report_dirs(base_dir: str) -> None` — creates all category subdirectories safely (`0o750`).
  - `write_atomic_report(base_dir: str, category: str, report_id: str, payload: dict) -> dict[str, str]`:
    - Validates `category in REPORT_CATEGORIES` and sanitizes `report_id` (alphanumeric, `-`, `_` only — prevents path traversal).
    - Writes three files atomically (temp file in same directory + `os.replace`):
      - `{base_dir}/{category}/{report_id}.json`
      - `{base_dir}/{category}/{report_id}.txt`
      - `{base_dir}/{category}/{report_id}.html` (strictly escapes all untrusted text via `html.escape`)
    - Also updates `{base_dir}/{category}/latest.json` atomically.
    - Returns dict `{"json": path, "txt": path, "html": path}`.
  - `list_reports(base_dir: str, category: str, limit: int = 50) -> list[dict]` — returns newest-first report summaries from `.json` files (excluding `latest.json`).
  - `apply_retention(base_dir: str, max_age_days: int = 30, max_reports_per_category: int = 200) -> int` — deletes expired/excess report triplets (`.json`, `.txt`, `.html`) in non-`archive` categories while preserving `latest.json`, returning count of removed files.

## Rules & Edge Cases
- Pure Python stdlib only (`html`, `json`, `os`, `pathlib`, `re`, `time`).
- All HTML output must escape `<`, `>`, `&`, `"`, `'` to prevent stored XSS from malicious log lines.
- No path traversal allowed via `report_id` or `category`.

## Out of Scope
- Recommendation generation (Task 08).

## Verification Command
`python -m unittest tests.test_report_writer -v`
