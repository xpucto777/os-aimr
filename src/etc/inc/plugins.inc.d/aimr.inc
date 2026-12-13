<?php

/**
 * Register OPNsense AI Log Intelligence service.
 * @return array
 */
function aimr_services(): array
{
    global $config;
    $services = [];

    if (
        isset($config['OPNsense']['Aimr']['general']['enabled']) &&
        $config['OPNsense']['Aimr']['general']['enabled'] == 1
    ) {
        $services[] = [
            'description' => gettext('AI Log Intelligence (Read-Only)'),
            'configd' => [
                'restart' => ['aimr restart'],
                'start' => ['aimr start'],
                'stop' => ['aimr stop'],
            ],
            'name' => 'aimr',
        ];
    }

    return $services;
}

/**
 * Register XMLRPC config sync section.
 * @return array
 */
function aimr_xmlrpc_sync(): array
{
    return [
        [
            'description' => gettext('AI Log Intelligence'),
            'section' => 'OPNsense.Aimr',
            'id' => 'aimr',
            'services' => ['aimr'],
        ],
    ];
}

/**
 * Register syslog facility placeholder.
 * @return array
 */
function aimr_syslog(): array
{
    return [
        'aimr' => ['facility' => ['aimr']],
    ];
}
