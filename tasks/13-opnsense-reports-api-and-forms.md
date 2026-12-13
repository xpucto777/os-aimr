# Task 13: OPNsense Reports API Controller & Settings Form XML

## Objective
Create `Api\ReportsController.php` (read-only API backed by `configd` actions) and `forms/general.xml` mapping to `Aimr.xml`.

## Exact Files
1. `src/opnsense/mvc/app/controllers/OPNsense/Aimr/Api/ReportsController.php`
2. `src/opnsense/mvc/app/controllers/OPNsense/Aimr/forms/general.xml`

## Contracts
- `Api\ReportsController extends \OPNsense\Base\ApiControllerBase`:
  - `ALLOWED_CATEGORIES = ['system', 'security', 'nginx', 'summary', 'recommendations', 'alerts']`
  - `statusAction()` (GET) -> runs `configdRun('aimr status')` and returns decoded JSON.
  - `listAction($category = 'summary', $limit = 50)` (GET) -> validates category allowlist & integer limit (`1..200`), runs `configdRun("aimr list-reports {$category} {$limit}")`.
  - `viewAction($category = 'summary', $reportId = 'latest', $format = 'json')` (GET) -> validates category allowlist, `reportId` regex `^[A-Za-z0-9_-]{1,80}$`, format in `['json', 'txt', 'html']`, runs `configdRun("aimr get-report {$category} {$reportId} {$format}")`.
- `forms/general.xml`:
  - Native OPNsense `<form>` with `<field>` entries binding to `aimr.general.*` and `aimr.schedules.*` (with clear help text explaining `offline` default, `lan_only` RFC1918 restriction, and zero auto-execution).

## Rules & Edge Cases
- Strict allowlist validation on every parameter passed to `configdRun` (zero command injection surface).
- PHP 8.5 compatible and valid XML.

## Out of Scope
- Volt templates (Task 14).

## Verification Command
`python -c "import xml.etree.ElementTree as ET; ET.parse('src/opnsense/mvc/app/controllers/OPNsense/Aimr/forms/general.xml'); print('FORM XML OK')"`
