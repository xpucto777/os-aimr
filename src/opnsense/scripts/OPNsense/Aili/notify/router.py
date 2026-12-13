"""4-channel report routing matrix (Email, WhatsApp, Telegram, Viber) with failure isolation."""

from __future__ import annotations

from datetime import datetime, timezone

try:
    from ..config import AiliConfig, RoutingRule
    from ..egress_guard import EgressGuard
    from ..engine.state_store import StateStore
except ImportError:
    from config import AiliConfig, RoutingRule
    from egress_guard import EgressGuard
    from engine.state_store import StateStore

from .email_notifier import EmailNotifier
from .telegram_notifier import TelegramNotifier
from .viber_notifier import ViberNotifier
from .whatsapp_notifier import WhatsAppNotifier


def _should_send(policy: str, severity: str) -> bool:
    pol = str(policy or "off").strip().lower()
    if pol in ("all", "1", "true", "yes"):
        return True
    if pol == "critical_only":
        return (severity or "").lower() == "critical"
    return False


class NotificationRouter:
    """Routes events independently across Email, WhatsApp, Telegram, and Viber."""

    def __init__(
        self,
        cfg: AiliConfig,
        secrets: dict[str, str],
        egress_guard: EgressGuard,
        state_store: StateStore | None = None,
    ) -> None:
        self.cfg = cfg
        self.state_store = state_store
        self.email = EmailNotifier(cfg.email, secrets, egress_guard)
        self.whatsapp = WhatsAppNotifier(cfg.whatsapp, secrets, egress_guard)
        self.telegram = TelegramNotifier(cfg.telegram, secrets, egress_guard)
        self.viber = ViberNotifier(cfg.viber, secrets, egress_guard)

    def _rule_for(self, event_type: str) -> RoutingRule:
        key = event_type.strip().lower()
        return self.cfg.routing.get(key) or RoutingRule(event_type=key)

    def _invoke_channel(
        self,
        results: list[dict],
        event_type: str,
        channel: str,
        enabled: bool,
        policy: str,
        severity: str,
        fn,
        now_iso: str,
    ) -> None:
        # Enforce server-side enabled check even if matrix boolean is true.
        if not enabled or not _should_send(policy, severity):
            return
        try:
            res = fn()
        except Exception as exc:
            res = {"channel": channel, "sent": False, "status": "failed", "detail": str(exc)}
        res["timestamp"] = now_iso
        results.append(res)
        if self.state_store:
            self.state_store.record_notification(event_type, channel, res["status"], res.get("detail", ""))

    def dispatch(
        self,
        event_type: str,
        title: str,
        summary: str,
        severity: str = "info",
        details: list[str] | None = None,
    ) -> list[dict]:
        """Dispatch to enabled routed channels independently; failures never propagate."""
        rule = self._rule_for(event_type)
        now_iso = datetime.now(timezone.utc).isoformat()
        results: list[dict] = []

        self._invoke_channel(
            results, event_type, "email", self.cfg.email.enabled, rule.email, severity,
            lambda: self.email.send(title, summary, details), now_iso,
        )
        self._invoke_channel(
            results, event_type, "whatsapp", self.cfg.whatsapp.enabled, rule.whatsapp, severity,
            lambda: self.whatsapp.send(title, summary, severity), now_iso,
        )
        self._invoke_channel(
            results, event_type, "telegram", self.cfg.telegram.enabled, rule.telegram, severity,
            lambda: self.telegram.send(title, summary, severity), now_iso,
        )
        self._invoke_channel(
            results, event_type, "viber", self.cfg.viber.enabled, rule.viber, severity,
            lambda: self.viber.send(title, summary, severity), now_iso,
        )
        return results
