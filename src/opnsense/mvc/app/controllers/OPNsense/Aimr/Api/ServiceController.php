<?php

namespace OPNsense\Aimr\Api;

use OPNsense\Base\ApiMutableServiceControllerBase;
use OPNsense\Core\Backend;

/**
 * Service lifecycle & connectivity test API controller.
 */
class ServiceController extends ApiMutableServiceControllerBase
{
    protected static $internalServiceClass = '\OPNsense\Aimr\Aimr';
    protected static $internalServiceEnabled = 'general.enabled';
    protected static $internalServiceTemplate = 'OPNsense/Aimr';
    protected static $internalServiceName = 'aimr';

    private function runJsonAction(string $cmd): array
    {
        $backend = new Backend();
        $raw = trim((string)$backend->configdRun($cmd));
        $decoded = json_decode($raw, true);
        return is_array($decoded) ? $decoded : ['status' => 'error', 'raw' => $raw];
    }

    public function runOnceAction(): array
    {
        if (!$this->request->isPost()) {
            return ['status' => 'error', 'message' => 'POST required'];
        }
        return $this->runJsonAction('aimr run-once');
    }

    public function healthAction(): array
    {
        return $this->runJsonAction('aimr health');
    }

    public function testLlmAction(string $profileId = 'primary'): array
    {
        if (!$this->request->isPost()) {
            return ['ok' => false, 'reason' => 'POST required'];
        }
        if (!preg_match('/^[A-Za-z0-9_-]{1,40}$/', $profileId)) {
            return ['ok' => false, 'reason' => 'invalid profile id'];
        }
        return $this->runJsonAction("aimr test-llm {$profileId}");
    }

    public function testEmailAction(): array
    {
        if (!$this->request->isPost()) {
            return ['sent' => false, 'detail' => 'POST required'];
        }
        return $this->runJsonAction('aimr test-email');
    }

    public function testWhatsappAction(): array
    {
        if (!$this->request->isPost()) {
            return ['sent' => false, 'detail' => 'POST required'];
        }
        return $this->runJsonAction('aimr test-whatsapp');
    }

    public function testTelegramAction(): array
    {
        if (!$this->request->isPost()) {
            return ['sent' => false, 'detail' => 'POST required'];
        }
        return $this->runJsonAction('aimr test-telegram');
    }

    public function testViberAction(): array
    {
        if (!$this->request->isPost()) {
            return ['sent' => false, 'detail' => 'POST required'];
        }
        return $this->runJsonAction('aimr test-viber');
    }
}
