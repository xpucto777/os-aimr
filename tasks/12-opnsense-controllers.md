# Task 12: OPNsense 26.7 MVC UI & Service/Settings Controllers

## Objective
Create the OPNsense 26.7 MVC `IndexController`, `Api\SettingsController`, and `Api\ServiceController` following verified Monit/26.7 base classes.

## Exact Files
1. `src/opnsense/mvc/app/controllers/OPNsense/Aili/IndexController.php`
2. `src/opnsense/mvc/app/controllers/OPNsense/Aili/Api/SettingsController.php`
3. `src/opnsense/mvc/app/controllers/OPNsense/Aili/Api/ServiceController.php`

## Contracts
- `IndexController extends \OPNsense\Base\IndexController`:
  - `indexAction()` -> picks `OPNsense/Aili/index`
  - `reportsAction()` -> picks `OPNsense/Aili/reports`
  - `recommendationsAction()` -> picks `OPNsense/Aili/recommendations`
  - `settingsAction()` -> assigns `$this->view->formGeneralSettings = $this->getForm("general");` and picks `OPNsense/Aili/settings`
- `Api\SettingsController extends \OPNsense\Base\ApiMutableModelControllerBase`:
  - `$internalModelName = 'aili';`
  - `$internalModelClass = 'OPNsense\Aili\Aili';`
  - `$internalSaveRequiresAdmin = true;`
- `Api\ServiceController extends \OPNsense\Base\ApiMutableServiceControllerBase`:
  - `$internalServiceClass = '\OPNsense\Aili\Aili';`
  - `$internalServiceEnabled = 'general.enabled';`
  - `$internalServiceTemplate = 'OPNsense/Aili';`
  - `$internalServiceName = 'aili';`
  - Extra action `runOnceAction()` (POST) calling `configdRun('aili run-once')`.
  - Extra action `healthAction()` (GET) calling `configdRun('aili health')`.

## Rules & Edge Cases
- PHP 8.5 compatible syntax; no deprecated dynamic properties.
- Never parse `/conf/config.xml` manually or execute shell commands in PHP.

## Out of Scope
- `Api\ReportsController.php` and `forms/general.xml` (Task 13).

## Verification Command
`python -c "from pathlib import Path; [assert_ok for p in ['src/opnsense/mvc/app/controllers/OPNsense/Aili/IndexController.php','src/opnsense/mvc/app/controllers/OPNsense/Aili/Api/SettingsController.php','src/opnsense/mvc/app/controllers/OPNsense/Aili/Api/ServiceController.php'] for assert_ok in [Path(p).exists() and '<?php' in Path(p).read_text()]]; print('CTRL FILES OK')"`
