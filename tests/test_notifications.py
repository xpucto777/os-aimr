"""Unit tests for Email, WhatsApp Cloud API, and NotificationRouter."""

import unittest
from unittest.mock import MagicMock, patch

from src.opnsense.scripts.OPNsense.Aili.config import AiliConfig, EmailConfig, RoutingRule, WhatsAppConfig
from src.opnsense.scripts.OPNsense.Aili.egress_guard import EgressGuard
from src.opnsense.scripts.OPNsense.Aili.notify.email_notifier import EmailNotifier
from src.opnsense.scripts.OPNsense.Aili.notify.router import NotificationRouter
from src.opnsense.scripts.OPNsense.Aili.notify.whatsapp_notifier import WhatsAppNotifier


class _FakeResp:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TestEmailNotifier(unittest.TestCase):
    def test_offline_blocks_external_smtp(self) -> None:
        cfg = EmailConfig(enabled=True, mode="external_smtp", host="smtp.example.com", port=587, recipients=["a@b.com"])
        res = EmailNotifier(cfg, {}, EgressGuard("offline")).send("Alert", "Body")
        self.assertFalse(res["sent"])
        self.assertEqual(res["status"], "blocked")

    def test_offline_allows_explicit_local_postfix(self) -> None:
        cfg = EmailConfig(
            enabled=True,
            mode="local_postfix",
            host="127.0.0.1",
            port=25,
            recipients=["ops@local"],
            allow_local_postfix_offline=True,
        )
        with patch("smtplib.SMTP") as mock_smtp:
            res = EmailNotifier(cfg, {}, EgressGuard("offline")).send("Test", "Hello")
        self.assertTrue(res["sent"])
        mock_smtp.return_value.__enter__.return_value.send_message.assert_called_once()


class TestWhatsAppNotifier(unittest.TestCase):
    def test_offline_blocks_meta_api(self) -> None:
        cfg = WhatsAppConfig(enabled=True, phone_number_id="123", recipient_numbers=["+15551234567"])
        res = WhatsAppNotifier(cfg, {"WHATSAPP_ACCESS_TOKEN": "tok"}, EgressGuard("offline")).send("Alert", "Body")
        self.assertFalse(res["sent"])
        self.assertEqual(res["status"], "blocked")

    def test_lan_relay_allowed_in_lan_only(self) -> None:
        cfg = WhatsAppConfig(
            enabled=True,
            api_base_url="http://192.168.10.50:8080/v21.0",
            phone_number_id="123",
            recipient_numbers=["+15551234567"],
        )
        guard = EgressGuard("lan_only", ["http://192.168.10.50:8080"])
        notifier = WhatsAppNotifier(cfg, {"WHATSAPP_ACCESS_TOKEN": "tok"}, guard)
        with patch.object(notifier._opener, "open", return_value=_FakeResp()):
            res = notifier.send("Alert", "Body", "critical")
        self.assertTrue(res["sent"])
        self.assertEqual(res["status"], "sent")


class TestNotificationRouter(unittest.TestCase):
    def test_channel_failure_isolated(self) -> None:
        cfg = AiliConfig(
            email=EmailConfig(enabled=True, recipients=["a@b.com"], host="smtp.bad", port=587),
            whatsapp=WhatsAppConfig(enabled=True, phone_number_id="123", recipient_numbers=["+15551234567"]),
            routing={"critical_alerts": RoutingRule("critical_alerts", email="critical_only", whatsapp="critical_only")},
        )
        router = NotificationRouter(cfg, {"WHATSAPP_ACCESS_TOKEN": "tok"}, EgressGuard("offline"))
        router.email.send = MagicMock(side_effect=RuntimeError("smtp exploded"))
        router.whatsapp.send = MagicMock(return_value={"channel": "whatsapp", "sent": True, "status": "sent", "detail": "ok"})

        results = router.dispatch("critical_alerts", "Down", "Service down", severity="critical")
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["status"], "failed")
        self.assertEqual(results[1]["status"], "sent")


if __name__ == "__main__":
    unittest.main()
