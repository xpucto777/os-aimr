"""Secret redaction for untrusted log messages (pure Python stdlib)."""

from __future__ import annotations

import re

_REDACTED = "[REDACTED]"

_PRIVATE_KEY_RE = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
    re.DOTALL,
)
_AUTH_HEADER_RE = re.compile(
    r"(?i)(\bauthorization\s*[:=]\s*(?:bearer|basic|token|digest)\s+)[^\s,;\"']+",
)
_COOKIE_HEADER_RE = re.compile(
    r"(?i)(\b(?:set-)?cookie\s*[:=]\s*)[^;\r\n]+",
)
_KV_SECRET_RE = re.compile(
    r"(?i)(['\"]?\b(?:password|passwd|pwd|secret|token|api_?key|access_token|"
    r"refresh_token|session(?:id)?|phpsessid|auth)\b['\"]?\s*[:=]\s*)"
    r"(?:'[^']*'|\"[^\"]*\"|[^\s,&;}\]]+)",
)
_LABELED_LONG_TOKEN_RE = re.compile(
    r"(?i)(\b(?:key|sig|signature|jwt|bearer|credential|x-api-key)\s*[:=]\s*)"
    r"[A-Za-z0-9\-._~+/=]{20,}",
)


def redact_event_fields(message: str) -> tuple[str, int]:
    """Redact sensitive values in *message* and return (redacted, count)."""
    if not message:
        return "", 0
    total = 0
    text = message

    for pattern, repl in (
        (_PRIVATE_KEY_RE, _REDACTED),
        (_AUTH_HEADER_RE, r"\1" + _REDACTED),
        (_COOKIE_HEADER_RE, r"\1" + _REDACTED),
        (_KV_SECRET_RE, r"\1" + _REDACTED),
        (_LABELED_LONG_TOKEN_RE, r"\1" + _REDACTED),
    ):
        text, n = pattern.subn(repl, text)
        total += n

    return text, total


def redact_text(text: str) -> str:
    """Redact secrets from *text*, returning only the sanitized string."""
    redacted, _ = redact_event_fields(text)
    return redacted
