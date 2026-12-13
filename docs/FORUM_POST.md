**Title:** `[Community Plugin] os-aimr v0.1.0 — Read-only AI Monitoring and Reporting for OPNsense 26.7`

Hello everyone,

I am sharing an early-tester release of **`os-aimr`** (**AI Monitoring and Reporting**), a **strictly read-only** log monitoring, deterministic alerting, and evidence-backed reporting plugin for **OPNsense 26.7** (`FreeBSD 15.1`, `PHP 8.5`, `Python 3.13`, zero external Python dependencies).

> **Independent Community Plugin Disclaimer:** `os-aimr` is an independent community project and is **not** affiliated with, endorsed by, or officially supported by Deciso B.V. or the OPNsense Project. Please back up your configuration and test on a non-production system first.

### Key Security Guarantees
- **Monitoring & reporting only — NOT an AI agent:** zero shell execution, zero firewall/service API mutations, zero LLM tool/function calling, and zero automatic remediation.
- **Unprivileged isolation:** runs as dedicated system user `_aimr` (`UID/GID < 2000`), reads mirrored `syslog-ng` streams (`0640 root:_aimr` + `newsyslog` rotation), and never modifies core `/var/log/*` permissions or `/conf/config.xml`.
- **Egress guard:** defaults to `offline` (all outbound blocked); supports `lan_only` (RFC1918 IP literals only, e.g. local Ollama at `http://192.168.10.70:11434`) and `restricted_external` (explicit allowlist, TLS verification enabled, redirects disabled).
- **Offline-capable deterministic rules:** critical alerts fire even when no LLM is configured.
- **Optional LLM & Notification Integrations:** Ollama, OpenAI-compatible / LAN Relay, Gemini, Anthropic, Email (local Postfix / SMTP), official Meta WhatsApp Cloud API (`v27.0`), Telegram Bot API, and Rakuten Viber Bot API with a dynamic 9×4 routing matrix.
- **Locked 4-layer AI Prompts tab:** customize profile prompts & environment notes in safe `prompts.json` while keeping the Security Preamble and strict JSON output contract locked.

### Early-Tester Installation (OPNsense 26.7 / `FreeBSD:15:amd64`)

```sh
fetch -o /usr/local/etc/pkg/repos/os-aimr.conf \
  https://<GITHUB_USER>.github.io/os-aimr/os-aimr.conf
pkg update -f
pkg search os-aimr
pkg install os-aimr
```

Then open **Services → AI Monitoring and Reporting → Configuration Settings**.

To uninstall (preserves historical reports under `/var/log/aimr/`):
```sh
pkg delete -y os-aimr
rm -f /usr/local/etc/pkg/repos/os-aimr.conf
```

### Links & Transparency
- **GitHub Repository:** `https://github.com/<GITHUB_USER>/os-aimr`
- **Upstream Proposal Issue:** *(link to `opnsense/plugins` issue once posted)*
- **AI Tooling Disclosure:** Developed with assistance from **Google Gemini** inside **Antigravity**, tested on a live OPNsense 26.7 (`FreeBSD 15.1-RELEASE-p1`) VM with 79 automated unit tests and full `.pkg` install/run/uninstall/reinstall verification.

Feedback, code review, and edge-case reports are very welcome!
