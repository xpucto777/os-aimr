"""Unit tests for pipeline normalizer and secret redactor."""

import unittest

from src.opnsense.scripts.OPNsense.Aili.pipeline.normalizer import (
    deduplicate_events,
    normalize_line,
    parse_rfc5424,
)
from src.opnsense.scripts.OPNsense.Aili.pipeline.redactor import redact_event_fields, redact_text


class TestRedactor(unittest.TestCase):
    def test_redacts_auth_cookie_and_secrets(self) -> None:
        raw = (
            "Authorization: Bearer super_secret_token_12345 "
            "Cookie: PHPSESSID=abcdef123456; "
            "password=myPass123 api_key=sk-999999999"
        )
        out, count = redact_event_fields(raw)
        self.assertGreaterEqual(count, 4)
        self.assertNotIn("super_secret_token_12345", out)
        self.assertNotIn("abcdef123456", out)
        self.assertNotIn("myPass123", out)
        self.assertNotIn("sk-999999999", out)
        self.assertIn("[REDACTED]", out)

    def test_redacts_private_key_block(self) -> None:
        raw = "oops -----BEGIN RSA PRIVATE KEY-----\nMIIE...\n-----END RSA PRIVATE KEY----- end"
        out = redact_text(raw)
        self.assertNotIn("MIIE", out)
        self.assertIn("[REDACTED]", out)


class TestNormalizer(unittest.TestCase):
    def test_parse_rfc5424_opnsense_line(self) -> None:
        line = (
            '<38>1 2026-12-13T09:00:58+00:00 OPNsense.internal sshd-session '
            '95838 - [meta sequenceId="13"] Accepted publickey for root from 192.168.1.199'
        )
        parsed = parse_rfc5424(line)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["app"], "sshd-session")
        self.assertEqual(parsed["severity"], "info")  # 38 % 8 == 6

    def test_normalize_suricata_json(self) -> None:
        line = (
            '{"timestamp":"2026-12-13T09:00:00Z","event_type":"alert",'
            '"src_ip":"1.2.3.4","alert":{"signature":"ET EXPLOIT test","severity":1,"signature_id":2001}}'
        )
        ev = normalize_line("suricata", line, "eve.json:1", "2026-12-13T09:00:01Z")
        self.assertEqual(ev.severity, "critical")
        self.assertEqual(ev.metadata["sid"], "2001")
        self.assertEqual(ev.metadata["suricata_severity"], "1")

    def test_normalize_strips_control_chars_and_redacts(self) -> None:
        ev = normalize_line("system", "token=abc123\x00\x07hello", "sys:2", "2026-12-13T00:00:00Z")
        self.assertNotIn("\x00", ev.message)
        self.assertNotIn("abc123", ev.message)
        self.assertEqual(ev.redactions, 1)

    def test_deduplicate_merges_and_caps(self) -> None:
        events = [
            normalize_line("system", "repeat msg", f"s:{i}", "2026-12-13T00:00:00Z")
            for i in range(5)
        ]
        events.append(normalize_line("system", "unique 1", "s:6", "2026-12-13T00:00:00Z"))
        events.append(normalize_line("system", "unique 2", "s:7", "2026-12-13T00:00:00Z"))
        deduped = deduplicate_events(events, max_events=2)
        self.assertEqual(len(deduped), 2)
        self.assertEqual(deduped[0].count, 5)


if __name__ == "__main__":
    unittest.main()
