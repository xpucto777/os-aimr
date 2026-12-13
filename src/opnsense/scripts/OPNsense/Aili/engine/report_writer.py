"""Atomic local JSON, HTML, and TXT report writer with retention & disk quota."""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import tempfile
import time
from datetime import datetime, timezone

SCHEMA_VERSION = "1.0"
PLUGIN_VERSION = "0.1.0"

REPORT_CATEGORIES = (
    "system",
    "security",
    "nginx",
    "summary",
    "recommendations",
    "alerts",
    "archive",
)

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,80}$")


def ensure_report_dirs(base_dir: str) -> None:
    """Create base report directory and all category subdirectories (0750)."""
    os.makedirs(base_dir, mode=0o750, exist_ok=True)
    for cat in REPORT_CATEGORIES:
        os.makedirs(os.path.join(base_dir, cat), mode=0o750, exist_ok=True)


def sanitize_report_id(report_id: str) -> str:
    """Validate report_id strictly to prevent path traversal."""
    if not isinstance(report_id, str) or not _SAFE_ID_RE.match(report_id):
        raise ValueError(f"invalid report_id: {report_id!r}")
    return report_id


def _validate_category(category: str) -> str:
    if category not in REPORT_CATEGORIES:
        raise ValueError(f"invalid report category: {category!r}")
    return category


def normalize_finding(item: dict, detection_source: str = "llm") -> dict:
    """Normalize a finding dict into Schema 1.0 Shared Finding shape."""
    title = str(item.get("title", "Observation")).strip()[:200]
    detail = str(item.get("detail", "")).strip()[:2000]
    refs = item.get("evidence_refs") or []
    fid_raw = f"{detection_source}|{title}|{detail[:120]}".encode("utf-8", errors="replace")
    fid = item.get("finding_id") or f"fnd_{hashlib.sha256(fid_raw).hexdigest()[:16]}"
    ev = item.get("evidence")
    if not isinstance(ev, dict):
        ev = {
            "source_logs": [],
            "event_count": len(refs) if refs else 1,
            "first_seen": "",
            "last_seen": "",
            "source_refs": [
                {"source": "", "path": "", "line_no": 0, "offset": 0, "timestamp": "", "excerpt": str(r)[:256]}
                for r in refs[:20]
            ],
        }
    return {
        "finding_id": fid,
        "category": str(item.get("category", "security")),
        "title": title,
        "severity": str(item.get("severity", "info")),
        "confidence": float(item.get("confidence", 0.5)),
        "detection_source": str(item.get("detection_source", detection_source)),
        "affected_service": str(item.get("affected_service", "")),
        "affected_asset": str(item.get("affected_asset", "")),
        "observed_facts": list(item.get("observed_facts") or ([detail] if detail else [])),
        "model_interpretation": str(item.get("model_interpretation", detail if detection_source != "deterministic" else "")),
        "inferred_possibilities": list(item.get("inferred_possibilities") or []),
        "evidence": ev,
        "recommended_investigation": list(item.get("recommended_investigation") or []),
    }


def _atomic_write_text(path: str, content: str) -> None:
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, mode=0o750, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(dir=directory, prefix=".aili-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.chmod(tmp_path, 0o640)
        os.replace(tmp_path, path)
    except OSError:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise


def _render_txt(category: str, report_id: str, payload: dict) -> str:
    created = payload.get("created_at") or payload.get("generated_at", "")
    execution = payload.get("execution") or {}
    mode = execution.get("analysis_mode") or payload.get("analysis_mode", "deterministic")
    lines = [
        f"OPNsense AI Log Intelligence Report (schema {payload.get('schema_version', SCHEMA_VERSION)})",
        f"Category: {category}",
        f"Report ID: {report_id}",
        f"Created At: {created}",
        f"Severity: {payload.get('severity', 'info')}",
        f"Analysis Mode: {mode}",
        "",
        "Summary:",
        str(payload.get("summary", "")),
        "",
    ]
    alerts = payload.get("alerts") or []
    if alerts:
        lines.append("Alerts:")
        for a in alerts:
            lines.append(f"  - [{a.get('severity', 'info')}] {a.get('title', '')} (count={a.get('count', 1)})")
            if a.get("description"):
                lines.append(f"    {a['description']}")
        lines.append("")

    findings = payload.get("findings") or []
    if findings:
        lines.append("Findings:")
        for f in findings:
            detail = f.get("detail") or f.get("model_interpretation") or "; ".join(f.get("observed_facts") or [])
            lines.append(f"  - {f.get('title', '')}: {detail}")
        lines.append("")

    recs = payload.get("recommendations") or []
    if recs:
        lines.append("Recommendations (Human Review Only — auto_executed: false):")
        for r in recs:
            if isinstance(r, dict):
                title = r.get("suggested_action") or r.get("title", "")
                rat = r.get("finding") or r.get("rationale", "")
                lines.append(f"  - [{r.get('priority', 'p3')}] {title}: {rat}")
            else:
                lines.append(f"  - {r}")
        lines.append("")

    return "\n".join(lines)


def _render_html(category: str, report_id: str, payload: dict) -> str:
    esc = html.escape
    created = str(payload.get("created_at") or payload.get("generated_at", ""))
    execution = payload.get("execution") or {}
    mode = str(execution.get("analysis_mode") or payload.get("analysis_mode", "deterministic"))
    parts = [
        "<!DOCTYPE html>",
        '<html lang="en"><head><meta charset="utf-8">',
        f"<title>AILI Report: {esc(category)} / {esc(report_id)}</title>",
        "<style>body{font-family:system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem;}"
        "pre{background:#f5f5f5;padding:1rem;overflow-x:auto;}</style>",
        "</head><body>",
        f"<h1>AILI {esc(category.title())} Report</h1>",
        f"<p><strong>Schema:</strong> {esc(str(payload.get('schema_version', SCHEMA_VERSION)))} | "
        f"<strong>Report ID:</strong> {esc(report_id)} | "
        f"<strong>Created:</strong> {esc(created)} | "
        f"<strong>Severity:</strong> {esc(str(payload.get('severity', 'info')))} | "
        f"<strong>Mode:</strong> {esc(mode)}</p>",
        f"<h2>Summary</h2><p>{esc(str(payload.get('summary', '')))}</p>",
    ]

    alerts = payload.get("alerts") or []
    if alerts:
        parts.append("<h2>Alerts</h2><ul>")
        for a in alerts:
            parts.append(
                f"<li><strong>[{esc(str(a.get('severity', 'info')))}] "
                f"{esc(str(a.get('title', '')))}</strong> "
                f"(count={esc(str(a.get('count', 1)))}) &mdash; "
                f"{esc(str(a.get('description', '')))}</li>"
            )
        parts.append("</ul>")

    findings = payload.get("findings") or []
    if findings:
        parts.append("<h2>Findings</h2><ul>")
        for f in findings:
            detail = f.get("detail") or f.get("model_interpretation") or "; ".join(f.get("observed_facts") or [])
            parts.append(
                f"<li><strong>{esc(str(f.get('title', '')))}:</strong> "
                f"{esc(str(detail))}</li>"
            )
        parts.append("</ul>")

    recs = payload.get("recommendations") or []
    if recs:
        parts.append("<h2>Recommendations (Human Review Only)</h2><ul>")
        for r in recs:
            if isinstance(r, dict):
                title = r.get("suggested_action") or r.get("title", "")
                rat = r.get("finding") or r.get("rationale", "")
                parts.append(
                    f"<li><strong>[{esc(str(r.get('priority', 'p3')))}] "
                    f"{esc(str(title))}:</strong> {esc(str(rat))}</li>"
                )
            else:
                parts.append(f"<li>{esc(str(r))}</li>")
        parts.append("</ul>")

    pretty_json = json.dumps(payload, indent=2, ensure_ascii=False)
    parts.append(f"<h2>Raw JSON</h2><pre>{esc(pretty_json)}</pre>")
    parts.append("</body></html>")
    return "\n".join(parts)


def write_atomic_report(
    base_dir: str,
    category: str,
    report_id: str,
    payload: dict,
) -> dict[str, str]:
    """Write Schema 1.0 JSON, TXT, HTML report files atomically plus latest.json."""
    cat = _validate_category(category)
    rid = sanitize_report_id(report_id)
    cat_dir = os.path.join(base_dir, cat)
    os.makedirs(cat_dir, mode=0o750, exist_ok=True)

    now_iso = datetime.now(timezone.utc).isoformat()
    enriched = dict(payload)
    enriched.setdefault("schema_version", SCHEMA_VERSION)
    enriched.setdefault("plugin_version", PLUGIN_VERSION)
    enriched.setdefault("report_type", cat)
    enriched.setdefault("report_id", rid)
    enriched.setdefault("category", cat)
    enriched.setdefault("created_at", enriched.get("generated_at") or now_iso)
    enriched.setdefault("generated_at", enriched["created_at"])
    enriched.setdefault("analysis_period", {"start": enriched["created_at"], "end": enriched["created_at"]})
    enriched.setdefault("sources", {"active": [], "collection_gaps": []})
    enriched.setdefault(
        "execution",
        {
            "analysis_mode": enriched.get("analysis_mode", "deterministic"),
            "llm_status": "disabled",
            "llm_profile": "",
            "limitations": [],
        },
    )

    json_text = json.dumps(enriched, indent=2, ensure_ascii=False)
    txt_text = _render_txt(cat, rid, enriched)
    html_text = _render_html(cat, rid, enriched)

    json_path = os.path.join(cat_dir, f"{rid}.json")
    txt_path = os.path.join(cat_dir, f"{rid}.txt")
    html_path = os.path.join(cat_dir, f"{rid}.html")
    latest_path = os.path.join(cat_dir, "latest.json")

    _atomic_write_text(json_path, json_text)
    _atomic_write_text(txt_path, txt_text)
    _atomic_write_text(html_path, html_text)
    _atomic_write_text(latest_path, json_text)

    return {"json": json_path, "txt": txt_path, "html": html_path}


def list_reports(
    base_dir: str,
    category: str,
    limit: int = 50,
    severity: str = "",
    date_prefix: str = "",
) -> list[dict]:
    """Return newest-first report summary dicts for *category* (excluding latest.json)."""
    cat = _validate_category(category)
    cat_dir = os.path.join(base_dir, cat)
    if not os.path.isdir(cat_dir):
        return []

    entries: list[tuple[float, str]] = []
    for name in os.listdir(cat_dir):
        if not name.endswith(".json") or name == "latest.json" or name.startswith("."):
            continue
        full = os.path.join(cat_dir, name)
        try:
            entries.append((os.stat(full).st_mtime, full))
        except OSError:
            continue

    entries.sort(key=lambda pair: (pair[0], pair[1]), reverse=True)
    sev_filter = severity.strip().lower()
    date_filter = date_prefix.strip()
    results: list[dict] = []
    for _, full in entries:
        if len(results) >= max(1, int(limit)):
            break
        try:
            with open(full, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            rep_sev = str(data.get("severity", "info")).lower()
            created = str(data.get("created_at") or data.get("generated_at", ""))
            if sev_filter and rep_sev != sev_filter:
                continue
            if date_filter and not created.startswith(date_filter):
                continue
            rid = os.path.splitext(os.path.basename(full))[0]
            execution = data.get("execution") or {}
            results.append(
                {
                    "schema_version": data.get("schema_version", SCHEMA_VERSION),
                    "report_id": data.get("report_id", rid),
                    "category": cat,
                    "generated_at": created,
                    "severity": rep_sev,
                    "summary": str(data.get("summary", ""))[:200],
                    "analysis_mode": execution.get("analysis_mode") or data.get("analysis_mode", "deterministic"),
                }
            )
        except (OSError, ValueError):
            continue
    return results


def get_disk_usage(base_dir: str) -> dict:
    """Calculate disk usage strictly within AILI report directories (never sources)."""
    total_bytes = 0
    by_category: dict[str, int] = {}
    for cat in REPORT_CATEGORIES:
        cat_dir = os.path.join(base_dir, cat)
        cat_bytes = 0
        if os.path.isdir(cat_dir):
            for name in os.listdir(cat_dir):
                full = os.path.join(cat_dir, name)
                if os.path.isfile(full):
                    try:
                        cat_bytes += os.stat(full).st_size
                    except OSError:
                        continue
        by_category[cat] = cat_bytes
        total_bytes += cat_bytes
    return {
        "total_bytes": total_bytes,
        "total_mb": round(total_bytes / (1024 * 1024), 3),
        "by_category": by_category,
    }


def enforce_disk_quota(base_dir: str, max_mb: int = 256) -> int:
    """Prune oldest AILI report files (archive first, never sources) until under *max_mb*."""
    max_bytes = max(1, int(max_mb)) * 1024 * 1024
    usage = get_disk_usage(base_dir)["total_bytes"]
    if usage <= max_bytes:
        return 0

    candidates: list[tuple[int, float, str, int]] = []
    for cat in REPORT_CATEGORIES:
        cat_dir = os.path.join(base_dir, cat)
        if not os.path.isdir(cat_dir):
            continue
        priority = 0 if cat == "archive" else 1
        for name in os.listdir(cat_dir):
            if name == "latest.json" or name.startswith("."):
                continue
            full = os.path.join(cat_dir, name)
            if os.path.isfile(full):
                try:
                    st = os.stat(full)
                    candidates.append((priority, st.st_mtime, full, st.st_size))
                except OSError:
                    continue

    candidates.sort(key=lambda item: (item[0], item[1]))
    removed = 0
    for _, _, path, size in candidates:
        if usage <= max_bytes:
            break
        try:
            os.unlink(path)
            usage -= size
            removed += 1
        except OSError:
            continue
    return removed


def apply_retention(
    base_dir: str,
    max_age_days: int = 30,
    max_reports_per_category: int = 200,
    disk_quota_mb: int | None = None,
) -> int:
    """Remove expired/excess report triplets outside archive, preserving latest.json."""
    removed = 0
    cutoff = time.time() - (max(1, int(max_age_days)) * 86400)
    max_keep = max(1, int(max_reports_per_category))

    for cat in REPORT_CATEGORIES:
        if cat == "archive":
            continue
        cat_dir = os.path.join(base_dir, cat)
        if not os.path.isdir(cat_dir):
            continue

        json_files: list[tuple[float, str]] = []
        for name in os.listdir(cat_dir):
            if not name.endswith(".json") or name == "latest.json" or name.startswith("."):
                continue
            full = os.path.join(cat_dir, name)
            try:
                json_files.append((os.stat(full).st_mtime, full))
            except OSError:
                continue

        json_files.sort(key=lambda pair: pair[0], reverse=True)
        for idx, (mtime, json_path) in enumerate(json_files):
            if idx >= max_keep or mtime < cutoff:
                stem = json_path[:-5]
                for ext in (".json", ".txt", ".html"):
                    target = stem + ext
                    if os.path.exists(target):
                        try:
                            os.unlink(target)
                            removed += 1
                        except OSError:
                            pass

    if disk_quota_mb is not None:
        removed += enforce_disk_quota(base_dir, max_mb=disk_quota_mb)
    return removed
