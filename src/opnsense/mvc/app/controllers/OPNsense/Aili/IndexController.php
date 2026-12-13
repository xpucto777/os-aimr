<?php

namespace OPNsense\Aili;

/**
 * Class IndexController
 * @package OPNsense\Aili
 */
class IndexController extends \OPNsense\Base\IndexController
{
    public function indexAction(): void
    {
        $this->view->pick('OPNsense/Aili/index');
    }

    public function reportsAction(): void
    {
        $this->view->pick('OPNsense/Aili/reports');
    }

    public function eventsAction(): void
    {
        $this->view->pick('OPNsense/Aili/events');
    }

    public function recommendationsAction(): void
    {
        $this->view->pick('OPNsense/Aili/recommendations');
    }

    public function settingsAction(): void
    {
        $this->view->formGeneralSettings = $this->getForm('general');
        $this->view->formSourcesSettings = $this->getForm('sources');
        $this->view->formSchedulesSettings = $this->getForm('schedules');
        $this->view->formLlmSettings = $this->getForm('llm');
        $this->view->formNotificationsSettings = $this->getForm('notifications');
        $this->view->pick('OPNsense/Aili/settings');
    }
}
