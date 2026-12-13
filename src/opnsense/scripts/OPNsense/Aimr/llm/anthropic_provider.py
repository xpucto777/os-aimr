"""Anthropic Messages API adapter (/v1/messages, pure stdlib, zero tools)."""

from __future__ import annotations

from .base import LLMError, LLMProvider


class AnthropicProvider(LLMProvider):
    """Calls Anthropic /v1/messages with strict JSON instruction and zero tools."""

    def _build_request(self, system_prompt: str, user_prompt: str) -> tuple[str, dict[str, str], dict]:
        base = (self.profile.base_url or "https://api.anthropic.com").rstrip("/")
        url = base if base.endswith("/v1/messages") else f"{base}/v1/messages"
        headers: dict[str, str] = {
            "anthropic-version": "2023-06-01",
        }
        if self.profile.api_key:
            headers["x-api-key"] = self.profile.api_key

        payload = {
            "model": self.profile.model or "claude-sonnet-4-20250514",
            "max_tokens": self.profile.max_tokens,
            "temperature": self.profile.temperature,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        return url, headers, payload

    def _extract_content(self, envelope: dict) -> str:
        blocks = envelope.get("content")
        if not isinstance(blocks, list) or not blocks:
            raise LLMError("Anthropic response missing content blocks")
        for blk in blocks:
            if isinstance(blk, dict) and blk.get("type") == "tool_use":
                raise LLMError("Anthropic returned forbidden tool_use block")
        for blk in blocks:
            if isinstance(blk, dict) and blk.get("type") == "text" and isinstance(blk.get("text"), str):
                return blk["text"]
        raise LLMError("Anthropic response missing text content block")
