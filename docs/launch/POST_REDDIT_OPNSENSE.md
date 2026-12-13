# Reddit Draft — `r/opnsense`

**Post Type:** Image / Gallery Post  
**Suggested Screenshots (3):** `dashboard.png`, `schedules.png`, `notifications_matrix.png`  
**Title:** `I built os-aimr — a strictly read-only OPNsense plugin for local Ollama log analysis & reporting (zero firewall write access, defaults to Offline)`

---

Sharing an early-tester release of **`os-aimr`** (**AI Monitoring and Reporting**) for **OPNsense 26.7** (`FreeBSD 15.1`, pure Python 3.13 stdlib — zero extra packages).

I wanted automated triage and clean daily digests of firewall, auth, Suricata, and Nginx logs using a **local Ollama box**, without putting an autonomous agent anywhere near my firewall.

**Safety boundaries by design:**
- **Strictly read-only:** zero shell execution, zero firewall/service API access, zero LLM tool/function calling, and zero auto-remediation (`auto_executed: false`).
- **Defaults to `offline` mode:** blocks all outbound network requests from the plugin until you explicitly switch to `lan_only` (RFC1918 IP literals only) or `restricted_external`.
- **Unprivileged `_aimr` user (`UID/GID < 2000`):** reads mirrored `syslog-ng` drop-in logs (`0640 root:_aimr` + `newsyslog` rotation), so core `/var/log/*` permissions and `/conf/config.xml` are never touched.
- **Works even without an LLM:** deterministic rules catch SSH/WebGUI auth bursts, high-severity Suricata alerts, Nginx 5xx/traversal spikes, and daemon crashes offline.
- **Optional integrations (all off by default):** local/LAN Ollama, OpenAI-compatible/Relay, Gemini, Anthropic, plus Email (local Postfix / SMTP), official Meta WhatsApp Cloud API (`v27.0`), Telegram, and Viber via a 9×4 routing matrix.

**Install on OPNsense 26.7:**
```sh
fetch -o /usr/local/etc/pkg/repos/os-aimr.conf \
  https://xpucto777.github.io/os-aimr/os-aimr.conf
pkg update -f && pkg install os-aimr
```

**Uninstall (1 line, preserves saved reports):**
```sh
pkg delete -y os-aimr
```

**Links:**
- GitHub: https://github.com/xpucto777/os-aimr
- pkg repo & install page: https://xpucto777.github.io/os-aimr/
- Upstream `opnsense/plugins` proposal: https://github.com/opnsense/plugins/issues/6035

*Disclosure: Independent third-party community plugin (not affiliated with Deciso B.V. or the OPNsense Project). Always back up your config and test in a non-production environment first. Developed with assistance from Google Gemini inside Antigravity and verified on a live OPNsense 26.7 VM.*
