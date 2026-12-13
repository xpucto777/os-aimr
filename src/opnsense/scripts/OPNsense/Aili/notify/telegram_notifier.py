"""Telegram Bot API notifier guarded by EgressGuard (pure stdlib)."""

from __future__ import annotations

import html
import json
import socket
import time
import urllib.error
import urllib.request

try:
    from ..config import TelegramConfig
    from ..egress_guard import EgressBlockedError, EgressGuard, build_safe_opener
except ImportError:
    from config import TelegramConfig
    from egress_guard import EgressBlockedError, EgressGuard, build_safe_opener

_MAX_TELEGRAM_CHARS = 4096


def _scrub(text: str, token: str) -> str:
    if not token:
        return text
    return text.replace(token, "[REDACTED]")


class TelegramNotifier:
    """Sends HTML-escaped/plain alerts via Telegram Bot API or LAN Integration Relay."""

    def __init__(self, cfg: TelegramConfig, secrets: dict[str, str], egress_guard: EgressGuard) -> None:
        self.cfg = cfg
        self.secrets = secrets
        self.egress_guard = egress_guard
        self._opener = build_safe_opener(verify_tls=True)

    def _format_text(self, title: str, summary: str, severity: str) -> str:
        suffix = "\n...(truncated; see local report in /var/log/aili/)"
        if (self.cfg.parse_mode or "HTML").upper() == "HTML":
            body = (
                f"<b>[{html.escape(severity.upper())}] {html.escape(title)}</b>\n"
                f"{html.escape(summary)}"
            )
        else:
            body = f"[{severity.upper()}] {title}\n{summary}"
        if len(body) > _MAX_TELEGRAM_CHARS:
            body = body[: _MAX_TELEGRAM_CHARS - len(suffix)] + suffix
        return body

    def send(self, title: str, summary: str, severity: str = "high") -> dict:
        """Send a bounded Telegram message strictly through EgressGuard without leaking bot_token."""
        if not self.cfg.enabled:
            return {"channel": "telegram", "sent": False, "status": "skipped", "detail": "disabled"}
        if not self.cfg.chat_ids:
            return {"channel": "telegram", "sent": False, "status": "skipped", "detail": "no chat_ids configured"}

        token = self.secrets.get(self.cfg.bot_token_env, "") if self.cfg.bot_token_env else ""
        if not token:
            return {"channel": "telegram", "sent": False, "status": "failed", "detail": "missing bot token in secrets.env"}

        base = (self.cfg.api_base_url or "https://api.telegram.org").rstrip("/")
        url = f"{base}/bot{token}/sendMessage"
        try:
            self.egress_guard.validate_url(url)
        except EgressBlockedError as exc:
            return {"channel": "telegram", "sent": False, "status": "blocked", "detail": _scrub(str(exc), token)}

        text = self._format_text(title, summary, severity)
        sent_count = 0
        errors: list[str] = []

        for chat_id in self.cfg.chat_ids:
            payload: dict = {
                "chat_id": chat_id,
                "text": text,
                "disable_notification": bool(self.cfg.disable_notification),
            }
            if (self.cfg.parse_mode or "HTML").upper() == "HTML":
                payload["parse_mode"] = "HTML"

            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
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
                    return {"channel": "telegram", "sent": False, "status": "blocked", "detail": _scrub(str(exc), token)}
                except (urllib.error.HTTPError, urllib.error.URLError, socket.timeout, TimeoutError, OSError) as exc:
                    last_err = _scrub(str(exc), token)
                    if attempt + 1 < attempts:
                        time.sleep(min(2.0, 0.25 * (2 ** attempt)))
            if ok:
                sent_count += 1
            else:
                errors.append(last_err)

        if sent_count == len(self.cfg.chat_ids):
            return {"channel": "telegram", "sent": True, "status": "sent", "detail": f"sent to {sent_count} chat(s)"}
        if sent_count > 0:
            return {"channel": "telegram", "sent": True, "status": "partial", "detail": f"{sent_count} sent; errors: {'; '.join(errors)[:160]}"}
        return {"channel": "telegram", "sent": False, "status": "failed", "detail": "; ".join(errors)[:200]}

    def test_telegram(self) -> dict:
        return self.send(
            "Test Alert",
            "Connectivity test from OPNsense AI Monitoring and Reporting (os-aili).",
            severity="info",
        )
