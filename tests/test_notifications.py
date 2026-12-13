"""Unit tests for Email, WhatsApp v27.0, Telegram, Viber, and 4-channel NotificationRouter."""

import json
import unittest
import urllib.error
from unittest.mock import MagicMock, patch

from src.opnsense.scripts.OPNsense.Aili.config import (
    AiliConfig,
    EmailConfig,
    RoutingRule,
    TelegramConfig,
    ViberConfig,
    WhatsAppConfig,
)
from src.opnsense.scripts.OPNsense.Aili.egress_guard import EgressGuard
from src.opnsense.scripts.OPNsense.Aili.notify.email_notifier import EmailNotifier
from src.opnsense.scripts.OPNsense.Aili.notify.router import NotificationRouter
from src.opnsense.scripts.OPNsense.Aili.notify.telegram_notifier import TelegramNotifier
from src.opnsense.scripts.OPNsense.Aili.notify.viber_notifier import ViberNotifier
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
        cfg = WhatsAppConfig(enabled=True, phone_number_id="123", recipient_numbers=["359888497923"])
        res = WhatsAppNotifier(cfg, {"WHATSAPP_ACCESS_TOKEN": "tok"}, EgressGuard("offline")).send("Alert", "Body")
        self.assertFalse(res["sent"])
        self.assertEqual(res["status"], "blocked")

    def test_lan_relay_and_hello_world_no_components(self) -> None:
        cfg = WhatsAppConfig(
            enabled=True,
            api_base_url="http://192.168.10.50:8080/v27.0",
            phone_number_id="123",
            recipient_numbers=["+359 888 497 923"],
            template_name="hello_world",
        )
        guard = EgressGuard("lan_only", ["http://192.168.10.50:8080"])
        notifier = WhatsAppNotifier(cfg, {"WHATSAPP_ACCESS_TOKEN": "tok-secret"}, guard)
        captured = {}

        def fake_open(req, timeout=15):
            captured["body"] = json.loads(req.data.decode("utf-8"))
            return _FakeResp()

        with patch.object(notifier._opener, "open", side_effect=fake_open):
            res = notifier.send("Alert", "Body", "critical")
        self.assertTrue(res["sent"])
        self.assertEqual(captured["body"]["to"], "359888497923")
        self.assertNotIn("components", captured["body"]["template"])


class TestTelegramNotifier(unittest.TestCase):
    def test_offline_blocks_and_never_leaks_token(self) -> None:
        secret = "999999:SUPER_SECRET_BOT_TOKEN"
        cfg = TelegramConfig(enabled=True, chat_ids=["123456"])
        notifier = TelegramNotifier(cfg, {"TELEGRAM_BOT_TOKEN": secret}, EgressGuard("offline"))
        res = notifier.send("Alert", "Body")
        self.assertFalse(res["sent"])
        self.assertEqual(res["status"], "blocked")
        self.assertNotIn(secret, res["detail"])

    def test_escapes_html_truncates_4096_and_scrubs_error(self) -> None:
        secret = "888888:MY_HIDDEN_TG_TOKEN"
        cfg = TelegramConfig(enabled=True, chat_ids=["-100123"], parse_mode="HTML")
        guard = EgressGuard("restricted_external", ["https://api.telegram.org"])
        notifier = TelegramNotifier(cfg, {"TELEGRAM_BOT_TOKEN": secret}, guard)
        captured = {}

        def fake_open(req, timeout=15):
            captured["body"] = json.loads(req.data.decode("utf-8"))
            return _FakeResp()

        with patch.object(notifier._opener, "open", side_effect=fake_open):
            res = notifier.send("<script>alert(1)</script>", "A" * 5000, "high")
        self.assertTrue(res["sent"])
        self.assertNotIn("<script>", captured["body"]["text"])
        self.assertIn("&lt;script&gt;", captured["body"]["text"])
        self.assertLessEqual(len(captured["body"]["text"]), 4096)

        with patch.object(
            notifier._opener,
            "open",
            side_effect=urllib.error.URLError(f"failed calling /bot{secret}/sendMessage"),
        ):
            res_err = notifier.send("Alert", "Body")
        self.assertFalse(res_err["sent"])
        self.assertNotIn(secret, res_err["detail"])
        self.assertIn("[REDACTED]", res_err["detail"])


class TestViberNotifier(unittest.TestCase):
    def test_offline_blocks_viber(self) -> None:
        cfg = ViberConfig(enabled=True, receiver_ids=["user_abc"])
        res = ViberNotifier(cfg, {"VIBER_AUTH_TOKEN": "vb-secret"}, EgressGuard("offline")).send("Alert", "Body")
        self.assertFalse(res["sent"])
        self.assertEqual(res["status"], "blocked")

    def test_sends_header_and_scrubs_token_on_error(self) -> None:
        secret = "viber-secret-token-xyz"
        cfg = ViberConfig(enabled=True, receiver_ids=["uid1", "uid2"], sender_name="OPNsense AILI")
        guard = EgressGuard("restricted_external", ["https://chatapi.viber.com"])
        notifier = ViberNotifier(cfg, {"VIBER_AUTH_TOKEN": secret}, guard)
        captured = []

        def fake_open(req, timeout=15):
            captured.append((req.get_header("X-viber-auth-token"), json.loads(req.data.decode("utf-8"))))
            return _FakeResp()

        with patch.object(notifier._opener, "open", side_effect=fake_open):
            res = notifier.send("Test", "Hello", "info")
        self.assertTrue(res["sent"])
        self.assertEqual(len(captured), 2)
        self.assertEqual(captured[0][0], secret)
        self.assertEqual(captured[0][1]["min_api_version"], 1)

        with patch.object(notifier._opener, "open", side_effect=urllib.error.URLError(f"bad token {secret}")):
            res_err = notifier.send("Test", "Hello")
        self.assertFalse(res_err["sent"])
        self.assertNotIn(secret, res_err["detail"])


class TestNotificationRouter(unittest.TestCase):
    def test_disabled_channels_skipped_and_failures_isolated(self) -> None:
        cfg = AiliConfig(
            email=EmailConfig(enabled=True, recipients=["a@b.com"], host="smtp.bad", port=587),
            whatsapp=WhatsAppConfig(enabled=False, phone_number_id="123", recipient_numbers=["359888497923"]),
            telegram=TelegramConfig(enabled=True, chat_ids=["123"]),
            viber=ViberConfig(enabled=True, receiver_ids=["uid1"]),
            routing={
                "critical_alerts": RoutingRule(
                    "critical_alerts",
                    email="1",
                    whatsapp="1",  # must be skipped because whatsapp.enabled=False
                    telegram="1",
                    viber="1",
                )
            },
        )
        router = NotificationRouter(cfg, {}, EgressGuard("offline"))
        router.email.send = MagicMock(side_effect=RuntimeError("smtp exploded"))
        router.whatsapp.send = MagicMock(return_value={"channel": "whatsapp", "sent": True, "status": "sent", "detail": "ok"})
        router.telegram.send = MagicMock(return_value={"channel": "telegram", "sent": True, "status": "sent", "detail": "ok"})
        router.viber.send = MagicMock(return_value={"channel": "viber", "sent": True, "status": "sent", "detail": "ok"})

        results = router.dispatch("critical_alerts", "Down", "Service down", severity="critical")
        self.assertEqual([r["channel"] for r in results], ["email", "telegram", "viber"])
        router.whatsapp.send.assert_not_called()
        self.assertEqual(results[0]["status"], "failed")
        self.assertEqual(results[1]["status"], "sent")
        self.assertEqual(results[2]["status"], "sent")


if __name__ == "__main__":
    unittest.main()
