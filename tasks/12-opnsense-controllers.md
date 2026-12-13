# Task 12: OPNsense 26.7 MVC UI & Service/Settings Controllers

## Objective
Create the OPNsense 26.7 MVC `IndexController`, `Api\SettingsController`, and `Api\ServiceController` following verified Monit/26.7 base classes.

## Exact Files
1. `src/opnsense/mvc/app/controllers/OPNsense/Aimr/IndexController.php`
2. `src/opnsense/mvc/app/controllers/OPNsense/Aimr/Api/SettingsController.php`
3. `src/opnsense/mvc/app/controllers/OPNsense/Aimr/Api/ServiceController.php`

## Contracts
- `IndexController extends \OPNsense\Base\IndexController`:
  - `indexAction()` -> picks `OPNsense/Aimr/index`
  - `reportsAction()` -> picks `OPNsense/Aimr/reports`
  - `recommendationsAction()` -> picks `OPNsense/Aimr/recommendations`
  - `settingsAction()` -> assigns `$this->view->formGeneralSettings = $this->getForm("general");` and picks `OPNsense/Aimr/settings`
- `Api\SettingsController extends \OPNsense\Base\ApiMutableModelControllerBase`:
  - `$internalModelName = 'aimr';`
  - `$internalModelClass = 'OPNsense\Aimr\Aimr';`
  - `$internalSaveRequiresAdmin = true;`
- `Api\ServiceController extends \OPNsense\Base\ApiMutableServiceControllerBase`:
  - `$internalServiceClass = '\OPNsense\Aimr\Aimr';`
  - `$internalServiceEnabled = 'general.enabled';`
  - `$internalServiceTemplate = 'OPNsense/Aimr';`
  - `$internalServiceName = 'aimr';`
  - Extra action `runOnceAction()` (POST) calling `configdRun('aimr run-once')`.
  - Extra action `healthAction()` (GET) calling `configdRun('aimr health')`.

## Rules & Edge Cases
- PHP 8.5 compatible syntax; no deprecated dynamic properties.
- Never parse `/conf/config.xml` manually or execute shell commands in PHP.

## Out of Scope
- `Api\ReportsController.php` and `forms/general.xml` (Task 13).

## Verification Command
`python -c "from pathlib import Path; [assert_ok for p in ['src/opnsense/mvc/app/controllers/OPNsense/Aimr/IndexController.php','src/opnsense/mvc/app/controllers/OPNsense/Aimr/Api/SettingsController.php','src/opnsense/mvc/app/controllers/OPNsense/Aimr/Api/ServiceController.php'] for assert_ok in [Path(p).exists() and '<?php' in Path(p).read_text()]]; print('CTRL FILES OK')"`
