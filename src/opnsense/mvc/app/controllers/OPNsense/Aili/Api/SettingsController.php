<?php

namespace OPNsense\Aili\Api;

use OPNsense\Base\ApiMutableModelControllerBase;

/**
 * Class SettingsController
 * @package OPNsense\Aili\Api
 */
class SettingsController extends ApiMutableModelControllerBase
{
    protected static $internalModelName = 'aili';
    protected static $internalModelClass = 'OPNsense\Aili\Aili';
    protected static $internalSaveRequiresAdmin = true;
}
