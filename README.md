# OPNsense AI Monitoring and Reporting (`os-aimr`)

> **Independent Community Plugin Notice:** `os-aimr` is an independent community project and is **not** affiliated with, endorsed by, or officially supported by Deciso B.V. or the OPNsense Project. Always back up your OPNsense configuration and test on a non-production system first.

A **strictly read-only** AI log monitoring, deterministic alerting, and evidence-backed reporting plugin for **OPNsense 26.7** (`FreeBSD 15.1`, `PHP 8.5`, `Python 3.13`, zero external Python dependencies).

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

## Quick Install (`.pkg`)

```sh
pkg add -f os-aimr-0.1.0.pkg
configctl template reload OPNsense/Aimr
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
pkg delete -y os-aimr
```
Historical reports under `/var/log/aimr/` are preserved on uninstall. Core OPNsense logs, firewall rules, and `/conf/config.xml` are never modified.
