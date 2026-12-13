<?php

namespace OPNsense\Aili\Api;

use OPNsense\Base\ApiMutableServiceControllerBase;
use OPNsense\Core\Backend;

/**
 * Class ServiceController
 * @package OPNsense\Aili\Api
 */
class ServiceController extends ApiMutableServiceControllerBase
{
    protected static $internalServiceClass = '\OPNsense\Aili\Aili';
    protected static $internalServiceEnabled = 'general.enabled';
    protected static $internalServiceTemplate = 'OPNsense/Aili';
    protected static $internalServiceName = 'aili';

    public function runOnceAction(): array
    {
        if ($this->request->isPost()) {
            $backend = new Backend();
            $raw = trim((string)$backend->configdRun('aili run-once'));
            $decoded = json_decode($raw, true);
            if (is_array($decoded)) {
                return $decoded;
            }
            return ['status' => 'error', 'raw' => $raw];
        }
        return ['status' => 'error', 'message' => 'POST required'];
    }

    public function healthAction(): array
    {
        $backend = new Backend();
        $raw = trim((string)$backend->configdRun('aili health'));
        $decoded = json_decode($raw, true);
        if (is_array($decoded)) {
            return $decoded;
        }
        return ['status' => 'error', 'raw' => $raw];
    }
}
