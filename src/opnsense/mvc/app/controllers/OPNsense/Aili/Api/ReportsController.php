<?php

namespace OPNsense\Aili\Api;

use OPNsense\Base\ApiControllerBase;
use OPNsense\Core\Backend;

/**
 * Read-only API controller for AILI reports and daemon status.
 */
class ReportsController extends ApiControllerBase
{
    private const ALLOWED_CATEGORIES = [
        'system',
        'security',
        'nginx',
        'summary',
        'recommendations',
        'alerts',
    ];

    private const ALLOWED_FORMATS = ['json', 'txt', 'html'];

    public function statusAction(): array
    {
        $backend = new Backend();
        $raw = trim((string)$backend->configdRun('aili status'));
        $decoded = json_decode($raw, true);
        return is_array($decoded) ? $decoded : ['running' => false, 'raw' => $raw];
    }

    public function listAction(string $category = 'summary', int $limit = 50): array
    {
        if (!in_array($category, self::ALLOWED_CATEGORIES, true)) {
            return ['error' => 'invalid category', 'reports' => []];
        }
        $safeLimit = max(1, min(200, $limit));
        $backend = new Backend();
        $raw = trim((string)$backend->configdRun("aili list-reports {$category} {$safeLimit}"));
        $decoded = json_decode($raw, true);
        return is_array($decoded) ? $decoded : ['category' => $category, 'reports' => []];
    }

    public function viewAction(string $category = 'summary', string $reportId = 'latest', string $format = 'json'): array
    {
        if (!in_array($category, self::ALLOWED_CATEGORIES, true)) {
            return ['error' => 'invalid category'];
        }
        if (!in_array($format, self::ALLOWED_FORMATS, true)) {
            return ['error' => 'invalid format'];
        }
        if ($reportId !== 'latest' && !preg_match('/^[A-Za-z0-9_-]{1,80}$/', $reportId)) {
            return ['error' => 'invalid report id'];
        }

        $backend = new Backend();
        $raw = (string)$backend->configdRun("aili get-report {$category} {$reportId} {$format}");
        if ($format === 'json') {
            $decoded = json_decode(trim($raw), true);
            if (is_array($decoded)) {
                return $decoded;
            }
        }
        return ['category' => $category, 'report_id' => $reportId, 'format' => $format, 'content' => $raw];
    }
}
