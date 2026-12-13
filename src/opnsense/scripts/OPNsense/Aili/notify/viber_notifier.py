"""Viber Bot API notifier guarded by EgressGuard (pure stdlib)."""

from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.request

try:
    from ..config import ViberConfig
    from ..egress_guard import EgressBlockedError, EgressGuard, build_safe_opener
except ImportError:
    from config import ViberConfig
    from egress_guard import EgressBlockedError, EgressGuard, build_safe_opener

_MAX_VIBER_CHARS = 7000


def _scrub(text: str, token: str) -> str:
    if not token:
        return text
    return text.replace(token, "[REDACTED]")


class ViberNotifier:
    """Sends text messages via Rakuten Viber Bot API (/pa/send_message) or LAN Relay."""

    def __init__(self, cfg: ViberConfig, secrets: dict[str, str], egress_guard: EgressGuard) -> None:
        self.cfg = cfg
        self.secrets = secrets
        self.egress_guard = egress_guard
        self._opener = build_safe_opener(verify_tls=True)

    def send(self, title: str, summary: str, severity: str = "high") -> dict:
        """Send a bounded Viber message per receiver strictly through EgressGuard."""
        if not self.cfg.enabled:
            return {"channel": "viber", "sent": False, "status": "skipped", "detail": "disabled"}
        if not self.cfg.receiver_ids:
            return {"channel": "viber", "sent": False, "status": "skipped", "detail": "no receiver_ids configured"}

        token = self.secrets.get(self.cfg.auth_token_env, "") if self.cfg.auth_token_env else ""
        if not token:
            return {"channel": "viber", "sent": False, "status": "failed", "detail": "missing auth token in secrets.env"}

        base = (self.cfg.api_base_url or "https://chatapi.viber.com").rstrip("/")
        url = f"{base}/pa/send_message"
        try:
            self.egress_guard.validate_url(url)
        except EgressBlockedError as exc:
            return {"channel": "viber", "sent": False, "status": "blocked", "detail": _scrub(str(exc), token)}

        text = f"[{severity.upper()}] {title}\n{summary}"[:_MAX_VIBER_CHARS]
        sender_name = (self.cfg.sender_name or "OPNsense AILI")[:28]
        sent_count = 0
        errors: list[str] = []

        for receiver_id in self.cfg.receiver_ids:
            payload = {
                "receiver": receiver_id,
                "min_api_version": 1,
                "sender": {"name": sender_name},
                "type": "text",
                "text": text,
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "X-Viber-Auth-Token": token,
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
                    return {"channel": "viber", "sent": False, "status": "blocked", "detail": _scrub(str(exc), token)}
                except (urllib.error.HTTPError, urllib.error.URLError, socket.timeout, TimeoutError, OSError) as exc:
                    last_err = _scrub(str(exc), token)
                    if attempt + 1 < attempts:
                        time.sleep(min(2.0, 0.25 * (2 ** attempt)))
            if ok:
                sent_count += 1
            else:
                errors.append(last_err)

        if sent_count == len(self.cfg.receiver_ids):
            return {"channel": "viber", "sent": True, "status": "sent", "detail": f"sent to {sent_count} receiver(s)"}
        if sent_count > 0:
            return {"channel": "viber", "sent": True, "status": "partial", "detail": f"{sent_count} sent; errors: {'; '.join(errors)[:160]}"}
        return {"channel": "viber", "sent": False, "status": "failed", "detail": "; ".join(errors)[:200]}

    def test_viber(self) -> dict:
        return self.send(
            "Test Alert",
            "Connectivity test from OPNsense AI Monitoring and Reporting (os-aili).",
            severity="info",
        )
