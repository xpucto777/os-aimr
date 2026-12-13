"""Unit tests for historical report-based recommendation engine."""

import tempfile
import unittest

from src.opnsense.scripts.OPNsense.Aili.engine.recommender import generate_recommendations
from src.opnsense.scripts.OPNsense.Aili.engine.report_writer import write_atomic_report


class TestRecommender(unittest.TestCase):
    def test_empty_dir_returns_safe_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            res = generate_recommendations(tmp)
            self.assertEqual(res["source_report_count"], 0)
            self.assertFalse(res["execution_allowed"])
            self.assertEqual(res["recommendations"], [])

    def test_aggregates_recurring_rules_and_injection_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            write_atomic_report(
                tmp,
                "alerts",
                "alert_1",
                {
                    "alerts": [{"rule_id": "ssh_auth_burst"}],
                    "prompt_injection_flags": ["ignore_previous_instructions"],
                },
            )
            write_atomic_report(
                tmp,
                "security",
                "sec_1",
                {"alerts": [{"rule_id": "ssh_auth_burst"}]},
            )
            res = generate_recommendations(tmp)
            self.assertEqual(res["source_report_count"], 2)
            self.assertFalse(res["execution_allowed"])
            titles = [r["title"] for r in res["recommendations"]]
            self.assertTrue(any("SSH" in t for t in titles))
            self.assertTrue(any("Prompt-injection" in t for t in titles))


if __name__ == "__main__":
    unittest.main()
