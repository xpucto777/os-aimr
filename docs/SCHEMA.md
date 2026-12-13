# OPNsense AI Log Intelligence (`os-aili`) — JSON Schema Specification (`1.0`)

All structured artifacts produced by `os-aili` carry `"schema_version": "1.0"`.
Every LLM response is strictly validated against the Finding/Analysis contract before storage or display. No schema permits executable commands, tool calls, or automatic remediation fields.

## 1. Shared Finding Object

```json
{
  "finding_id": "fnd_0123456789abcdef",
  "category": "security | system | nginx | network | dns | dhcp | auth | integrity",
  "title": "Short factual title",
  "severity": "info | low | medium | high | critical",
  "confidence": 0.85,
  "detection_source": "deterministic | llm | hybrid",
  "affected_service": "sshd | webgui | suricata | nginx | unbound | kernel | system",
  "affected_asset": "OPNsense.internal or client IP/host",
  "observed_facts": ["Factual statement backed by source log lines"],
  "model_interpretation": "Optional concise interpretation (empty when deterministic-only)",
  "inferred_possibilities": ["Plausible hypotheses clearly separated from facts"],
  "evidence": {
    "source_logs": ["audit", "filter"],
    "event_count": 12,
    "first_seen": "2026-12-13T09:00:00+00:00",
    "last_seen": "2026-12-13T09:04:12+00:00",
    "source_refs": [
      {
        "source": "audit",
        "path": "/var/log/aili/sources/audit/audit_20261213.log",
        "line_no": 42,
        "offset": 0,
        "timestamp": "2026-12-13T09:00:00+00:00",
        "excerpt": "Redacted log excerpt (secrets removed)"
      }
    ]
  },
  "recommended_investigation": ["Read-only human verification steps"]
}
```

## 2. Local Analysis Report

Stored atomically as `{report_id}.json`, `{report_id}.txt`, and `{report_id}.html` (plus `latest.json`) under `/var/log/aili/{system,security,nginx,summary,recommendations,alerts,archive}/`.

```json
{
  "schema_version": "1.0",
  "report_id": "security_20261213T090000Z",
  "report_type": "system | security | nginx | summary | daily | weekly | alerts | recommendations",
  "plugin_version": "0.1.0",
  "created_at": "2026-12-13T09:00:00+00:00",
  "analysis_period": {
    "start": "2026-12-13T08:55:00+00:00",
    "end": "2026-12-13T09:00:00+00:00"
  },
  "sources": {
    "active": ["system", "filter", "audit", "resolver"],
    "collection_gaps": [
      {
        "source": "suricata",
        "status": "source_unavailable",
        "reason": "file not found"
      }
    ]
  },
  "execution": {
    "analysis_mode": "deterministic | llm_enriched | hybrid",
    "llm_status": "disabled | ok | fallback | error | egress_blocked",
    "llm_profile": "",
    "limitations": ["No active LLM configured; deterministic analysis only."]
  },
  "severity": "info | low | medium | high | critical",
  "summary": "Executive summary text",
  "findings": [],
  "alerts": [],
  "recommendations": []
}
```

## 3. Critical Alert

```json
{
  "schema_version": "1.0",
  "alert_id": "alt_0123456789abcdef",
  "dedup_key": "ssh_auth_burst|global",
  "rule_id": "ssh_auth_burst",
  "severity": "critical | high | medium | low",
  "status": "active | suppressed | escalated | resolved",
  "escalation_level": 1,
  "cooldown_until": "2026-12-13T09:05:00+00:00",
  "title": "SSH authentication failure burst",
  "description": "Detected 5 failed SSH authentication attempts in batch.",
  "count": 5,
  "first_seen": "2026-12-13T09:00:00+00:00",
  "last_seen": "2026-12-13T09:00:10+00:00",
  "evidence_summary": {
    "event_count": 5,
    "source_refs": ["audit:1", "audit:2"]
  },
  "llm_enrichment": null,
  "notifications": [
    {
      "channel": "email | whatsapp",
      "sent": false,
      "status": "skipped | sent | failed | blocked",
      "detail": "",
      "timestamp": "2026-12-13T09:00:11+00:00"
    }
  ]
}
```

## 4. Historical Recommendation

Recommendations analyze **prior reports only** and strictly enforce `"auto_executed": false`.

```json
{
  "schema_version": "1.0",
  "recommendation_id": "rec_0123456789abcdef",
  "fingerprint": "ssh_auth_burst:hardening",
  "finding": "Recurring SSH authentication failure bursts",
  "evidence": {
    "report_ids": ["alerts_20261213T090000Z", "security_20261213T090500Z"],
    "occurrence_count": 2
  },
  "severity": "critical | high | medium | low | info",
  "priority": "p1 | p2 | p3 | p4",
  "suggested_action": "Harden SSH access against brute-force attempts",
  "expected_benefit": "Reduces brute-force exposure and unauthorized access risk.",
  "risk_and_side_effects": "Disabling password logins can lock out operators without verified SSH keys.",
  "validation": "Test key-based login in a second session before closing existing admin access.",
  "manual_steps": [
    "Enforce SSH key-only authentication.",
    "Restrict SSH access to a dedicated management subnet."
  ],
  "status": "new | recurring | acknowledged | resolved | no_longer_observed",
  "auto_executed": false
}
```

## 5. Strict LLM Output Schema

LLM providers must return a single JSON object (no markdown fences, no tool calls, max 65,536 bytes):
- `summary`: non-empty string (`<= 2000` chars)
- `severity`: `"info" | "low" | "medium" | "high" | "critical"`
- `findings`: list (`<= 25`) of objects with exact keys `title`, `detail`, `confidence` (`0.0..1.0`), `evidence_refs` (`list[str]`)
- `recommendations`: list (`<= 15`) of non-empty human-only strings
- Forbidden keys anywhere in payload: `tools`, `tool_calls`, `function_call`, `command`, `shell`, `auto_execute`
