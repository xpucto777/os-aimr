**Important notices**
Before you add a new report, we ask you kindly to acknowledge the following:

- [x] I have read the contributing guide lines at https://github.com/opnsense/plugins/blob/master/CONTRIBUTING.md
- [x] I have searched the existing issues, open and closed, and I'm convinced that mine is new.
- [x] When the request is meant for an existing plugin, I've added its name to the title.

**Is your feature request related to a problem? Please describe.**
OPNsense administrators who want automated log triage, anomaly summaries, and evidence-backed operational reporting currently lack a native, **strictly read-only** plugin that works offline with deterministic rules and can optionally use a local/LAN Ollama instance without introducing an autonomous AI agent or exposing firewall logs to external services by default.

**Describe the solution you'd like**
Introduce a new community plugin proposed as **`os-aimr`** (`sysutils/aimr` — open to `net-mgmt` or `security` if maintainers prefer another category): **AI Monitoring and Reporting**.

Main functionality:
- **Zero external Python dependencies:** 100% pure Python 3.13 stdlib (empty `PLUGIN_DEPENDS`).
- **Read-only mirrored log collection:** uses OPNsense's native `@include "/usr/local/etc/syslog-ng.conf.d/*.conf"` drop-in (`syslog-ng-aimr.conf`, `0640 root:_aimr`, rotated by `newsyslog`) so existing `/var/log/*` permissions and core OPNsense files are never modified.
- **Offline-capable deterministic critical rules:** detects SSH/WebGUI authentication bursts, high-severity Suricata alerts, Nginx 5xx/traversal spikes, and daemon/kernel crashes even when no LLM is configured.
- **Optional multi-provider LLM enrichment:** local/LAN Ollama, OpenAI-compatible / LAN Integration Relay, Google Gemini REST, and Anthropic Messages API with strict JSON schema validation and zero tool/function calling.
- **Locked 4-layer prompt composition (`AI Prompts` tab):** safe `prompts.json` template (`|tojson`, `0640 root:_aimr`) with non-overridable Security Preamble and strict JSON output contract.
- **Optional notifications (disabled by default):** Email (local Postfix / LAN relay / authenticated SMTP), official Meta WhatsApp Business Cloud API (`v27.0`), Telegram Bot API, and Rakuten Viber Bot API with a dynamic 9×4 routing matrix and per-channel failure isolation.
- **OPNsense 26.7 MVC UI:** `Services → AI Monitoring and Reporting` (`Dashboard`, `Reports` with `Local Reports` / `Security Events` / `Recommendations`, and 10-tab `Configuration Settings`), 100% `<help>` coverage across all 78 fields, masked secrets in `secrets.env`.

Security architecture:
- Dedicated unprivileged system user/group `_aimr` (`UID/GID < 2000`, e.g., `978` so it survives OPNsense boot account pruning).
- Zero shell execution, zero command generation, zero firewall/service/package API mutations, zero LLM tool/function calling.
- Strict `egress_guard.py` (`offline` default, `lan_only` RFC1918/ULA/loopback IP literals only, `restricted_external` explicit allowlist with TLS verification and HTTP redirects disabled).
- Hostile log handling: secret redaction, control-character stripping, unique nonce delimiter framing, strict JSON schema validation, XSS-safe HTML/UI escaping.

**Describe alternatives you've considered**
Given the `CONTRIBUTING.md` note on initial codebase size, I would appreciate maintainer guidance on the preferred implementation approach:
1. Splitting the Python backend into a standalone FreeBSD port + thin `opnsense/plugins` MVC wrapper.
2. A minimal Phase-1 PR (local-only collector + deterministic rules + MVC reports, adding optional LLM/notification integrations in follow-up PRs).
3. Maintaining `os-aimr` as a standalone third-party community repository.

**Additional context**
- **AI Tooling Disclosure:** This plugin was developed with assistance from **Google Gemini** inside **Antigravity** (Google DeepMind agentic coding IDE), with all code, security boundaries, and live OPNsense 26.7 `.pkg` lifecycle tests reviewed and verified on a dedicated FreeBSD 15.1-RELEASE-p1 / OPNsense 26.7 VM.
- **Standalone Repository:** https://github.com/xpucto777/os-aimr
- **Release `v0.1.0`:** https://github.com/xpucto777/os-aimr/releases/tag/v0.1.0 (`os-aimr-0.1.0.pkg`, `FreeBSD:15:amd64`, verified `pkg add`, `service aimr onestart/status/onestop`, `_aimr` isolation, `pkg delete`, and native `pkg repo` + `pkg search os-aimr`)
- **Early-tester `pkg` repo config:** https://xpucto777.github.io/os-aimr/os-aimr.conf
- **Maintenance Commitment:** I am committed to maintaining `os-aimr`, responding to review feedback, and keeping compatibility with current OPNsense releases.
