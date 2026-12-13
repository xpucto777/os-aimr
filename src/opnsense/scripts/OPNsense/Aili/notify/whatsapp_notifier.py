"""Official Meta WhatsApp Business Platform Cloud API notifier (v27.0, pure stdlib)."""

from __future__ import annotations

import json
import re
import socket
import time
import urllib.error
import urllib.request

try:
    from ..config import WhatsAppConfig
    from ..egress_guard import EgressBlockedError, EgressGuard, build_safe_opener
except ImportError:
    from config import WhatsAppConfig
    from egress_guard import EgressBlockedError, EgressGuard, build_safe_opener


def _scrub(text: str, secret: str) -> str:
    if not secret:
        return text
    return text.replace(secret, "[REDACTED]")


class WhatsAppNotifier:
    """Sends compact template notifications via Meta WhatsApp Cloud API or LAN Relay."""

    def __init__(self, cfg: WhatsAppConfig, secrets: dict[str, str], egress_guard: EgressGuard) -> None:
        self.cfg = cfg
        self.secrets = secrets
        self.egress_guard = egress_guard
        self._opener = build_safe_opener(verify_tls=True)

    def _endpoint(self) -> str:
        base = (self.cfg.api_base_url or "https://graph.facebook.com/v27.0").rstrip("/")
        return f"{base}/{self.cfg.phone_number_id}/messages"

    def send(self, title: str, summary: str, severity: str = "high") -> dict:
        """Send a compact alert/summary message strictly through EgressGuard."""
        if not self.cfg.enabled:
            return {"channel": "whatsapp", "sent": False, "status": "skipped", "detail": "disabled"}
        if not self.cfg.phone_number_id or not self.cfg.recipient_numbers:
            return {"channel": "whatsapp", "sent": False, "status": "skipped", "detail": "incomplete configuration"}

        token = self.secrets.get(self.cfg.access_token_env, "") if self.cfg.access_token_env else ""
        if not token:
            return {"channel": "whatsapp", "sent": False, "status": "failed", "detail": "missing access token in secrets.env"}

        url = self._endpoint()
        try:
            self.egress_guard.validate_url(url)
        except EgressBlockedError as exc:
            return {"channel": "whatsapp", "sent": False, "status": "blocked", "detail": _scrub(str(exc), token)}

        compact_text = f"[{severity.upper()}] {title}: {summary}"[:400]
        sent_count = 0
        errors: list[str] = []

        for raw_recipient in self.cfg.recipient_numbers:
            recipient = re.sub(r"[^0-9]", "", raw_recipient)
            if not recipient:
                continue
            template_obj: dict = {
                "name": self.cfg.template_name or "hello_world",
                "language": {"code": self.cfg.template_language or "en_US"},
            }
            # Meta's built-in hello_world template rejects body parameters.
            if template_obj["name"] != "hello_world":
                template_obj["components"] = [
                    {
                        "type": "body",
                        "parameters": [{"type": "text", "text": compact_text}],
                    }
                ]
            payload = {
                "messaging_product": "whatsapp",
                "to": recipient,
                "type": "template",
                "template": template_obj,
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {token}",
                },
                method="POST",
            )
            attempts = max(1, int(self.cfg.retries) + 1)
            last_err = ""
            ok = False
            for attempt in range(attempts):
                try:
                    with self._opener.open(req, timeout=self.cfg.timeout_seconds) as resp:
                        status = int(getattr(resp, "status", 200))
                        if 200 <= status < 300:
                            ok = True
                            break
                        last_err = f"HTTP {status}"
                except EgressBlockedError as exc:
                    return {"channel": "whatsapp", "sent": False, "status": "blocked", "detail": _scrub(str(exc), token)}
                except (urllib.error.HTTPError, urllib.error.URLError, socket.timeout, TimeoutError, OSError) as exc:
                    last_err = _scrub(str(exc), token)
                    if attempt + 1 < attempts:
                        time.sleep(min(2.0, 0.25 * (2 ** attempt)))
            if ok:
                sent_count += 1
            else:
                errors.append(last_err)

        if sent_count == len(self.cfg.recipient_numbers):
            return {"channel": "whatsapp", "sent": True, "status": "sent", "detail": f"sent to {sent_count} recipient(s)"}
        if sent_count > 0:
            return {"channel": "whatsapp", "sent": True, "status": "partial", "detail": f"{sent_count} sent; errors: {'; '.join(errors)[:160]}"}
        return {"channel": "whatsapp", "sent": False, "status": "failed", "detail": "; ".join(errors)[:200] or "no valid recipients"}

    def test_whatsapp(self) -> dict:
        return self.send(
            "Test Alert",
            "Connectivity test from OPNsense AI Monitoring and Reporting (os-aili).",
            severity="info",
        )
