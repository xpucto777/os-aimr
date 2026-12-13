"""Atomic local JSON, HTML, and TXT report writer with retention caps."""

from __future__ import annotations

import html
import json
import os
import re
import tempfile
import time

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
    lines = [
        f"OPNsense AI Log Intelligence Report",
        f"Category: {category}",
        f"Report ID: {report_id}",
        f"Generated At: {payload.get('generated_at', '')}",
        f"Severity: {payload.get('severity', 'info')}",
        f"Analysis Mode: {payload.get('analysis_mode', 'deterministic')}",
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
            lines.append(f"  - {f.get('title', '')}: {f.get('detail', '')}")
        lines.append("")

    recs = payload.get("recommendations") or []
    if recs:
        lines.append("Recommendations (Human Review Only):")
        for r in recs:
            if isinstance(r, dict):
                lines.append(f"  - [{r.get('priority', 'medium')}] {r.get('title', '')}: {r.get('rationale', '')}")
            else:
                lines.append(f"  - {r}")
        lines.append("")

    return "\n".join(lines)


def _render_html(category: str, report_id: str, payload: dict) -> str:
    esc = html.escape
    parts = [
        "<!DOCTYPE html>",
        '<html lang="en"><head><meta charset="utf-8">',
        f"<title>AILI Report: {esc(category)} / {esc(report_id)}</title>",
        "<style>body{font-family:system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem;}"
        "pre{background:#f5f5f5;padding:1rem;overflow-x:auto;}</style>",
        "</head><body>",
        f"<h1>AILI {esc(category.title())} Report</h1>",
        f"<p><strong>Report ID:</strong> {esc(report_id)} | "
        f"<strong>Generated:</strong> {esc(str(payload.get('generated_at', '')))} | "
        f"<strong>Severity:</strong> {esc(str(payload.get('severity', 'info')))} | "
        f"<strong>Mode:</strong> {esc(str(payload.get('analysis_mode', 'deterministic')))}</p>",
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
            parts.append(
                f"<li><strong>{esc(str(f.get('title', '')))}:</strong> "
                f"{esc(str(f.get('detail', '')))}</li>"
            )
        parts.append("</ul>")

    recs = payload.get("recommendations") or []
    if recs:
        parts.append("<h2>Recommendations (Human Review Only)</h2><ul>")
        for r in recs:
            if isinstance(r, dict):
                parts.append(
                    f"<li><strong>[{esc(str(r.get('priority', 'medium')))}] "
                    f"{esc(str(r.get('title', '')))}:</strong> "
                    f"{esc(str(r.get('rationale', '')))}</li>"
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
    """Write JSON, TXT, HTML report files atomically plus category latest.json."""
    cat = _validate_category(category)
    rid = sanitize_report_id(report_id)
    cat_dir = os.path.join(base_dir, cat)
    os.makedirs(cat_dir, mode=0o750, exist_ok=True)

    enriched = dict(payload)
    enriched.setdefault("category", cat)
    enriched.setdefault("report_id", rid)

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


def list_reports(base_dir: str, category: str, limit: int = 50) -> list[dict]:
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
    results: list[dict] = []
    for _, full in entries[: max(1, int(limit))]:
        try:
            with open(full, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            rid = os.path.splitext(os.path.basename(full))[0]
            results.append(
                {
                    "report_id": data.get("report_id", rid),
                    "category": cat,
                    "generated_at": data.get("generated_at", ""),
                    "severity": data.get("severity", "info"),
                    "summary": str(data.get("summary", ""))[:200],
                    "analysis_mode": data.get("analysis_mode", "deterministic"),
                }
            )
        except (OSError, ValueError):
            continue
    return results


def apply_retention(
    base_dir: str,
    max_age_days: int = 30,
    max_reports_per_category: int = 200,
) -> int:
    """Remove expired or excess report triplets outside archive, preserving latest.json."""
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
    return removed
