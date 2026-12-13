<?php

namespace OPNsense\Aili\Api;

use OPNsense\Base\ApiMutableModelControllerBase;

/**
 * Settings API controller with secret masking on GET and sentinel preservation on SET.
 */
class SettingsController extends ApiMutableModelControllerBase
{
    protected static $internalModelName = 'aili';
    protected static $internalModelClass = 'OPNsense\Aili\Aili';
    protected static $internalSaveRequiresAdmin = true;

    private const MASK_SENTINEL = '********';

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
            if (isset($data['aili'][$sec][$key]) && (string)$data['aili'][$sec][$key] !== '') {
                $data['aili'][$sec][$key] = self::MASK_SENTINEL;
            }
        }
        return $data;
    }

    public function setAction(): array
    {
        if ($this->request->isPost() && $this->request->hasPost('aili')) {
            $post = $this->request->getPost('aili');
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
                $_POST['aili'] = $post;
            }
        }
        return parent::setAction();
    }
}
