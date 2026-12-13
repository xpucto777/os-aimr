"""Unit tests for multi-provider LLM adapters and factory fallback."""

import json
import unittest
from unittest.mock import patch

from src.opnsense.scripts.OPNsense.Aimr.config import AimrConfig, LLMProfileConfig
from src.opnsense.scripts.OPNsense.Aimr.egress_guard import EgressGuard
from src.opnsense.scripts.OPNsense.Aimr.llm.base import LLMError
from src.opnsense.scripts.OPNsense.Aimr.llm.factory import (
    analyze_with_fallback,
    build_provider,
    test_provider_connection,
)

_VALID_INNER = json.dumps(
    {
        "summary": "All clear",
        "severity": "info",
        "findings": [],
        "recommendations": ["Continue monitoring."],
    }
)


class _FakeResp:
    def __init__(self, body: dict, status: int = 200) -> None:
        self._raw = json.dumps(body).encode("utf-8")
        self.status = status

    def read(self, n: int = -1) -> bytes:
        return self._raw if n < 0 else self._raw[:n]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TestMultiProviderLLM(unittest.TestCase):
    def test_openai_compat_parses_and_strips_tools(self) -> None:
        guard = EgressGuard("restricted_external", ["https://api.openai.com"])
        prof = LLMProfileConfig(
            profile_id="oai",
            provider="openai_compat",
            base_url="https://api.openai.com",
            model="gpt-4o-mini",
            api_key_env="OAI_KEY",
        )
        adapter = build_provider(prof, {"OAI_KEY": "sk-secret"}, guard)
        env = {"choices": [{"message": {"content": _VALID_INNER}}]}
        with patch.object(adapter._opener, "open", return_value=_FakeResp(env)):
            out = adapter.analyze("sys", "usr")
        self.assertEqual(out["summary"], "All clear")

    def test_gemini_parses_and_rejects_function_call(self) -> None:
        guard = EgressGuard("restricted_external", ["https://generativelanguage.googleapis.com"])
        prof = LLMProfileConfig(
            profile_id="gem",
            provider="gemini",
            base_url="https://generativelanguage.googleapis.com",
            model="gemini-2.5-flash",
            api_key_env="GEM_KEY",
        )
        adapter = build_provider(prof, {"GEM_KEY": "gm-secret"}, guard)
        env_ok = {"candidates": [{"content": {"parts": [{"text": _VALID_INNER}]}}]}
        with patch.object(adapter._opener, "open", return_value=_FakeResp(env_ok)):
            self.assertEqual(adapter.analyze("sys", "usr")["severity"], "info")

        env_bad = {"candidates": [{"content": {"parts": [{"functionCall": {"name": "exec"}}]}}]}
        with patch.object(adapter._opener, "open", return_value=_FakeResp(env_bad)):
            with self.assertRaises(LLMError):
                adapter.analyze("sys", "usr")

    def test_anthropic_parses_and_rejects_tool_use(self) -> None:
        guard = EgressGuard("restricted_external", ["https://api.anthropic.com"])
        prof = LLMProfileConfig(
            profile_id="ant",
            provider="anthropic",
            base_url="https://api.anthropic.com",
            model="claude-sonnet-4-20250514",
            api_key_env="ANT_KEY",
        )
        adapter = build_provider(prof, {"ANT_KEY": "sk-ant"}, guard)
        env_ok = {"content": [{"type": "text", "text": _VALID_INNER}]}
        with patch.object(adapter._opener, "open", return_value=_FakeResp(env_ok)):
            self.assertEqual(adapter.analyze("sys", "usr")["summary"], "All clear")

        env_bad = {"content": [{"type": "tool_use", "name": "bash"}]}
        with patch.object(adapter._opener, "open", return_value=_FakeResp(env_bad)):
            with self.assertRaises(LLMError):
                adapter.analyze("sys", "usr")

    def test_fallback_profile_and_offline_test_connection(self) -> None:
        guard = EgressGuard("lan_only", ["http://192.168.10.70:11434"])
        cfg = AimrConfig(
            egress_mode="lan_only",
            allowed_endpoints=["http://192.168.10.70:11434"],
            llm_profiles={
                "primary": LLMProfileConfig(
                    profile_id="primary",
                    provider="openai_compat",
                    base_url="https://api.openai.com",
                    model="gpt-4o-mini",
                    fallback_profile_id="backup",
                ),
                "backup": LLMProfileConfig(
                    profile_id="backup",
                    provider="ollama",
                    base_url="http://192.168.10.70:11434",
                    model="qwen2.5:7b",
                ),
            },
        )
        env_ollama = {"message": {"content": _VALID_INNER}}
        with patch("urllib.request.OpenerDirector.open", return_value=_FakeResp(env_ollama)):
            out, used = analyze_with_fallback(cfg, {}, guard, "primary", "sys", "usr")
        self.assertEqual(used, "backup")
        self.assertEqual(out["summary"], "All clear")

        blocked = test_provider_connection(cfg, {}, EgressGuard("offline"), "backup")
        self.assertFalse(blocked["ok"])
        self.assertEqual(blocked["egress"], "blocked")


if __name__ == "__main__":
    unittest.main()
