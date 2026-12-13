"""Email notifier supporting local_postfix, external_smtp, and authenticated_smtp (pure stdlib)."""

from __future__ import annotations

import html
import smtplib
import ssl
import time
from email.message import EmailMessage

try:
    from ..config import EmailConfig
    from ..egress_guard import EgressBlockedError, EgressGuard
except ImportError:
    from config import EmailConfig
    from egress_guard import EgressBlockedError, EgressGuard


class EmailNotifier:
    """Sends compact TXT+HTML notifications strictly through EgressGuard."""

    def __init__(self, cfg: EmailConfig, secrets: dict[str, str], egress_guard: EgressGuard) -> None:
        self.cfg = cfg
        self.secrets = secrets
        self.egress_guard = egress_guard

    def _build_message(self, subject: str, summary: str, details: list[str] | None = None) -> EmailMessage:
        msg = EmailMessage()
        msg["From"] = self.cfg.sender
        msg["To"] = ", ".join(self.cfg.recipients)
        msg["Subject"] = f"{self.cfg.subject_prefix} {subject}".strip()

        detail_lines = details or []
        txt_body = summary + ("\n\n" + "\n".join(f"- {d}" for d in detail_lines) if detail_lines else "")
        msg.set_content(txt_body)

        html_items = "".join(f"<li>{html.escape(d)}</li>" for d in detail_lines)
        html_body = (
            f"<html><body><p>{html.escape(summary)}</p>"
            + (f"<ul>{html_items}</ul>" if html_items else "")
            + "<p><small>OPNsense AI Log Intelligence (Read-Only)</small></p></body></html>"
        )
        msg.add_alternative(html_body, subtype="html")
        return msg

    def send(self, subject: str, summary: str, details: list[str] | None = None) -> dict:
        """Send an email respecting egress_guard and TLS verification."""
        if not self.cfg.enabled:
            return {"channel": "email", "sent": False, "status": "skipped", "detail": "disabled"}
        if not self.cfg.recipients:
            return {"channel": "email", "sent": False, "status": "skipped", "detail": "no recipients"}

        try:
            host, port = self.egress_guard.validate_smtp(
                self.cfg.host,
                self.cfg.port,
                allow_local_postfix=(
                    self.cfg.mode == "local_postfix" and self.cfg.allow_local_postfix_offline
                ),
            )
        except EgressBlockedError as exc:
            return {"channel": "email", "sent": False, "status": "blocked", "detail": str(exc)}

        msg = self._build_message(subject, summary, details)
        password = self.secrets.get(self.cfg.password_env, "") if self.cfg.password_env else ""
        attempts = max(1, int(self.cfg.retries) + 1)
        last_err = ""

        for attempt in range(attempts):
            try:
                tls_ctx = ssl.create_default_context()
                if self.cfg.tls_mode == "smtps":
                    with smtplib.SMTP_SSL(host, port, timeout=self.cfg.timeout_seconds, context=tls_ctx) as smtp:
                        if self.cfg.mode == "authenticated_smtp" and self.cfg.username:
                            smtp.login(self.cfg.username, password)
                        smtp.send_message(msg)
                else:
                    with smtplib.SMTP(host, port, timeout=self.cfg.timeout_seconds) as smtp:
                        if self.cfg.tls_mode == "starttls":
                            smtp.starttls(context=tls_ctx)
                        if self.cfg.mode == "authenticated_smtp" and self.cfg.username:
                            smtp.login(self.cfg.username, password)
                        smtp.send_message(msg)
                return {"channel": "email", "sent": True, "status": "sent", "detail": f"delivered via {host}:{port}"}
            except (OSError, smtplib.SMTPException) as exc:
                last_err = str(exc)
                if attempt + 1 < attempts:
                    time.sleep(min(2.0, 0.25 * (2 ** attempt)))

        return {"channel": "email", "sent": False, "status": "failed", "detail": last_err}

    def test_email(self) -> dict:
        return self.send(
            "Test Notification",
            "Connectivity test from OPNsense AI Log Intelligence (os-aimr).",
            ["No sensitive logs are included in test messages."],
        )
