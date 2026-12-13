"""Per-event notification router with strict channel failure isolation."""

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
from .whatsapp_notifier import WhatsAppNotifier


def _should_send(policy: str, severity: str) -> bool:
    pol = (policy or "off").lower()
    if pol == "all":
        return True
    if pol == "critical_only":
        return (severity or "").lower() == "critical"
    return False


class NotificationRouter:
    """Routes events independently to Email and WhatsApp; failures never propagate."""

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

    def _rule_for(self, event_type: str) -> RoutingRule:
        key = event_type.strip().lower()
        return self.cfg.routing.get(key) or RoutingRule(event_type=key, email="off", whatsapp="off")

    def dispatch(
        self,
        event_type: str,
        title: str,
        summary: str,
        severity: str = "info",
        details: list[str] | None = None,
    ) -> list[dict]:
        """Dispatch to configured channels independently, returning delivery status dicts."""
        rule = self._rule_for(event_type)
        now_iso = datetime.now(timezone.utc).isoformat()
        results: list[dict] = []

        if _should_send(rule.email, severity):
            try:
                res = self.email.send(title, summary, details)
            except Exception as exc:
                res = {"channel": "email", "sent": False, "status": "failed", "detail": str(exc)}
            res["timestamp"] = now_iso
            results.append(res)
            if self.state_store:
                self.state_store.record_notification(event_type, "email", res["status"], res.get("detail", ""))

        if _should_send(rule.whatsapp, severity):
            try:
                res = self.whatsapp.send(title, summary, severity)
            except Exception as exc:
                res = {"channel": "whatsapp", "sent": False, "status": "failed", "detail": str(exc)}
            res["timestamp"] = now_iso
            results.append(res)
            if self.state_store:
                self.state_store.record_notification(event_type, "whatsapp", res["status"], res.get("detail", ""))

        return results
