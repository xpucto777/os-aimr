"""Unit tests for SQLite StateStore, AlertEngine dedup/escalation, and audit trail."""

import tempfile
import unittest

from src.opnsense.scripts.OPNsense.Aimr.config import AimrConfig
from src.opnsense.scripts.OPNsense.Aimr.egress_guard import EgressGuard
from src.opnsense.scripts.OPNsense.Aimr.engine.alert_engine import AlertEngine
from src.opnsense.scripts.OPNsense.Aimr.engine.state_store import StateStore
from src.opnsense.scripts.OPNsense.Aimr.notify.router import NotificationRouter


class TestStateAndAlerts(unittest.TestCase):
    def test_alert_dedup_cooldown_and_escalation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(tmp)
            router = NotificationRouter(AimrConfig(), {}, EgressGuard("offline"), store)
            engine = AlertEngine(store, router, cooldown_seconds=300)

            alert = {
                "alert_id": "a1",
                "rule_id": "ssh_auth_burst",
                "category": "security",
                "severity": "high",
                "title": "SSH burst",
                "description": "5 failures",
                "count": 5,
                "evidence_refs": ["audit:1"],
            }
            emitted1 = engine.process_alerts([alert], now_ts=1000.0)
            self.assertEqual(len(emitted1), 1)
            self.assertEqual(emitted1[0]["escalation_level"], 1)

            # Suppressed during cooldown
            emitted2 = engine.process_alerts([alert], now_ts=1100.0)
            self.assertEqual(emitted2, [])

            # Escalated after cooldown expires
            emitted3 = engine.process_alerts([alert], now_ts=1400.0)
            self.assertEqual(len(emitted3), 1)
            self.assertEqual(emitted3[0]["escalation_level"], 2)
            self.assertEqual(emitted3[0]["status"], "escalated")

    def test_recommendation_status_and_redacted_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(tmp)
            store.set_recommendation_status("rec_123", "acknowledged", fingerprint="ssh:hardening")
            self.assertEqual(store.get_recommendation_statuses()["rec_123"], "acknowledged")

            store.record_audit("test_llm", actor="webui", detail="api_key=supersecret123")
            entries = store.list_audit(10)
            self.assertTrue(entries)
            self.assertNotIn("supersecret123", entries[0]["detail"])
            self.assertIn("[REDACTED]", entries[0]["detail"])


if __name__ == "__main__":
    unittest.main()
