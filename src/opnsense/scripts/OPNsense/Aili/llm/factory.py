"""Factory for multi-provider LLM adapters with optional fallback."""

from __future__ import annotations

try:
    from ..config import AiliConfig, LLMProfileConfig
    from ..egress_guard import EgressGuard
except ImportError:
    from config import AiliConfig, LLMProfileConfig
    from egress_guard import EgressGuard

from .anthropic_provider import AnthropicProvider
from .base import LLMError, LLMProfile, LLMProvider
from .gemini_provider import GeminiProvider
from .ollama_client import OllamaProvider
from .openai_compat import OpenAICompatProvider

_PROVIDER_MAP: dict[str, type[LLMProvider]] = {
    "ollama": OllamaProvider,
    "openai_compat": OpenAICompatProvider,
    "openai": OpenAICompatProvider,
    "qwen": OpenAICompatProvider,
    "dashscope": OpenAICompatProvider,
    "deepseek": OpenAICompatProvider,
    "mistral": OpenAICompatProvider,
    "xai": OpenAICompatProvider,
    "relay": OpenAICompatProvider,
    "gemini": GeminiProvider,
    "anthropic": AnthropicProvider,
}


def build_provider(
    profile_cfg: LLMProfileConfig,
    secrets: dict[str, str],
    egress_guard: EgressGuard,
) -> LLMProvider:
    """Instantiate the appropriate LLMProvider adapter for *profile_cfg*."""
    cls = _PROVIDER_MAP.get(profile_cfg.provider.lower())
    if cls is None:
        raise LLMError(f"unsupported LLM provider: {profile_cfg.provider!r}")
    api_key = secrets.get(profile_cfg.api_key_env, "") if profile_cfg.api_key_env else ""
    profile = LLMProfile(
        profile_id=profile_cfg.profile_id,
        provider=profile_cfg.provider.lower(),
        base_url=profile_cfg.base_url,
        model=profile_cfg.model,
        api_key=api_key,
        auth_header=profile_cfg.auth_header,
        temperature=profile_cfg.temperature,
        max_tokens=profile_cfg.max_tokens,
        max_context_bytes=profile_cfg.max_context_bytes,
        timeout_seconds=profile_cfg.timeout_seconds,
        retries=profile_cfg.retries,
    )
    return cls(profile=profile, egress_guard=egress_guard)


def analyze_with_fallback(
    cfg: AiliConfig,
    secrets: dict[str, str],
    egress_guard: EgressGuard,
    profile_id: str,
    system_prompt: str,
    user_prompt: str,
) -> tuple[dict, str]:
    """Run analysis on *profile_id* and optional fallback; return (result, used_profile_id)."""
    primary_cfg = cfg.llm_profiles.get(profile_id)
    if primary_cfg is None or not primary_cfg.enabled:
        raise LLMError(f"LLM profile {profile_id!r} not found or disabled")

    candidates = [primary_cfg]
    if primary_cfg.fallback_profile_id:
        fb = cfg.llm_profiles.get(primary_cfg.fallback_profile_id)
        if fb is not None and fb.enabled and fb.profile_id != primary_cfg.profile_id:
            candidates.append(fb)

    last_err: Exception | None = None
    for cand in candidates:
        try:
            provider = build_provider(cand, secrets, egress_guard)
            return provider.analyze(system_prompt, user_prompt), cand.profile_id
        except LLMError as exc:
            last_err = exc
    raise LLMError(str(last_err))


def test_provider_connection(
    cfg: AiliConfig,
    secrets: dict[str, str],
    egress_guard: EgressGuard,
    profile_id: str,
) -> dict:
    """Run a safe benign connectivity probe for *profile_id* without leaking secrets."""
    profile_cfg = cfg.llm_profiles.get(profile_id)
    if profile_cfg is None:
        return {"ok": False, "profile_id": profile_id, "reason": "profile not found"}
    try:
        provider = build_provider(profile_cfg, secrets, egress_guard)
    except LLMError as exc:
        return {"ok": False, "profile_id": profile_id, "reason": str(exc)}
    return provider.test_connection()
