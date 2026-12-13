"""Unit tests for deterministic offline rules engine."""

import unittest

from src.opnsense.scripts.OPNsense.Aimr.rules.deterministic_rules import DeterministicRulesEngine


class TestDeterministicRules(unittest.TestCase):
    def test_ssh_burst_triggers_and_respects_cooldown(self) -> None:
        engine = DeterministicRulesEngine(cooldown_seconds=300)
        events = [
            {
                "source": "audit",
                "app": "sshd-session",
                "message": f"Failed password for invalid user admin from 10.0.0.{i}",
                "timestamp": f"2026-12-13T00:00:0{i}Z",
                "raw_ref": f"audit:{i}",
                "count": 1,
            }
            for i in range(5)
        ]
        alerts1 = engine.evaluate(events, now_ts=1000.0)
        self.assertEqual([a.rule_id for a in alerts1], ["ssh_auth_burst"])
        self.assertEqual(alerts1[0].count, 5)

        # Within cooldown -> suppressed
        alerts2 = engine.evaluate(events, now_ts=1100.0)
        self.assertEqual(alerts2, [])

        # After cooldown -> fires again
        alerts3 = engine.evaluate(events, now_ts=1350.0)
        self.assertEqual([a.rule_id for a in alerts3], ["ssh_auth_burst"])

    def test_suricata_high_severity_and_nginx_traversal(self) -> None:
        engine = DeterministicRulesEngine(cooldown_seconds=60)
        events = [
            {
                "source": "suricata",
                "app": "alert",
                "message": "ET EXPLOIT Remote Attempt",
                "metadata": {"suricata_severity": "1"},
                "raw_ref": "eve.json:10",
            },
            {
                "source": "nginx",
                "app": "nginx",
                "message": 'GET /../../etc/passwd HTTP/1.1" 404',
                "raw_ref": "nginx:20",
            },
            {
                "source": "system",
                "app": "kernel",
                "message": "pid 1234 (foo), jid 0, uid 0: exited on signal 11 (core dumped)",
                "raw_ref": "sys:30",
            },
        ]
        rule_ids = {a.rule_id for a in engine.evaluate(events, now_ts=100.0)}
        self.assertEqual(
            rule_ids,
            {"suricata_high_severity", "nginx_5xx_or_traversal", "service_crash_or_kernel_panic"},
        )


if __name__ == "__main__":
    unittest.main()
