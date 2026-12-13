<?php

/**
 * Register OPNsense AI Log Intelligence service.
 * @return array
 */
function aili_services(): array
{
    global $config;
    $services = [];

    if (
        isset($config['OPNsense']['Aili']['general']['enabled']) &&
        $config['OPNsense']['Aili']['general']['enabled'] == 1
    ) {
        $services[] = [
            'description' => gettext('AI Log Intelligence (Read-Only)'),
            'configd' => [
                'restart' => ['aili restart'],
                'start' => ['aili start'],
                'stop' => ['aili stop'],
            ],
            'name' => 'aili',
        ];
    }

    return $services;
}

/**
 * Register XMLRPC config sync section.
 * @return array
 */
function aili_xmlrpc_sync(): array
{
    return [
        [
            'description' => gettext('AI Log Intelligence'),
            'section' => 'OPNsense.Aili',
            'id' => 'aili',
            'services' => ['aili'],
        ],
    ];
}

/**
 * Register syslog facility placeholder.
 * @return array
 */
function aili_syslog(): array
{
    return [
        'aili' => ['facility' => ['aili']],
    ];
}
