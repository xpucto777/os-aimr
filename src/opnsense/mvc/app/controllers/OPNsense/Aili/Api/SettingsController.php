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
        if (isset($data['aili']['llm']['api_key']) && (string)$data['aili']['llm']['api_key'] !== '') {
            $data['aili']['llm']['api_key'] = self::MASK_SENTINEL;
        }
        if (isset($data['aili']['email']['password']) && (string)$data['aili']['email']['password'] !== '') {
            $data['aili']['email']['password'] = self::MASK_SENTINEL;
        }
        if (isset($data['aili']['whatsapp']['access_token']) && (string)$data['aili']['whatsapp']['access_token'] !== '') {
            $data['aili']['whatsapp']['access_token'] = self::MASK_SENTINEL;
        }
        return $data;
    }

    public function setAction(): array
    {
        if ($this->request->isPost() && $this->request->hasPost('aili')) {
            $post = $this->request->getPost('aili');
            $mdl = $this->getModel();
            if (is_array($post)) {
                if (isset($post['llm']['api_key']) && $post['llm']['api_key'] === self::MASK_SENTINEL) {
                    $post['llm']['api_key'] = (string)$mdl->llm->api_key;
                }
                if (isset($post['email']['password']) && $post['email']['password'] === self::MASK_SENTINEL) {
                    $post['email']['password'] = (string)$mdl->email->password;
                }
                if (isset($post['whatsapp']['access_token']) && $post['whatsapp']['access_token'] === self::MASK_SENTINEL) {
                    $post['whatsapp']['access_token'] = (string)$mdl->whatsapp->access_token;
                }
                $_POST['aili'] = $post;
            }
        }
        return parent::setAction();
    }
}
