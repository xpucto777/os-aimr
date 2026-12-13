"""Read-only local Ollama HTTP adapter guarded by EgressGuard (pure stdlib)."""

from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request

try:
    from ..egress_guard import EgressBlockedError, EgressGuard
except ImportError:
    from egress_guard import EgressBlockedError, EgressGuard

from .base import LLMError, LLMProfile, LLMProvider
from .schema_validator import MAX_LLM_RESPONSE_BYTES, SchemaValidationError, validate_analysis_json


class OllamaError(LLMError):
    """Backward-compatible Ollama exception."""


class OllamaProvider(LLMProvider):
    """Ollama /api/chat adapter with strict JSON format and zero tool calling."""

    def _build_request(self, system_prompt: str, user_prompt: str) -> tuple[str, dict[str, str], dict]:
        base = self.profile.base_url.rstrip("/")
        if not base:
            raise LLMError("Ollama base_url is not configured")
        headers: dict[str, str] = {}
        if self.profile.api_key:
            hdr_name = self.profile.auth_header or "Authorization"
            headers[hdr_name] = (
                f"Bearer {self.profile.api_key}"
                if hdr_name.lower() == "authorization" and not self.profile.api_key.lower().startswith("bearer ")
                else self.profile.api_key
            )
        payload = {
            "model": self.profile.model,
            "stream": False,
            "format": "json",
            "options": {"temperature": self.profile.temperature, "num_predict": self.profile.max_tokens},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        return f"{base}/api/chat", headers, payload

    def _extract_content(self, envelope: dict) -> str:
        message = envelope.get("message")
        if not isinstance(message, dict) or "content" not in message:
            raise LLMError("Ollama envelope missing message.content")
        if message.get("tool_calls"):
            raise LLMError("Ollama returned forbidden tool_calls")
        return str(message["content"])


class OllamaClient:
    """Strictly read-only Ollama client (preserved for Stage 1-6 compatibility)."""

    def __init__(
        self,
        base_url: str,
        model: str,
        egress_guard: EgressGuard,
        timeout_seconds: int = 30,
        max_response_bytes: int = MAX_LLM_RESPONSE_BYTES,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.egress_guard = egress_guard
        self.timeout_seconds = max(1, int(timeout_seconds))
        self.max_response_bytes = max(1024, int(max_response_bytes))

    def _endpoint(self, path: str) -> str:
        if not self.base_url:
            raise OllamaError("Ollama base_url is not configured")
        return f"{self.base_url}{path}"

    def health_check(self) -> tuple[bool, str]:
        try:
            endpoint = self._endpoint("/api/tags")
            self.egress_guard.validate_url(endpoint)
        except (OllamaError, EgressBlockedError) as exc:
            return False, str(exc)

        req = urllib.request.Request(endpoint, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=min(self.timeout_seconds, 10)) as resp:
                status = getattr(resp, "status", 200)
                if 200 <= status < 300:
                    return True, "ok"
                return False, f"HTTP {status}"
        except (urllib.error.URLError, socket.timeout, TimeoutError, OSError) as exc:
            return False, f"unreachable: {exc}"

    def analyze(self, system_prompt: str, user_prompt: str) -> dict:
        endpoint = self._endpoint("/api/chat")
        try:
            self.egress_guard.validate_url(endpoint)
        except EgressBlockedError as exc:
            raise OllamaError(f"egress blocked: {exc}") from exc

        payload = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.1},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                raw = resp.read(self.max_response_bytes + 1)
        except (urllib.error.URLError, socket.timeout, TimeoutError, OSError) as exc:
            raise OllamaError(f"Ollama request failed: {exc}") from exc

        if len(raw) > self.max_response_bytes:
            raise OllamaError(f"Ollama HTTP response exceeded {self.max_response_bytes} bytes")

        try:
            envelope = json.loads(raw.decode("utf-8", errors="strict"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise OllamaError(f"Ollama returned non-JSON envelope: {exc}") from exc

        if not isinstance(envelope, dict):
            raise OllamaError("Ollama envelope must be a JSON object")

        message = envelope.get("message")
        if not isinstance(message, dict) or "content" not in message:
            raise OllamaError("Ollama envelope missing message.content")

        if message.get("tool_calls"):
            raise OllamaError("Ollama returned forbidden tool_calls")

        try:
            return validate_analysis_json(message["content"])
        except SchemaValidationError as exc:
            raise OllamaError(f"LLM output schema rejected: {exc}") from exc
