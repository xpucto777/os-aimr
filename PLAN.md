# OPNsense AI Log Intelligence (`os-aimr`) — Implementation Plan

Target: **OPNsense 26.7** (`FreeBSD 15.1-RELEASE-p1`, `PHP 8.5.8`, `Python 3.13.14`).  
See [docs/VM_DISCOVERY.md](docs/VM_DISCOVERY.md) for live read-only VM findings.

## Non-Negotiable Architecture & Security Invariants

1. **Strictly read-only monitoring & reporting:** Zero shell execution, zero command generation, zero firewall/service/package API access, zero LLM tool/function calling.
2. **Daemon isolation:** `aimrd.py` runs as unprivileged user `_aimr`, reading only `/usr/local/etc/aimr/` (never `/conf/config.xml`), reading mirrored logs under `/var/log/aimr/sources/` (`0640 root:_aimr` via `/usr/local/etc/syslog-ng.conf.d/syslog-ng-aimr.conf`) plus explicitly configured readable paths, and writing strictly to `/var/db/aimr/` and `/var/log/aimr/`.
3. **Egress isolation (`egress_guard.py`):**
   - `offline` (default): block all outbound connections from AIMR.
   - `lan_only`: allow only explicitly configured RFC1918/LAN endpoints (e.g., `http://192.168.10.70:11434`).
   - `restricted_external`: allow only explicitly configured endpoints (deferred activation for cloud/WhatsApp/SMTP).
4. **Hostile log handling:** Secret redaction, normalization, deduplication, bounded context sizes, untrusted-input framing, and strict JSON schema validation on all LLM outputs.
5. **Deterministic + AI separation:** Critical alerts fire via deterministic rules even when Ollama is offline/slow. Collector, rules, LLM, reporting, and notifications fail independently.
6. **Independent schedules:** `<number>` + `<unit: seconds|minutes|hours|days>` per task with overlap protection (`skip`, `coalesce`, or single queued follow-up) and global concurrency limit.
7. **Atomic local reports:** JSON, HTML, and TXT under `/var/log/aimr/{system,security,nginx,summary,recommendations,alerts,archive}/` with retention caps. Recommendations analyze prior reports only.
8. **Zero external Python dependencies:** 100% Python 3.13 stdlib backend and `unittest` test suite.

## Sequential Atomic Tasks (`tasks/`)

Each task touches at most 1–3 files and includes a non-interactive verification command.

| # | Task File | Files |
| --- | --- | --- |
| 01 | `tasks/01-config-and-egress-guard.md` | `config.py`, `egress_guard.py`, `tests/test_egress_guard.py` |
| 02 | `tasks/02-log-collector.md` | `collector/log_collector.py`, `tests/test_collector.py` |
| 03 | `tasks/03-normalizer-and-redactor.md` | `pipeline/normalizer.py`, `pipeline/redactor.py`, `tests/test_normalizer_redactor.py` |
| 04 | `tasks/04-prompt-framing.md` | `pipeline/prompt_framing.py`, `tests/test_prompt_framing.py` |
| 05 | `tasks/05-deterministic-rules.md` | `rules/deterministic_rules.py`, `tests/test_rules.py` |
| 06 | `tasks/06-ollama-and-schema.md` | `llm/schema_validator.py`, `llm/ollama_client.py`, `tests/test_llm.py` |
| 07 | `tasks/07-report-writer-and-retention.md` | `engine/report_writer.py`, `tests/test_report_writer.py` |
| 08 | `tasks/08-recommendation-engine.md` | `engine/recommender.py`, `tests/test_recommender.py` |
| 09 | `tasks/09-scheduler.md` | `engine/scheduler.py`, `tests/test_scheduler.py` |
| 10 | `tasks/10-daemon-cli-and-notify-stubs.md` | `notify/stubs.py`, `aimrd.py`, `aimr_ctl.py` |
| 11 | `tasks/11-opnsense-model-acl-menu.md` | `Aimr.xml`, `Aimr.php`, `ACL/ACL.xml`, `Menu/Menu.xml` |
| 12 | `tasks/12-opnsense-controllers.md` | `IndexController.php`, `Api/SettingsController.php`, `Api/ServiceController.php` |
| 13 | `tasks/13-opnsense-reports-api-and-forms.md` | `Api/ReportsController.php`, `forms/general.xml` |
| 14 | `tasks/14-opnsense-views.md` | `views/OPNsense/Aimr/{index,reports,recommendations,settings}.volt` |
| 15 | `tasks/15-opnsense-service-rc-templates.md` | `actions_aimr.conf`, `+TARGETS`, templates, `rc.d/aimr`, `plugins.inc.d/aimr.inc` |
| 16 | `tasks/16-deploy-and-verify-scripts.md` | `tools/deploy_dev.sh`, `tools/verify_vm.sh` |

## Milestone Reviews & Final Verification

- Milestone review after tasks 04, 08, 12, and 16.
- Run full unit test suite, `python3 -m py_compile`, XML validation, `php -l` (on VM), deploy via `tools/deploy_dev.sh`, and verify via `tools/verify_vm.sh`.
- Pause after Step 3 before Stages 7–8 (Email & WhatsApp).
