# OPNsense AI Monitoring and Reporting (`os-aimr`)

> **Independent Community Plugin Notice:** `os-aimr` is an independent community project and is **not** affiliated with, endorsed by, or officially supported by Deciso B.V. or the OPNsense Project. Always back up your OPNsense configuration and test on a non-production system first.

A **strictly read-only** AI log monitoring, deterministic alerting, and evidence-backed reporting plugin for **OPNsense 26.7** (`FreeBSD 15.1`, `PHP 8.5`, `Python 3.13`, zero external Python dependencies).

- **Monitoring & reporting only — NOT an AI agent:** Zero shell execution, zero command generation, zero firewall/service API mutations, zero LLM tool/function calling, and zero automatic remediation.
- **Unprivileged isolation:** Runs as dedicated system user `_aimr` (`UID/GID < 2000`), reads mirrored `syslog-ng` streams (`0640 root:_aimr` + `newsyslog` rotation), and never modifies core `/var/log/*` permissions or `/conf/config.xml`.
- **Strict egress isolation:** Defaults to `offline` (all outbound blocked); supports `lan_only` (RFC1918/ULA/loopback IP literals only) and `restricted_external` (explicit allowlist, TLS verification enabled, redirects disabled).

---

## Screenshots

| Dashboard | Report & Task Schedules |
| --- | --- |
| ![OPNsense AI Monitoring and Reporting Dashboard](docs/screenshots/dashboard.png) | ![Compact One-Row-Per-Report Schedules Table](docs/screenshots/schedules.png) |

| AI Prompts (Locked 4-Layer Guardrails) | Dynamic 9×4 Notifications Routing Matrix |
| --- | --- |
| ![AI Prompts Tab with Locked Guardrails](docs/screenshots/ai_prompts.png) | ![Notifications 9x4 Routing Matrix](docs/screenshots/notifications_matrix.png) |

| Local Reports Viewer (XSS-Safe) |
| --- |
| ![Local Reports Viewer](docs/screenshots/reports.png) |

---

## Sample Output

Below is a sanitized example of a Schema `1.0` security finding and historical remediation recommendation (see [docs/SCHEMA.md](docs/SCHEMA.md)):

```json
{
  "schema_version": "1.0",
  "report_type": "security",
  "execution": {
    "analysis_mode": "llm_enriched",
    "llm_status": "ok",
    "llm_profile": "primary"
  },
  "severity": "high",
  "summary": "Repeated failed SSH login attempts observed from an external address; deterministic rule ssh_auth_burst triggered.",
  "findings": [
    {
      "finding_id": "fnd_a1b2c3d4e5f60718",
      "category": "security",
      "title": "SSH authentication failure burst",
      "severity": "high",
      "confidence": 0.92,
      "detection_source": "hybrid",
      "affected_service": "sshd",
      "observed_facts": [
        "12 failed password attempts logged over 3 minutes in audit_20261213.log."
      ],
      "evidence": {
        "source_logs": ["audit"],
        "event_count": 12
      },
      "recommended_investigation": [
        "Verify source IP under System -> Log Files -> Audit and confirm SSH key-only auth."
      ]
    }
  ]
}
```

Historical recommendation (`auto_executed: false` — human review only):

```json
{
  "recommendation_id": "rec_9f8e7d6c5b4a3210",
  "fingerprint": "ssh_auth_burst:hardening",
  "severity": "high",
  "priority": "p2",
  "suggested_action": "Harden SSH access against brute-force attempts",
  "expected_benefit": "Reduces brute-force exposure and unauthorized access risk.",
  "risk_and_side_effects": "Disabling password logins can lock out operators without verified SSH keys.",
  "validation": "Verify key-based SSH login in a second session before closing existing access.",
  "status": "recurring",
  "auto_executed": false
}
```

---

## Quick Install (OPNsense 26.7 / `FreeBSD:15:amd64`)

```sh
fetch -o /usr/local/etc/pkg/repos/os-aimr.conf \
  https://xpucto777.github.io/os-aimr/os-aimr.conf
pkg update -f
pkg search os-aimr
pkg install os-aimr
```

**Clean 1-line uninstall** (preserves historical reports under `/var/log/aimr/`):

```sh
pkg delete -y os-aimr
```

Direct `.pkg` download and `SHA256SUMS`: [Release v0.1.0](https://github.com/xpucto777/os-aimr/releases/tag/v0.1.0).

---

## Architecture

```text
OPNsense syslog-ng (s_all) --mirror 0640 root:_aimr--> /var/log/aimr/sources/
                                                               |
                                                      [aimrd.py as _aimr]
                                                               |
           +---------------------------------------------------+-------------------+
           v                                                   v                   v
  Deterministic Rules                                 Multi-Provider LLM      SQLite State
  (always works offline)                              (guarded by egress)     /var/db/aimr/
           |                                                   |                   |
           +-----------------------+---------------------------+                   |
                                   v                                               v
                       /var/log/aimr/{security,system,nginx,                  Audit Trail
                        summary,alerts,recommendations,archive}/              audit.jsonl
```

## LAN Ollama Quickstart (`http://192.168.1.50:11434`)

1. Navigate to **Services → AI Monitoring and Reporting → Configuration Settings**.
2. On **General & Security**:
   - Check **Enable AI Monitoring and Reporting**.
   - Set **Egress Mode** to `lan_only`.
   - Set **Allowed Endpoints** to `http://192.168.1.50:11434`.
3. On **LLM Providers**:
   - Provider Type: `Ollama (Local / LAN)`.
   - Provider Base URL: `http://192.168.1.50:11434`.
   - Model Name: `qwen2.5:7b` (or your loaded tag).
4. Click **Apply** and then **Test LLM Connection**.

## Supported Integrations
- **LLM Providers:** Ollama, OpenAI-Compatible / LAN Integration Relay (OpenAI, Alibaba/Qwen DashScope, DeepSeek, Mistral, xAI/Grok), Google Gemini REST, Anthropic Messages API.
- **Notifications (all optional & disabled by default):** Email (`local_postfix`, `external_smtp`, `authenticated_smtp`), official Meta WhatsApp Business Platform Cloud API (`v27.0`), Telegram Bot API, and Rakuten Viber Bot API with a dynamic 9×4 routing matrix.

## Documentation & Community
- **Security model:** [SECURITY.md](SECURITY.md)
- **JSON schemas (`1.0`):** [docs/SCHEMA.md](docs/SCHEMA.md)
- **Upstream proposal:** [opnsense/plugins#6035](https://github.com/opnsense/plugins/issues/6035)
- **Community discussions:** Share Ollama model benchmarks & prompt tweaks in [GitHub Discussions](https://github.com/xpucto777/os-aimr/discussions).

## License
2-Clause BSD License — see [LICENSE](LICENSE).
