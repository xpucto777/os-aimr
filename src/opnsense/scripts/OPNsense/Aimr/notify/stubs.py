"""Disabled-by-default notification channel stubs for local baseline (no I/O)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class NotificationStub:
    channel: str
    enabled: bool = False

    def send(self, alert: dict) -> dict:
        """No-op dispatch for Stages 1-6 local baseline."""
        return {
            "channel": self.channel,
            "sent": False,
            "reason": "disabled_in_local_baseline",
            "alert_id": str(alert.get("alert_id", "")),
        }


def get_default_notifiers() -> list[NotificationStub]:
    """Return disabled stubs for future Email and WhatsApp channels."""
    return [
        NotificationStub(channel="email", enabled=False),
        NotificationStub(channel="whatsapp", enabled=False),
    ]
