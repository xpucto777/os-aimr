# Task 10: Notification Stubs, Daemon (`aimrd.py`), and CLI Control (`aimr_ctl.py`)

## Objective
Wire all Python backend modules together into the unprivileged daemon (`aimrd.py`), local CLI tool (`aimr_ctl.py`), and disabled-by-default notification stubs (`notify/stubs.py`).

## Exact Files
1. `src/opnsense/scripts/OPNsense/Aimr/notify/stubs.py`
2. `src/opnsense/scripts/OPNsense/Aimr/aimrd.py`
3. `src/opnsense/scripts/OPNsense/Aimr/aimr_ctl.py`

## Contracts
- `notify/stubs.py`:
  - `class NotificationStub`: `channel: str`, `enabled: bool = False`, `send(alert: dict) -> dict` returning `{"channel": ..., "sent": False, "reason": "disabled_in_local_baseline"}` (never performs network I/O).
  - `get_default_notifiers() -> list[NotificationStub]` for `email` and `whatsapp`.
- `aimrd.py`:
  - Reads ONLY `config.load_config(config_path)` (never `/conf/config.xml`).
  - Initializes `EgressGuard`, `LogCollector`, `DeterministicRulesEngine`, `OllamaClient` (only if `ollama_url` set and allowed by `egress_guard`), `TaskScheduler`, and report dirs under `cfg.report_dir`.
  - Registers independent scheduled tasks:
    - `collect_and_alert` (default 60s): poll logs -> normalize -> deduplicate -> evaluate deterministic rules -> write `alerts` report if triggered (and update `db_dir/state.json`).
    - `security_report` (default 300s): write `security` report (LLM-enriched if available and allowed; deterministic fallback if offline/error).
    - `system_report` (default 300s): write `system` report.
    - `summary_report` (default 900s): write `summary` report + run `apply_retention`.
    - `recommendations` (default 1800s): run `generate_recommendations(cfg.report_dir)` -> write `recommendations` report.
  - Writes heartbeat/status JSON atomically to `{cfg.db_dir}/status.json` (`pid`, `egress_mode`, `ollama_status`, `last_tick`, `scheduler`).
  - Handles `SIGTERM`/`SIGINT` cleanly for shutdown.
  - Supports `--config PATH` and `--once` flag (runs one complete cycle across all tasks synchronously and exits `0`, used by `verify_vm.sh`).
- `aimr_ctl.py`:
  - Read-only CLI helper called by `configd` actions:
    - `status`: prints JSON from `{db_dir}/status.json` (plus `{"running": bool}`)
    - `list-reports <category> [limit]`: prints JSON list of reports
    - `get-report <category> <report_id> [json|txt|html]`: prints report contents safely (strict path validation)
    - `run-once [--config PATH]`: invokes `aimrd.run_once(...)` and prints JSON summary
    - `health`: checks egress mode and optional Ollama `/api/tags`
    - `check-config`: validates `aimr.conf` and exits `0` or `1`

## Rules & Edge Cases
- Pure Python stdlib only.
- Zero shell execution (`subprocess`, `os.system`, `popen` strictly forbidden).
- All modules must work when invoked directly as `python3 /usr/local/opnsense/scripts/OPNsense/Aimr/aimrd.py`.

## Out of Scope
- OPNsense PHP/XML files (Tasks 11–14).

## Verification Command
`python -m py_compile src/opnsense/scripts/OPNsense/Aimr/notify/stubs.py src/opnsense/scripts/OPNsense/Aimr/aimrd.py src/opnsense/scripts/OPNsense/Aimr/aimr_ctl.py`
