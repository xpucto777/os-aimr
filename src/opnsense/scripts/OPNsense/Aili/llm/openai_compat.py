"""OpenAI-compatible provider adapter (OpenAI, Qwen/DashScope, DeepSeek, Mistral, xAI, Relay)."""

from __future__ import annotations

from .base import LLMError, LLMProvider


class OpenAICompatProvider(LLMProvider):
    """Calls /v1/chat/completions (or /chat/completions) with JSON object mode and zero tools."""

    def _build_request(self, system_prompt: str, user_prompt: str) -> tuple[str, dict[str, str], dict]:
        base = self.profile.base_url.rstrip("/")
        if not base:
            raise LLMError("openai_compat base_url is not configured")
        if base.endswith("/chat/completions"):
            url = base
        elif base.endswith("/v1"):
            url = f"{base}/chat/completions"
        else:
            url = f"{base}/v1/chat/completions"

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
            "temperature": self.profile.temperature,
            "max_tokens": self.profile.max_tokens,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        return url, headers, payload

    def _extract_content(self, envelope: dict) -> str:
        choices = envelope.get("choices")
        if not isinstance(choices, list) or not choices:
            raise LLMError("openai_compat response missing choices")
        msg = choices[0].get("message") if isinstance(choices[0], dict) else None
        if not isinstance(msg, dict):
            raise LLMError("openai_compat response missing choices[0].message")
        if msg.get("tool_calls") or msg.get("function_call"):
            raise LLMError("openai_compat returned forbidden tool/function call")
        content = msg.get("content")
        if not isinstance(content, str):
            raise LLMError("openai_compat choices[0].message.content must be a string")
        return content
