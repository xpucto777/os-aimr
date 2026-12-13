- [x] I have read `CONTRIBUTING.md`.
- [x] I have searched existing issues and pull requests for duplicates (`"AI log monitoring"`, `"aimr"`).

### Proposed Package Name
`os-aimr` (`sysutils/aimr`) — open to `net-mgmt` or `security` if maintainers prefer another category.

### Purpose
Provide OPNsense administrators with a **strictly read-only** local-first log monitoring, deterministic alerting, and evidence-backed reporting plugin that can optionally use a LAN Ollama server (or explicitly allowlisted LLM/notification endpoints) without ever acting as an autonomous agent.

### Main Functionality
- **Zero-dependency Python 3.13 backend** (100% pure stdlib, empty `PLUGIN_DEPENDS`).
- **Read-only mirrored log collection:** uses OPNsense's native `@include "/usr/local/etc/syslog-ng.conf.d/*.conf"` drop-in (`syslog-ng-aimr.conf`, `0640 root:_aimr` + `newsyslog` rotation) so existing `/var/log/*` permissions and core files are never modified.
- **Deterministic critical rules (offline-capable):** detects SSH/WebGUI auth bursts, high-severity Suricata alerts, Nginx 5xx/traversal spikes, and daemon/kernel crashes even when no LLM is configured.
- **Optional multi-provider LLM enrichment:** Ollama (local/LAN), OpenAI-compatible / LAN Integration Relay, Google Gemini REST, and Anthropic Messages API with strict JSON schema validation and zero tool/function calling.
- **Locked 4-layer prompt composition (`AI Prompts` tab):** safe `prompts.json` template (`|tojson`, `0640 root:_aimr`) with non-overridable Security Preamble and JSON Output Contract.
- **Multi-channel notifications (disabled by default):** Email (local Postfix / LAN relay / authenticated SMTP), official Meta WhatsApp Business Cloud API (`v27.0`), Telegram Bot API, and Rakuten Viber Bot API with a dynamic 9×4 routing matrix and strict per-channel failure isolation.
- **OPNsense 26.7 MVC UI:** `Services → AI Monitoring and Reporting` (`Dashboard`, `Reports` with `Local Reports` / `Security Events` / `Recommendations`, and 10-tab `Configuration Settings`), 100% `<help>` coverage across all 78 fields, masked secrets in `secrets.env`.

### Security Architecture
- Runs as dedicated unprivileged system user/group `_aimr` (`UID/GID < 2000`, e.g., `978`).
- Zero shell execution, zero command generation, zero firewall/service/package API mutations, zero LLM tool/function calling.
- Strict `egress_guard.py` (`offline` default, `lan_only` RFC1918/ULA/loopback IP literals only, `restricted_external` explicit allowlist with TLS verification and redirects disabled).
- Hostile log handling: secret redaction, control-character stripping, unique nonce delimiter framing, strict JSON schema validation, XSS-safe HTML/UI escaping.

### Implementation Approach (Maintainer Feedback Requested)
Given the `CONTRIBUTING.md` note on initial codebase size, I would appreciate guidance on whether maintainers prefer:
1. Splitting the Python backend into a standalone FreeBSD port + thin `opnsense/plugins` MVC wrapper,
2. A minimal Phase-1 PR (local-only collector + deterministic rules + MVC reports, adding optional LLM/notification integrations in follow-up PRs), or
3. Maintaining `os-aimr` as a standalone third-party community repository.

### AI Tooling Disclosure
This plugin was developed with assistance from **Google Gemini** inside **Antigravity** (Google DeepMind agentic coding IDE), with all code, security boundaries, and live OPNsense 26.7 `.pkg` lifecycle tests reviewed and verified on a dedicated FreeBSD 15.1 / OPNsense 26.7 VM.

### Standalone Repository & Test Package
- Repository: https://github.com/xpucto777/os-aimr
- Release `v0.1.0`: https://github.com/xpucto777/os-aimr/releases/tag/v0.1.0 (`os-aimr-0.1.0.pkg`, `FreeBSD:15:amd64`, verified `pkg add`, `service aimr onestart/status/onestop`, `_aimr` isolation, `pkg delete`, and native `pkg repo` + `pkg search os-aimr`)
- Early-tester `pkg` repo config: https://xpucto777.github.io/os-aimr/os-aimr.conf

### Maintenance Commitment
I am committed to maintaining `os-aimr`, responding to review feedback, and keeping compatibility with current OPNsense releases.
