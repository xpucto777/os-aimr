# Reddit Draft — `r/LocalLLaMA`

**Post Type:** Text or Image Post (`ai_prompts.png` + `reports.png`)  
**Title:** `Using local LLMs safely on hostile firewall/Nginx logs: prompt-injection framing, strict JSON schema, and locked 4-layer prompts in os-aimr (OPNsense)`

---

One of the trickiest parts of pointing a local LLM at firewall, auth, and reverse-proxy logs is that **every HTTP URL, User-Agent, and syslog line is untrusted attacker-controlled input**.

I built **`os-aimr`** (**AI Monitoring and Reporting**), a strictly read-only OPNsense 26.7 plugin that works with a local/LAN Ollama instance (pure Python 3.13 stdlib, zero external deps). A few design choices that might be interesting to folks here:

- **No tool calling, ever:** the plugin strips/rejects `tools`, `tool_calls`, `function_call`, `command`, `shell`, and `auto_execute` in both request payloads and model outputs.
- **Per-call nonce delimiter framing:** untrusted logs are stripped of control chars, redacted of secrets (Bearer/Basic headers, cookies, tokens, private keys), checked for injection indicators, and wrapped in `<untrusted_logs_{random_nonce}>...</untrusted_logs_{random_nonce}>` with any literal nonce occurrences escaped inside log text.
- **Locked 4-layer prompt composition:** admins can customize environment context (trusted VLANs/IPs) and per-profile prompts via a safe `prompts.json` (`|tojson`), but the **Security Preamble** and **Strict JSON Output Schema Contract** are always hard-prepended/appended in Python and cannot be edited away.
- **Deterministic fallback:** critical alerts (SSH/WebGUI bursts, Suricata sev 1–2, Nginx traversal/5xx spikes, crashes) run offline first, so malformed/oversized/slow LLM responses never blind alerting.

**Question for the community:** Which **7B–14B local models** have you found most reliable at:
1. Following strict JSON schemas without markdown fences at low temperature (`0.0–0.2`)?
2. Resisting embedded prompt injections in HTTP/syslog lines?
3. Summarizing repetitive firewall noise without hallucinating findings?

Share your benchmarks or prompt tweaks in [GitHub Discussions](https://github.com/xpucto777/os-aimr/discussions)!

- **GitHub:** https://github.com/xpucto777/os-aimr
- **pkg repo:** https://xpucto777.github.io/os-aimr/
- **Upstream `opnsense/plugins` issue:** https://github.com/opnsense/plugins/issues/6035

*Disclosure: Independent community plugin (not affiliated with Deciso B.V. or OPNsense). Developed with assistance from Google Gemini inside Antigravity and tested live on OPNsense 26.7.*
