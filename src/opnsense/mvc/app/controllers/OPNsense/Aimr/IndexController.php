<?php

namespace OPNsense\Aimr;

/**
 * Class IndexController
 * @package OPNsense\Aimr
 */
class IndexController extends \OPNsense\Base\IndexController
{
    public function indexAction(): void
    {
        $this->view->pick('OPNsense/Aimr/index');
    }

    public function reportsAction(): void
    {
        $this->view->pick('OPNsense/Aimr/reports');
    }

    public function eventsAction(): void
    {
        $this->view->pick('OPNsense/Aimr/events');
    }

    public function recommendationsAction(): void
    {
        $this->view->pick('OPNsense/Aimr/recommendations');
    }

    public function settingsAction(): void
    {
        $this->view->formGeneralSettings = $this->getForm('general');
        $this->view->formSourcesSettings = $this->getForm('sources');
        $this->view->formSchedulesSettings = $this->getForm('schedules');
        $this->view->formLlmSettings = $this->getForm('llm');
        $this->view->formPromptsSettings = $this->getForm('prompts');
        $this->view->formEmailSettings = $this->getForm('email');
        $this->view->formWhatsappSettings = $this->getForm('whatsapp');
        $this->view->formTelegramSettings = $this->getForm('telegram');
        $this->view->formViberSettings = $this->getForm('viber');
        $this->view->pick('OPNsense/Aimr/settings');
    }
}
