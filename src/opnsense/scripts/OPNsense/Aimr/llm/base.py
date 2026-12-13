"""Abstract base for strictly read-only, egress-guarded LLM providers."""

from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass

try:
    from ..egress_guard import EgressBlockedError, EgressGuard, build_safe_opener
except ImportError:
    from egress_guard import EgressBlockedError, EgressGuard, build_safe_opener

from .schema_validator import MAX_LLM_RESPONSE_BYTES, SchemaValidationError, validate_analysis_json


class LLMError(RuntimeError):
    """Raised on egress block, network, HTTP, size, or schema failure."""


@dataclass
class LLMProfile:
    profile_id: str
    provider: str
    base_url: str
    model: str
    api_key: str = ""
    auth_header: str = ""
    temperature: float = 0.1
    max_tokens: int = 1024
    max_context_bytes: int = 32768
    timeout_seconds: int = 30
    retries: int = 1


def _truncate_utf8(text: str, max_bytes: int) -> str:
    raw = text.encode("utf-8", errors="replace")
    if len(raw) <= max_bytes:
        return text
    return raw[:max_bytes].decode("utf-8", errors="ignore")


class LLMProvider(ABC):
    """Base adapter enforcing egress_guard, TLS verification, no redirects, and JSON schema."""

    def __init__(
        self,
        profile: LLMProfile,
        egress_guard: EgressGuard,
        max_response_bytes: int = MAX_LLM_RESPONSE_BYTES,
    ) -> None:
        self.profile = profile
        self.egress_guard = egress_guard
        self.max_response_bytes = max(1024, int(max_response_bytes))
        self._opener = build_safe_opener(verify_tls=True)

    @abstractmethod
    def _build_request(self, system_prompt: str, user_prompt: str) -> tuple[str, dict[str, str], dict]:
        """Return (url, headers, json_payload) with ZERO tools/functions fields."""

    @abstractmethod
    def _extract_content(self, envelope: dict) -> str:
        """Extract the raw text/JSON string from the provider response envelope."""

    def _post_json(self, url: str, headers: dict[str, str], payload: dict) -> tuple[int, dict, float]:
        self.egress_guard.validate_url(url)
        body = json.dumps(payload).encode("utf-8")
        req_headers = {"Content-Type": "application/json", "Accept": "application/json"}
        req_headers.update(headers)
        req = urllib.request.Request(url, data=body, headers=req_headers, method="POST")

        last_err: Exception | None = None
        attempts = max(1, int(self.profile.retries) + 1)
        start = time.monotonic()

        for attempt in range(attempts):
            try:
                with self._opener.open(req, timeout=max(1, int(self.profile.timeout_seconds))) as resp:
                    status = int(getattr(resp, "status", 200))
                    raw = resp.read(self.max_response_bytes + 1)
                latency_ms = round((time.monotonic() - start) * 1000, 1)
                if len(raw) > self.max_response_bytes:
                    raise LLMError(f"provider HTTP response exceeded {self.max_response_bytes} bytes")
                try:
                    data = json.loads(raw.decode("utf-8", errors="strict"))
                except (UnicodeDecodeError, ValueError) as exc:
                    raise LLMError(f"provider returned non-JSON envelope: {exc}") from exc
                if not isinstance(data, dict):
                    raise LLMError("provider response envelope must be a JSON object")
                return status, data, latency_ms
            except EgressBlockedError:
                raise
            except (urllib.error.HTTPError, urllib.error.URLError, socket.timeout, TimeoutError, OSError) as exc:
                last_err = exc
                if attempt + 1 < attempts:
                    time.sleep(min(2.0, 0.25 * (2 ** attempt)))

        raise LLMError(f"LLM request failed after {attempts} attempt(s): {last_err}")

    def analyze(self, system_prompt: str, user_prompt: str) -> dict:
        """Analyze untrusted prompt and strictly validate structured JSON output."""
        bounded_user = _truncate_utf8(user_prompt, self.profile.max_context_bytes)
        try:
            url, headers, payload = self._build_request(system_prompt, bounded_user)
            # Defense-in-depth: strip any accidental tool/function fields.
            payload.pop("tools", None)
            payload.pop("functions", None)
            payload.pop("tool_choice", None)
            _, envelope, _ = self._post_json(url, headers, payload)
            content = self._extract_content(envelope)
            return validate_analysis_json(content)
        except EgressBlockedError as exc:
            raise LLMError(f"egress blocked: {exc}") from exc
        except SchemaValidationError as exc:
            raise LLMError(f"LLM output schema rejected: {exc}") from exc

    def test_connection(self) -> dict:
        """Send a tiny benign JSON probe through egress_guard without leaking secrets."""
        sys_p = "Return strictly valid JSON: {\"summary\":\"ok\",\"severity\":\"info\",\"findings\":[],\"recommendations\":[]}"
        usr_p = "Connectivity probe. Respond with the required JSON object."
        start = time.monotonic()
        try:
            url, headers, payload = self._build_request(sys_p, usr_p)
            self.egress_guard.validate_url(url)
        except EgressBlockedError as exc:
            return {
                "ok": False,
                "profile_id": self.profile.profile_id,
                "provider": self.profile.provider,
                "egress": "blocked",
                "reason": str(exc),
                "latency_ms": 0.0,
            }

        try:
            status, envelope, latency_ms = self._post_json(url, headers, payload)
            content = self._extract_content(envelope)
            validate_analysis_json(content)
            return {
                "ok": True,
                "profile_id": self.profile.profile_id,
                "provider": self.profile.provider,
                "model": self.profile.model,
                "http_status": status,
                "egress": "allowed",
                "latency_ms": latency_ms,
                "reason": "ok",
            }
        except (LLMError, EgressBlockedError, SchemaValidationError) as exc:
            return {
                "ok": False,
                "profile_id": self.profile.profile_id,
                "provider": self.profile.provider,
                "model": self.profile.model,
                "egress": "allowed",
                "latency_ms": round((time.monotonic() - start) * 1000, 1),
                "reason": str(exc),
            }
