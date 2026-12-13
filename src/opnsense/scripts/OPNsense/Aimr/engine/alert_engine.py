"""Independent immediate critical-alert engine backed by SQLite state."""

from __future__ import annotations

try:
    from ..engine.state_store import StateStore
    from ..notify.router import NotificationRouter
except ImportError:
    from engine.state_store import StateStore
    from notify.router import NotificationRouter


class AlertEngine:
    """Processes deterministic alerts immediately with dedup, cooldown, and escalation."""

    def __init__(
        self,
        state_store: StateStore,
        router: NotificationRouter,
        cooldown_seconds: int = 300,
    ) -> None:
        self.state_store = state_store
        self.router = router
        self.cooldown_seconds = max(0, int(cooldown_seconds))

    def process_alerts(self, alert_dicts: list[dict], now_ts: float | None = None) -> list[dict]:
        """Deduplicate, persist, and immediately route alerts without waiting for LLM."""
        emitted: list[dict] = []
        for raw in alert_dicts:
            dedup_key = f"{raw.get('rule_id', 'unknown')}|{raw.get('category', 'security')}"
            candidate = dict(raw)
            candidate["schema_version"] = "1.0"
            candidate["dedup_key"] = dedup_key
            candidate["evidence_summary"] = {
                "event_count": int(raw.get("count", 1)),
                "source_refs": list(raw.get("evidence_refs") or [])[:10],
            }
            candidate["llm_enrichment"] = raw.get("llm_enrichment")

            should_emit, escalation, cooldown_iso = self.state_store.check_and_record_alert(
                candidate,
                cooldown_seconds=self.cooldown_seconds,
                now_ts=now_ts,
            )
            if not should_emit:
                continue

            candidate["escalation_level"] = escalation
            candidate["cooldown_until"] = cooldown_iso
            candidate["status"] = "escalated" if escalation > 1 else "active"

            delivery = self.router.dispatch(
                event_type="critical_alerts",
                title=str(candidate.get("title", "Critical Alert")),
                summary=str(candidate.get("description", "")),
                severity=str(candidate.get("severity", "high")),
                details=list(candidate.get("evidence_refs") or [])[:5],
            )
            candidate["notifications"] = delivery
            emitted.append(candidate)

        return emitted
