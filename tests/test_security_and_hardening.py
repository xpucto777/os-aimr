"""Security and hardening tests for egress bypasses, secret leakage, and schema invariants."""

import unittest

from src.opnsense.scripts.OPNsense.Aili.egress_guard import EgressBlockedError, EgressGuard
from src.opnsense.scripts.OPNsense.Aili.engine.recommender import generate_recommendations
from src.opnsense.scripts.OPNsense.Aili.engine.report_writer import sanitize_report_id
from src.opnsense.scripts.OPNsense.Aili.llm.schema_validator import SchemaValidationError, validate_analysis_json
from src.opnsense.scripts.OPNsense.Aili.pipeline.redactor import redact_text


class TestSecurityAndHardening(unittest.TestCase):
    def test_egress_blocks_metadata_unspecified_and_ipv6_public(self) -> None:
        g_lan = EgressGuard(
            "lan_only",
            [
                "http://169.254.169.254:80",
                "http://0.0.0.0:80",
                "http://[2001:4860:4860::8888]:80",
                "http://[::1]:11434",
            ],
        )
        self.assertFalse(g_lan.is_allowed("http://169.254.169.254/latest/meta-data"))
        self.assertFalse(g_lan.is_allowed("http://0.0.0.0/"))
        self.assertFalse(g_lan.is_allowed("http://[2001:4860:4860::8888]/"))
        self.assertTrue(g_lan.is_allowed("http://[::1]:11434/api/chat"))

    def test_egress_blocks_non_http_and_smtp_bypass(self) -> None:
        g = EgressGuard("offline")
        with self.assertRaises(EgressBlockedError):
            g.validate_url("file:///etc/passwd")
        with self.assertRaises(EgressBlockedError):
            g.validate_smtp("127.0.0.1", 25, allow_local_postfix=False)
        self.assertEqual(g.validate_smtp("127.0.0.1", 25, allow_local_postfix=True), ("127.0.0.1", 25))

    def test_report_id_blocks_path_traversal(self) -> None:
        for bad in ("../etc/passwd", "a/b", "a\\b", "latest.json", ""):
            with self.assertRaises(ValueError):
                sanitize_report_id(bad)

    def test_schema_rejects_shell_and_auto_execute_keys(self) -> None:
        for forbidden in ("command", "shell", "auto_execute", "tools", "tool_calls", "function_call"):
            raw = (
                '{"summary":"ok","severity":"info","findings":[],'
                f'"recommendations":[],"{forbidden}":"bad"}}'
            )
            with self.assertRaises(SchemaValidationError):
                validate_analysis_json(raw)

    def test_redactor_masks_tokens_and_recommender_never_auto_executes(self) -> None:
        self.assertNotIn("my-secret-value", redact_text("token=my-secret-value"))
        rec = generate_recommendations("/nonexistent-dir-for-test")
        self.assertFalse(rec["auto_executed"])
        self.assertFalse(rec["execution_allowed"])


if __name__ == "__main__":
    unittest.main()
