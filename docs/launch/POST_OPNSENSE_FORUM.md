# OPNsense Forum Draft — *Development and Code Review*

**Title:** `[Community Plugin] os-aimr v0.1.0 — Strictly read-only AI Monitoring and Reporting for OPNsense 26.7`

**Recommended screenshots to attach:** `dashboard.png`, `schedules.png`, `ai_prompts.png`, `notifications_matrix.png`, `reports.png`.

---

Hello everyone,

I'm sharing an early-tester release of **`os-aimr`** (**AI Monitoring and Reporting**), a **strictly read-only** log monitoring, deterministic alerting, and evidence-backed reporting plugin built for **OPNsense 26.7** (`FreeBSD 15.1-RELEASE-p1`, `PHP 8.5`, `Python 3.13`, zero external Python dependencies).

> **Independent Community Plugin Notice:** `os-aimr` is an independent community project and is **not** affiliated with, endorsed by, or officially supported by Deciso B.V. or the OPNsense Project. Please back up your configuration and test on a non-production system first.

### Architecture & Security Boundaries
- **Monitoring & reporting only — NOT an AI agent:** Zero shell execution, zero command generation, zero firewall/service/package API mutations, zero LLM tool/function calling, and zero automatic remediation (`auto_executed: false`).
- **Unprivileged daemon isolation:** Runs as dedicated system user/group `_aimr` (`UID/GID < 2000`, e.g., `978`, so it survives OPNsense boot account pruning). Write access is strictly limited to `/var/db/aimr/` and `/var/log/aimr/`.
- **Zero mutation of core logs:** OPNsense 26.7 keeps `/var/log/{system,filter,audit,resolver,configd}` at `0700 root:wheel` (`0600` files). Instead of changing core permissions, `os-aimr` uses OPNsense's native `@include "/usr/local/etc/syslog-ng.conf.d/*.conf"` hook (`syslog-ng-aimr.conf`, `0640 root:_aimr`, rotated by `newsyslog`) to mirror read-only streams.
- **Per-plugin egress guard (`egress_guard.py`):**
  - `offline` (default): blocks all outbound connections.
  - `lan_only`: allows only explicitly listed RFC1918/ULA/loopback IP literals (rejects hostnames, link-local/metadata `169.254.0.0/16`, `0.0.0.0`).
  - `restricted_external`: explicit origin allowlist with strict TLS verification and redirects disabled.
- **Offline-capable deterministic rules:** SSH/WebGUI auth bursts, high-severity Suricata alerts, Nginx 5xx/traversal spikes, and daemon/kernel crashes trigger alerts even when no LLM is configured.
- **Locked 4-layer prompt composition:** Safe `prompts.json` (`|tojson`, `0640 root:_aimr`) with a non-overridable Security Preamble and strict JSON output contract.
- **Secrets handling:** API keys, SMTP passwords, and bot tokens live strictly in `/usr/local/etc/aimr/secrets.env` (`0640 root:_aimr`), masked in API responses, and scrubbed from audit logs/errors.

### Early-Tester Installation (`FreeBSD:15:amd64`)

```sh
fetch -o /usr/local/etc/pkg/repos/os-aimr.conf \
  https://xpucto777.github.io/os-aimr/os-aimr.conf
pkg update -f
pkg search os-aimr
pkg install os-aimr
```

Clean uninstall (preserves historical reports under `/var/log/aimr/`):

```sh
pkg delete -y os-aimr
rm -f /usr/local/etc/pkg/repos/os-aimr.conf
```

### 3 Things I'd Love Feedback On
1. **Upstream packaging structure:** Would you prefer keeping the pure-stdlib Python backend inside `opnsense/plugins`, splitting it into a separate FreeBSD port + thin MVC wrapper, or keeping `os-aimr` as a standalone community repo? (See `opnsense/plugins#6035`.)
2. **Log mirroring & rotation:** Any edge cases with `syslog-ng` drop-ins and `newsyslog` rotation on high-volume firewalls (especially filterlog)?
3. **Default deterministic rules & thresholds:** Which noisy patterns or missing critical signatures should be tuned first?

### Links & Disclosure
- **GitHub Repository:** https://github.com/xpucto777/os-aimr
- **GitHub Pages `pkg` Repo:** https://xpucto777.github.io/os-aimr/
- **Upstream Proposal Issue:** https://github.com/opnsense/plugins/issues/6035
- **AI Tooling Disclosure:** Developed with assistance from **Google Gemini** inside **Antigravity**, reviewed and tested end-to-end on a live OPNsense 26.7 (`FreeBSD 15.1-RELEASE-p1`) VM with 79 automated unit tests and full `.pkg` install/run/uninstall/reinstall verification.
