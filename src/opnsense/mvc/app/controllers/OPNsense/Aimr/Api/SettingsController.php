<?php

namespace OPNsense\Aimr\Api;

use OPNsense\Base\ApiMutableModelControllerBase;
use OPNsense\Core\Backend;

/**
 * Settings API controller with secret masking, prompt defaults, and prompt length validation.
 */
class SettingsController extends ApiMutableModelControllerBase
{
    protected static $internalModelName = 'aimr';
    protected static $internalModelClass = 'OPNsense\Aimr\Aimr';
    protected static $internalSaveRequiresAdmin = true;

    private const MASK_SENTINEL = '********';
    private const MAX_PROMPT_CHARS = 8000;
    private const PROMPT_KEYS = [
        'environment_context',
        'system_prompt',
        'security_prompt',
        'nginx_prompt',
        'summary_prompt',
        'recommendation_prompt',
        'critical_alert_prompt',
    ];

    public function getAction(): array
    {
        $data = parent::getAction();
        foreach ([
            ['llm', 'api_key'],
            ['email', 'password'],
            ['whatsapp', 'access_token'],
            ['telegram', 'bot_token'],
            ['viber', 'auth_token'],
        ] as [$sec, $key]) {
            if (isset($data['aimr'][$sec][$key]) && (string)$data['aimr'][$sec][$key] !== '') {
                $data['aimr'][$sec][$key] = self::MASK_SENTINEL;
            }
        }
        return $data;
    }

    public function setAction(): array
    {
        $changedPrompts = [];
        if ($this->request->isPost() && $this->request->hasPost('aimr')) {
            $post = $this->request->getPost('aimr');
            $mdl = $this->getModel();
            if (is_array($post)) {
                foreach ([
                    ['llm', 'api_key'],
                    ['email', 'password'],
                    ['whatsapp', 'access_token'],
                    ['telegram', 'bot_token'],
                    ['viber', 'auth_token'],
                ] as [$sec, $key]) {
                    if (isset($post[$sec][$key]) && $post[$sec][$key] === self::MASK_SENTINEL) {
                        $post[$sec][$key] = (string)$mdl->{$sec}->{$key};
                    }
                }
                if (isset($post['prompts']) && is_array($post['prompts'])) {
                    foreach (self::PROMPT_KEYS as $pk) {
                        if (isset($post['prompts'][$pk])) {
                            $val = (string)$post['prompts'][$pk];
                            if (strlen($val) > self::MAX_PROMPT_CHARS) {
                                return [
                                    'result' => 'failed',
                                    'validations' => ["aimr.prompts.{$pk}" => 'Prompt exceeds maximum 8000 characters.'],
                                ];
                            }
                            if ((string)$mdl->prompts->{$pk} !== $val) {
                                $changedPrompts[$pk] = strlen($val);
                            }
                        }
                    }
                }
                $_POST['aimr'] = $post;
            }
        }
        $result = parent::setAction();
        if (!empty($changedPrompts) && isset($result['result']) && $result['result'] === 'saved') {
            $backend = new Backend();
            $encoded = json_encode($changedPrompts);
            $backend->configdRun('aimr audit-prompts ' . escapeshellarg((string)$encoded));
        }
        return $result;
    }

    public function getPromptDefaultsAction(): array
    {
        $backend = new Backend();
        $raw = trim((string)$backend->configdRun('aimr prompt-defaults'));
        $decoded = json_decode($raw, true);
        return is_array($decoded) ? $decoded : ['defaults' => [], 'locked_preamble' => '', 'locked_contract' => ''];
    }

    public function previewPromptAction(string $profile = 'summary'): array
    {
        $allowed = ['system', 'security', 'nginx', 'summary', 'daily', 'weekly', 'recommendations', 'critical_alerts'];
        if (!in_array($profile, $allowed, true)) {
            $profile = 'summary';
        }
        $backend = new Backend();
        $raw = trim((string)$backend->configdRun("aimr preview-prompt {$profile}"));
        $decoded = json_decode($raw, true);
        return is_array($decoded) ? $decoded : ['profile' => $profile, 'prompt' => ''];
    }
}
