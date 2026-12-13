"""SQLite state store (/var/db/aili/state.sqlite3) & JSONL audit trail (pure stdlib)."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone

try:
    from ..pipeline.redactor import redact_text
except ImportError:
    from pipeline.redactor import redact_text

VALID_REC_STATUSES = ("new", "recurring", "acknowledged", "resolved", "no_longer_observed")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class StateStore:
    """Persists alert cooldown/escalation, recommendation statuses, delivery logs, and audit events."""

    def __init__(self, db_dir: str) -> None:
        self.db_dir = db_dir
        os.makedirs(db_dir, mode=0o750, exist_ok=True)
        self.db_path = os.path.join(db_dir, "state.sqlite3")
        self.audit_path = os.path.join(db_dir, "audit.jsonl")
        self._init_schema()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS alerts (
                    alert_id TEXT PRIMARY KEY,
                    dedup_key TEXT NOT NULL,
                    rule_id TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    count INTEGER NOT NULL DEFAULT 1,
                    status TEXT NOT NULL DEFAULT 'active',
                    escalation_level INTEGER NOT NULL DEFAULT 1,
                    cooldown_until REAL NOT NULL DEFAULT 0,
                    first_seen TEXT,
                    last_seen TEXT,
                    payload_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_alerts_dedup ON alerts(dedup_key);

                CREATE TABLE IF NOT EXISTS recommendations (
                    recommendation_id TEXT PRIMARY KEY,
                    fingerprint TEXT NOT NULL,
                    status TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS notification_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    status TEXT NOT NULL,
                    detail TEXT NOT NULL
                );
                """
            )
        try:
            os.chmod(self.db_path, 0o640)
        except OSError:
            pass

    def record_audit(self, action: str, actor: str = "ailid", outcome: str = "ok", detail: str = "") -> None:
        """Append a secret-redacted audit entry to /var/db/aili/audit.jsonl."""
        entry = {
            "timestamp": _utc_now(),
            "action": str(action)[:80],
            "actor": str(actor)[:64],
            "outcome": str(outcome)[:32],
            "detail": redact_text(str(detail))[:500],
        }
        try:
            with open(self.audit_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
            os.chmod(self.audit_path, 0o640)
        except OSError:
            pass

    def list_audit(self, limit: int = 100) -> list[dict]:
        if not os.path.isfile(self.audit_path):
            return []
        try:
            with open(self.audit_path, "r", encoding="utf-8") as fh:
                lines = fh.readlines()
        except OSError:
            return []
        out: list[dict] = []
        for line in reversed(lines[-max(1, min(500, limit)):]):
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
        return out

    def check_and_record_alert(
        self,
        alert: dict,
        cooldown_seconds: int = 300,
        now_ts: float | None = None,
    ) -> tuple[bool, int, str]:
        """Return (should_emit, escalation_level, cooldown_until_iso) with persistent dedup."""
        ts = time.time() if now_ts is None else float(now_ts)
        dedup_key = str(alert.get("dedup_key") or f"{alert.get('rule_id', 'unknown')}|global")

        with self._connect() as conn:
            row = conn.execute(
                "SELECT escalation_level, cooldown_until FROM alerts WHERE dedup_key = ? ORDER BY cooldown_until DESC LIMIT 1",
                (dedup_key,),
            ).fetchone()
            if row is not None and float(row["cooldown_until"]) > ts:
                return False, int(row["escalation_level"]), datetime.fromtimestamp(float(row["cooldown_until"]), tz=timezone.utc).isoformat()

            escalation = int(row["escalation_level"]) + 1 if row is not None else 1
            cooldown_until = ts + max(0, int(cooldown_seconds))
            cooldown_iso = datetime.fromtimestamp(cooldown_until, tz=timezone.utc).isoformat()

            enriched = dict(alert)
            enriched["dedup_key"] = dedup_key
            enriched["escalation_level"] = escalation
            enriched["cooldown_until"] = cooldown_iso
            enriched["status"] = "escalated" if escalation > 1 else "active"

            conn.execute(
                """
                INSERT OR REPLACE INTO alerts
                    (alert_id, dedup_key, rule_id, severity, title, description, count, status,
                     escalation_level, cooldown_until, first_seen, last_seen, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(alert.get("alert_id", "")),
                    dedup_key,
                    str(alert.get("rule_id", "")),
                    str(alert.get("severity", "high")),
                    str(alert.get("title", "")),
                    str(alert.get("description", "")),
                    int(alert.get("count", 1)),
                    enriched["status"],
                    escalation,
                    cooldown_until,
                    str(alert.get("first_seen", "")),
                    str(alert.get("last_seen", "")),
                    json.dumps(enriched, ensure_ascii=False),
                ),
            )
            return True, escalation, cooldown_iso

    def list_alerts(self, limit: int = 50) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM alerts ORDER BY cooldown_until DESC LIMIT ?",
                (max(1, min(200, int(limit))),),
            ).fetchall()
        out: list[dict] = []
        for row in rows:
            try:
                out.append(json.loads(row["payload_json"]))
            except ValueError:
                continue
        return out

    def get_recommendation_statuses(self) -> dict[str, str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT recommendation_id, status FROM recommendations").fetchall()
        return {str(r["recommendation_id"]): str(r["status"]) for r in rows}

    def set_recommendation_status(
        self,
        recommendation_id: str,
        status: str,
        fingerprint: str = "",
        note: str = "",
    ) -> dict:
        if status not in VALID_REC_STATUSES:
            raise ValueError(f"invalid recommendation status: {status!r}")
        now_iso = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO recommendations (recommendation_id, fingerprint, status, updated_at, note)
                VALUES (?, ?, ?, ?, ?)
                """,
                (recommendation_id, fingerprint, status, now_iso, str(note)[:500]),
            )
        self.record_audit("recommendation_status", actor="webui", outcome="ok", detail=f"{recommendation_id} -> {status}")
        return {"recommendation_id": recommendation_id, "status": status, "updated_at": now_iso}

    def record_notification(self, event_type: str, channel: str, status: str, detail: str = "") -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO notification_log (timestamp, event_type, channel, status, detail) VALUES (?, ?, ?, ?, ?)",
                (_utc_now(), str(event_type)[:64], str(channel)[:32], str(status)[:32], redact_text(str(detail))[:300]),
            )

    def list_notifications(self, limit: int = 50) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT timestamp, event_type, channel, status, detail FROM notification_log ORDER BY id DESC LIMIT ?",
                (max(1, min(200, int(limit))),),
            ).fetchall()
        return [dict(r) for r in rows]
