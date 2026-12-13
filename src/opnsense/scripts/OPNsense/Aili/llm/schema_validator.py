"""Strict JSON schema validation for untrusted LLM outputs (Schema 1.0)."""

from __future__ import annotations

import json

MAX_LLM_RESPONSE_BYTES = 65536
_ALLOWED_SEVERITIES = {"info", "low", "medium", "high", "critical"}
_REQUIRED_TOP_KEYS = {"summary", "severity", "findings", "recommendations"}
_FORBIDDEN_KEYS = {
    "tools",
    "tool_calls",
    "function_call",
    "command",
    "shell",
    "auto_execute",
}
_FINDING_KEYS = {"title", "detail", "confidence", "evidence_refs"}


class SchemaValidationError(ValueError):
    """Raised when an LLM output violates the strict JSON schema."""


def _check_forbidden_keys(obj: object) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower() in _FORBIDDEN_KEYS:
                raise SchemaValidationError(f"forbidden key present: {k}")
            _check_forbidden_keys(v)
    elif isinstance(obj, list):
        for item in obj:
            _check_forbidden_keys(item)


def validate_analysis_json(raw_text: str) -> dict:
    """Validate *raw_text* against the strict AILI LLM analysis JSON schema."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise SchemaValidationError("empty LLM response")

    raw_bytes = raw_text.encode("utf-8", errors="replace")
    if len(raw_bytes) > MAX_LLM_RESPONSE_BYTES:
        raise SchemaValidationError(f"LLM response exceeds {MAX_LLM_RESPONSE_BYTES} bytes")

    stripped = raw_text.strip()
    if stripped.startswith("```"):
        raise SchemaValidationError("markdown code fences are not accepted; expected raw JSON object")

    try:
        data = json.loads(stripped)
    except ValueError as exc:
        raise SchemaValidationError(f"invalid JSON: {exc}") from exc

    if not isinstance(data, dict):
        raise SchemaValidationError("top-level JSON must be an object")

    _check_forbidden_keys(data)

    keys = set(data.keys())
    missing = _REQUIRED_TOP_KEYS - keys
    extra = keys - _REQUIRED_TOP_KEYS
    if missing:
        raise SchemaValidationError(f"missing required keys: {sorted(missing)}")
    if extra:
        raise SchemaValidationError(f"unexpected top-level keys: {sorted(extra)}")

    summary = data["summary"]
    if not isinstance(summary, str) or not summary.strip() or len(summary) > 2000:
        raise SchemaValidationError("summary must be a non-empty string <= 2000 chars")

    severity = data["severity"]
    if not isinstance(severity, str) or severity not in _ALLOWED_SEVERITIES:
        raise SchemaValidationError(f"invalid severity: {severity!r}")

    findings = data["findings"]
    if not isinstance(findings, list) or len(findings) > 25:
        raise SchemaValidationError("findings must be a list of at most 25 items")

    validated_findings: list[dict] = []
    for idx, item in enumerate(findings):
        if not isinstance(item, dict):
            raise SchemaValidationError(f"finding[{idx}] must be an object")
        f_keys = set(item.keys())
        if f_keys != _FINDING_KEYS:
            raise SchemaValidationError(
                f"finding[{idx}] keys must be exactly {sorted(_FINDING_KEYS)}, got {sorted(f_keys)}"
            )
        if not isinstance(item["title"], str) or not item["title"].strip():
            raise SchemaValidationError(f"finding[{idx}].title must be a non-empty string")
        if not isinstance(item["detail"], str):
            raise SchemaValidationError(f"finding[{idx}].detail must be a string")
        conf = item["confidence"]
        if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not (0.0 <= float(conf) <= 1.0):
            raise SchemaValidationError(f"finding[{idx}].confidence must be a float in [0.0, 1.0]")
        refs = item["evidence_refs"]
        if not isinstance(refs, list) or not all(isinstance(r, str) for r in refs):
            raise SchemaValidationError(f"finding[{idx}].evidence_refs must be a list of strings")
        validated_findings.append(
            {
                "title": item["title"].strip()[:200],
                "detail": item["detail"][:2000],
                "confidence": float(conf),
                "evidence_refs": [r[:256] for r in refs[:20]],
            }
        )

    recommendations = data["recommendations"]
    if not isinstance(recommendations, list) or len(recommendations) > 15:
        raise SchemaValidationError("recommendations must be a list of at most 15 items")
    if not all(isinstance(r, str) and r.strip() for r in recommendations):
        raise SchemaValidationError("recommendations entries must be non-empty strings")

    return {
        "summary": summary.strip(),
        "severity": severity,
        "findings": validated_findings,
        "recommendations": [r.strip()[:500] for r in recommendations],
    }
