# Security Policy & Threat Model (`os-aili`)

## Core Security Guarantees
- **Strictly read-only monitoring:** Zero shell execution, zero command generation, zero OPNsense firewall/service/package API mutations, zero automatic remediation.
- **Unprivileged daemon isolation:** Runs as `_aili` (system UID/GID `< 2000`, survives OPNsense boot account pruning) with write access limited strictly to `/var/db/aili/` and `/var/log/aili/`.
- **Zero core log mutation:** Reads mirrored `syslog-ng` drop-in streams (`0640 root:_aili` under `/var/log/aili/sources/`), rotated independently via `/usr/local/etc/newsyslog.conf.d/aili.conf`.
- **Egress isolation (`egress_guard.py`):**
  - `offline` (default): blocks all outbound network requests.
  - `lan_only`: allows only explicitly listed RFC1918/ULA/loopback IP literals (rejects hostnames, link-local/metadata `169.254.0.0/16`, `0.0.0.0`).
  - `restricted_external`: allows only explicitly listed origins with strict TLS verification (`ssl.create_default_context()`) and HTTP redirects disabled.
- **Hostile log handling:** Secret redaction, control-character stripping, unique nonce delimiter framing, bounded context sizes, strict JSON schema validation (rejects `tools`, `tool_calls`, `function_call`, `command`, `shell`, `auto_execute`).
- **Secret handling:** API keys, SMTP passwords, and WhatsApp tokens reside strictly in `/usr/local/etc/aili/secrets.env` (`0640 root:_aili`), masked in WebGUI API responses, and redacted from audit logs/reports.

## Reporting Vulnerabilities
Please open a private security advisory on the plugin repository with reproduction steps and affected version.
