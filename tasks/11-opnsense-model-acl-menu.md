# Task 11: OPNsense 26.7 Model, ACL, and Menu XML

## Objective
Create the native OPNsense 26.7 MVC model (`Aili.xml` + `Aili.php`), `ACL.xml`, and `Menu.xml` placed under `Services -> AI Log Intelligence`.

## Exact Files
1. `src/opnsense/mvc/app/models/OPNsense/Aili/Aili.xml`
2. `src/opnsense/mvc/app/models/OPNsense/Aili/Aili.php`
3. `src/opnsense/mvc/app/models/OPNsense/Aili/ACL/ACL.xml`
4. `src/opnsense/mvc/app/models/OPNsense/Aili/Menu/Menu.xml`

## Contracts
- `Aili.xml` (`mount: //OPNsense/Aili`, `version: 1.0.0`):
  - `<general>`:
    - `enabled` (BooleanField, default `0`)
    - `egress_mode` (OptionField: `offline` [default], `lan_only`, `restricted_external`)
    - `allowed_endpoints` (TextField, comma-separated origins)
    - `ollama_url` (UrlField/TextField, optional)
    - `ollama_model` (TextField, default `qwen2.5:7b`)
    - `ollama_timeout` (IntegerField, default `30`, min `5`, max `300`)
    - `max_context_bytes` (IntegerField, default `32768`, min `4096`, max `262144`)
    - `retention_days` (IntegerField, default `30`, min `1`, max `365`)
    - `max_reports_per_category` (IntegerField, default `200`, min `10`, max `5000`)
    - `global_concurrency` (IntegerField, default `2`, min `1`, max `8`)
  - `<schedules>`:
    - Per-task interval + unit + overlap fields for `collect`, `security`, `system`, `summary`, `recommendations` (e.g., `collect_interval`, `collect_unit`, `collect_overlap`, ...).
- `Aili.php`:
  - `namespace OPNsense\Aili;`
  - `class Aili extends \OPNsense\Base\BaseModel {}`
- `ACL/ACL.xml`:
  - `<page-services-aili>` covering `ui/aili/*`, `api/aili/service/*`, `api/aili/settings/*`, `api/aili/reports/*`.
- `Menu/Menu.xml`:
  - Under `<Services><Aili VisibleName="AI Log Intelligence" cssClass="fa fa-shield fa-fw">`:
    - `Dashboard` (`url="/ui/aili/index/index"`)
    - `Reports` (`url="/ui/aili/index/reports"`)
    - `Recommendations` (`url="/ui/aili/index/recommendations"`)
    - `Settings` (`url="/ui/aili/index/settings"`)

## Rules & Edge Cases
- Valid well-formed XML matching OPNsense 26.7 `Monit` conventions.
- Default `egress_mode` MUST be `offline` and `enabled` default `0` (safe on install).

## Out of Scope
- Controllers, forms, views (Tasks 12–14).

## Verification Command
`python -c "import xml.etree.ElementTree as ET; [ET.parse(p) for p in ['src/opnsense/mvc/app/models/OPNsense/Aili/Aili.xml','src/opnsense/mvc/app/models/OPNsense/Aili/ACL/ACL.xml','src/opnsense/mvc/app/models/OPNsense/Aili/Menu/Menu.xml']]; print('XML OK')"`
