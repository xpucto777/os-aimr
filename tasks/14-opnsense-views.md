# Task 14: OPNsense 26.7 Volt Views (Dashboard, Reports, Recommendations, Settings)

## Objective
Create the four OPNsense 26.7 Volt views connected to the MVC API endpoints (`api/aimr/*`), using `layout_partials/base_apply_button.volt` on the settings page.

## Exact Files
1. `src/opnsense/mvc/app/views/OPNsense/Aimr/index.volt`
2. `src/opnsense/mvc/app/views/OPNsense/Aimr/reports.volt`
3. `src/opnsense/mvc/app/views/OPNsense/Aimr/recommendations.volt`
4. `src/opnsense/mvc/app/views/OPNsense/Aimr/settings.volt`

## Contracts
- `index.volt` (Dashboard):
  - Displays service status badge, egress mode, Ollama health, last tick timestamp, scheduler task table, and a "Run Once Now" button (`POST /api/aimr/service/runOnce`).
- `reports.volt`:
  - Category selector (`security`, `system`, `nginx`, `summary`, `alerts`), report list table fetched from `/api/aimr/reports/list/<category>`, and safe escaped viewer modal/pane (`textContent` / preformatted JSON/TXT; never raw `innerHTML` with untrusted report HTML).
- `recommendations.volt`:
  - Fetches `/api/aimr/reports/view/recommendations/latest/json` and displays human-only recommendations with priority, rationale, evidence report IDs, and manual steps (clearly badged "Human Review Only — No Auto-Execution").
- `settings.volt`:
  - Renders `{{ partial("layout_partials/base_form", ['fields': formGeneralSettings, 'id': 'frm_general_settings']) }}`.
  - Uses `{{ partial("layout_partials/base_apply_button", ['data_endpoint': '/api/aimr/service/reconfigure', 'data_service_widget': 'aimr']) }}`.
  - Loads/saves via `mapDataToFormUI('/api/aimr/settings/get')` and `saveFormToEndpoint('/api/aimr/settings/set')`.

## Rules & Edge Cases
- Never inject untrusted report text via `innerHTML` (use `.text()` / `textContent` in JS to avoid XSS).
- Follow OPNsense 26.7 Bootstrap 3/Volt conventions.

## Out of Scope
- Backend templates or `rc.d` scripts (Task 15).

## Verification Command
`python -c "from pathlib import Path; files=['index.volt','reports.volt','recommendations.volt','settings.volt']; assert all(Path('src/opnsense/mvc/app/views/OPNsense/Aimr/' + f).stat().st_size > 100 for f in files); print('VOLT VIEWS OK')"`
