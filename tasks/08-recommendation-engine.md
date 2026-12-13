# Task 08: Historical Report-Based Recommendation Engine

## Objective
Implement the human-only recommendation engine that analyzes prior reports under `/var/log/aili/` (never live raw logs, never executing any actions) and emits evidence-backed recommendations, plus unit tests.

## Exact Files
1. `src/opnsense/scripts/OPNsense/Aili/engine/recommender.py`
2. `tests/test_recommender.py`

## Contracts
- `engine/recommender.py`:
  - `generate_recommendations(report_dir: str, lookback_limit: int = 30) -> dict`:
    - Reads recent JSON reports strictly from `("security", "system", "nginx", "alerts", "summary")` under `report_dir`.
    - Aggregates recurring alerts, rule IDs, severities, and findings across multiple reports.
    - Produces deterministic, human-only remediation guidance dicts (`title`, `priority`, `rationale`, `evidence_report_ids`, `manual_steps`), e.g.:
      - Repeated `ssh_auth_burst` -> recommend key-only SSH, rate limiting, restrict management subnet.
      - Repeated `webgui_auth_burst` -> recommend MFA/2FA, restrict WebGUI access to admin VLAN.
      - Repeated `suricata_high_severity` -> recommend reviewing Suricata alert SIDs and upstream exposure.
      - Repeated `nginx_5xx_or_traversal` -> recommend checking backend health and WAF/Nginx rules.
      - Repeated `service_crash_or_kernel_panic` -> recommend checking memory/storage health and service crash logs.
      - Repeated `prompt_injection_flags` -> recommend keeping AILI in offline/lan_only mode and verifying log source trust.
    - Returns report-compatible dict with `generated_at`, `source_report_count`, `analysis_mode: "deterministic_historical"`, `execution_allowed: False`, `recommendations: list[dict]`.

## Rules & Edge Cases
- Pure Python stdlib only.
- Must NEVER invoke shell commands, config APIs, or modify firewall rules.
- Handles missing/empty/corrupt prior reports gracefully.

## Out of Scope
- Writing report files to disk (caller uses `report_writer.write_atomic_report`).

## Verification Command
`python -m unittest tests.test_recommender -v`
