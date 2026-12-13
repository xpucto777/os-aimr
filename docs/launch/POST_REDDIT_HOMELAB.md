# Reddit Draft — `r/homelab` & `r/selfhosted`

**Post Type:** Image / Gallery Post (`dashboard.png`, `notifications_matrix.png`, `schedules.png`)  
**Title:** `Finally put my local Ollama box to 24/7 work: os-aimr turns OPNsense logs into daily digests & Telegram/WhatsApp alerts (100% read-only, zero cloud required)`

---

Like a lot of homelabbers, I had a local Ollama server sitting idle most of the day while my OPNsense firewall quietly generated gigabytes of logs nobody reads until something breaks.

So I built **`os-aimr`** (**AI Monitoring and Reporting**) — a native, strictly read-only plugin for **OPNsense 26.7** that polls your logs locally, runs offline deterministic rules for critical alerts, optionally asks your LAN Ollama server to summarize anomalies, and sends compact digests only to the channels you turn on.

**What it looks like in practice:**
- **Independent schedules** (`seconds` / `minutes` / `hours` / `days`) — e.g., collect every `60s`, security/system reports every `5–10m`, rollups every `6h`, daily & weekly digests.
- **9×4 notification routing matrix:** route each report/alert independently to Email (local Postfix or SMTP), Telegram, official Meta WhatsApp Cloud API (`v27.0`), or Viber — disabled channels automatically gray out and stay skipped.
- **Zero cloud required:** defaults to `offline` mode; switching to `lan_only` lets it talk strictly to your RFC1918 Ollama box (e.g. `http://192.168.1.50:11434`).
- **Strictly read-only:** runs as unprivileged `_aimr` (`UID/GID < 2000`), never touches firewall rules or core logs, and never executes commands.
- **Pure Python 3.13 stdlib:** no dependency headaches, clean 1-line uninstall (`pkg delete -y os-aimr`).

**Try it on OPNsense 26.7:**
```sh
fetch -o /usr/local/etc/pkg/repos/os-aimr.conf \
  https://xpucto777.github.io/os-aimr/os-aimr.conf
pkg update -f && pkg install os-aimr
```

- **GitHub:** https://github.com/xpucto777/os-aimr
- **pkg repo & SHA256:** https://xpucto777.github.io/os-aimr/
- **Upstream `opnsense/plugins` proposal:** https://github.com/opnsense/plugins/issues/6035

*Disclosure: Independent third-party community plugin (not affiliated with Deciso B.V. or the OPNsense Project). Always back up your config and test on a non-production box first. Developed with assistance from Google Gemini inside Antigravity.*
