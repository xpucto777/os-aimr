"""Unit tests for LLM strict JSON schema validator and Ollama adapter."""

import json
import unittest
import urllib.error
from unittest.mock import patch

from src.opnsense.scripts.OPNsense.Aimr.egress_guard import EgressGuard
from src.opnsense.scripts.OPNsense.Aimr.llm.ollama_client import OllamaClient, OllamaError
from src.opnsense.scripts.OPNsense.Aimr.llm.schema_validator import (
    SchemaValidationError,
    validate_analysis_json,
)


class _FakeResp:
    def __init__(self, payload: bytes, status: int = 200) -> None:
        self._payload = payload
        self.status = status

    def read(self, n: int = -1) -> bytes:
        return self._payload if n < 0 else self._payload[:n]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TestSchemaValidator(unittest.TestCase):
    def test_valid_schema(self) -> None:
        raw = json.dumps(
            {
                "summary": "No critical threats observed.",
                "severity": "info",
                "findings": [
                    {"title": "Normal SSH login", "detail": "Key auth", "confidence": 0.9, "evidence_refs": ["a:1"]}
                ],
                "recommendations": ["Continue monitoring."],
            }
        )
        out = validate_analysis_json(raw)
        self.assertEqual(out["severity"], "info")

    def test_rejects_malformed_extra_keys_and_forbidden_keys(self) -> None:
        with self.assertRaises(SchemaValidationError):
            validate_analysis_json("not json")
        with self.assertRaises(SchemaValidationError):
            validate_analysis_json('```json\n{"summary":"x"}\n```')
        with self.assertRaises(SchemaValidationError):
            validate_analysis_json(
                json.dumps(
                    {
                        "summary": "ok",
                        "severity": "info",
                        "findings": [],
                        "recommendations": [],
                        "extra": 1,
                    }
                )
            )
        with self.assertRaises(SchemaValidationError):
            validate_analysis_json(
                json.dumps(
                    {
                        "summary": "ok",
                        "severity": "info",
                        "findings": [],
                        "recommendations": [],
                        "tool_calls": [{"name": "shell"}],
                    }
                )
            )

    def test_rejects_oversized(self) -> None:
        with self.assertRaises(SchemaValidationError):
            validate_analysis_json(" " * 70000)


class TestOllamaClient(unittest.TestCase):
    def test_offline_egress_blocks_before_urlopen(self) -> None:
        guard = EgressGuard("offline", ["http://192.168.10.70:11434"])
        client = OllamaClient("http://192.168.10.70:11434", "qwen2.5:7b", guard)
        with patch("urllib.request.urlopen") as mock_open:
            with self.assertRaises(OllamaError):
                client.analyze("sys", "user")
            mock_open.assert_not_called()

    def test_valid_response_and_no_tools_sent(self) -> None:
        guard = EgressGuard("lan_only", ["http://192.168.10.70:11434"])
        client = OllamaClient("http://192.168.10.70:11434", "qwen2.5:7b", guard)
        inner = json.dumps(
            {
                "summary": "All clear",
                "severity": "low",
                "findings": [],
                "recommendations": ["Review weekly."],
            }
        )
        envelope = json.dumps({"message": {"content": inner}}).encode("utf-8")

        captured_req = {}

        def fake_urlopen(req, timeout=30):
            captured_req["body"] = json.loads(req.data.decode("utf-8"))
            return _FakeResp(envelope)

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            out = client.analyze("sys", "user")
        self.assertEqual(out["summary"], "All clear")
        self.assertNotIn("tools", captured_req["body"])
        self.assertNotIn("functions", captured_req["body"])

    def test_unreachable_and_oversized_and_non_json(self) -> None:
        guard = EgressGuard("lan_only", ["http://192.168.10.70:11434"])
        client = OllamaClient("http://192.168.10.70:11434", "qwen2.5:7b", guard, max_response_bytes=1024)

        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("down")):
            with self.assertRaises(OllamaError):
                client.analyze("sys", "user")

        with patch("urllib.request.urlopen", return_value=_FakeResp(b"x" * 2048)):
            with self.assertRaises(OllamaError):
                client.analyze("sys", "user")

        with patch("urllib.request.urlopen", return_value=_FakeResp(b"not-json")):
            with self.assertRaises(OllamaError):
                client.analyze("sys", "user")


if __name__ == "__main__":
    unittest.main()
