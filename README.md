# OPNsense AI Log Intelligence (`os-aili`)

A **strictly read-only** AI log monitoring, deterministic alerting, and evidence-backed reporting plugin for **OPNsense 26.7** (`FreeBSD 15.1`, `PHP 8.5`, `Python 3.13`, zero external Python dependencies).

## Architecture

```text
OPNsense syslog-ng (s_all) --mirror 0640 root:_aili--> /var/log/aili/sources/
                                                               |
                                                      [ailid.py as _aili]
                                                               |
           +---------------------------------------------------+-------------------+
           v                                                   v                   v
  Deterministic Rules                                 Multi-Provider LLM      SQLite State
  (always works offline)                              (guarded by egress)     /var/db/aili/
           |                                                   |                   |
           +-----------------------+---------------------------+                   |
                                   v                                               v
                       /var/log/aili/{security,system,nginx,                  Audit Trail
                        summary,alerts,recommendations,archive}/              audit.jsonl
```

## Quick Install (`.pkg`)

```sh
pkg add -f os-aili-0.1.0.pkg
configctl template reload OPNsense/Aili
```

Open **Services → AI Log Intelligence** in the OPNsense WebGUI (`https://192.168.30.1`).

## LAN Ollama Quickstart (`http://192.168.10.70:11434`)

1. Navigate to **Services → AI Log Intelligence → Settings**.
2. On **General & Security**:
   - Check **Enable AI Log Intelligence**.
   - Set **Egress Mode** to `lan_only`.
   - Set **Allowed Endpoints** to `http://192.168.10.70:11434`.
3. On **LLM Providers**:
   - Provider Type: `Ollama (Local / LAN)`.
   - Provider Base URL: `http://192.168.10.70:11434`.
   - Model Name: `qwen2.5:7b` (or your loaded tag).
4. Click **Apply** and then **Test LLM Connection**.

## Supported Integrations
- **LLM Providers:** Ollama, OpenAI-Compatible / LAN Integration Relay (OpenAI, Alibaba/Qwen DashScope, DeepSeek, Mistral, xAI/Grok), Google Gemini REST, Anthropic Messages API.
- **Notifications:** SMTP (`local_postfix`, `external_smtp`, `authenticated_smtp`) and official Meta WhatsApp Business Platform Cloud API (or LAN Integration Relay).

## Uninstall

```sh
pkg delete -y os-aili
```
Historical reports under `/var/log/aili/` are preserved on uninstall. Core OPNsense logs, firewall rules, and `/conf/config.xml` are never modified.
