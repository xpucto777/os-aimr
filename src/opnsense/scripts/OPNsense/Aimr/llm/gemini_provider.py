"""Google Gemini REST generateContent adapter (pure stdlib, zero tools)."""

from __future__ import annotations

from .base import LLMError, LLMProvider


class GeminiProvider(LLMProvider):
    """Calls Gemini generateContent with responseMimeType='application/json'."""

    def _build_request(self, system_prompt: str, user_prompt: str) -> tuple[str, dict[str, str], dict]:
        base = (self.profile.base_url or "https://generativelanguage.googleapis.com").rstrip("/")
        model = self.profile.model or "gemini-2.5-flash"
        url = f"{base}/v1beta/models/{model}:generateContent"
        headers: dict[str, str] = {}
        if self.profile.api_key:
            headers["x-goog-api-key"] = self.profile.api_key

        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": self.profile.temperature,
                "maxOutputTokens": self.profile.max_tokens,
                "responseMimeType": "application/json",
            },
        }
        return url, headers, payload

    def _extract_content(self, envelope: dict) -> str:
        candidates = envelope.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise LLMError("Gemini response missing candidates")
        content = candidates[0].get("content") if isinstance(candidates[0], dict) else None
        parts = content.get("parts") if isinstance(content, dict) else None
        if not isinstance(parts, list) or not parts:
            raise LLMError("Gemini response missing content.parts")
        for part in parts:
            if isinstance(part, dict) and part.get("functionCall"):
                raise LLMError("Gemini returned forbidden functionCall")
        text = parts[0].get("text") if isinstance(parts[0], dict) else None
        if not isinstance(text, str):
            raise LLMError("Gemini content.parts[0].text must be a string")
        return text
