<?php

namespace OPNsense\Aili\Api;

use OPNsense\Base\ApiControllerBase;
use OPNsense\Core\Backend;

/**
 * Read-only API controller for AILI reports, events, audit trail, and recommendation review status.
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
    private const ALLOWED_REC_STATUSES = ['new', 'recurring', 'acknowledged', 'resolved', 'no_longer_observed'];

    public function statusAction(): array
    {
        $backend = new Backend();
        $raw = trim((string)$backend->configdRun('aili status'));
        $decoded = json_decode($raw, true);
        return is_array($decoded) ? $decoded : ['running' => false, 'raw' => $raw];
    }

    public function diskUsageAction(): array
    {
        $backend = new Backend();
        $raw = trim((string)$backend->configdRun('aili disk-usage'));
        $decoded = json_decode($raw, true);
        return is_array($decoded) ? $decoded : ['total_bytes' => 0, 'total_mb' => 0];
    }

    public function eventsAction(): array
    {
        $backend = new Backend();
        $raw = trim((string)$backend->configdRun('aili events'));
        $decoded = json_decode($raw, true);
        return is_array($decoded) ? $decoded : ['alerts' => [], 'notifications' => []];
    }

    public function auditAction(): array
    {
        $backend = new Backend();
        $raw = trim((string)$backend->configdRun('aili audit'));
        $decoded = json_decode($raw, true);
        return is_array($decoded) ? $decoded : ['entries' => []];
    }

    public function recStatusAction(string $recId = '', string $status = ''): array
    {
        if (!$this->request->isPost()) {
            return ['error' => 'POST required'];
        }
        if (!preg_match('/^rec_[A-Fa-f0-9]{8,32}$/', $recId)) {
            return ['error' => 'invalid recommendation id'];
        }
        if (!in_array($status, self::ALLOWED_REC_STATUSES, true)) {
            return ['error' => 'invalid status'];
        }
        $backend = new Backend();
        $raw = trim((string)$backend->configdRun("aili rec-status {$recId} {$status}"));
        $decoded = json_decode($raw, true);
        return is_array($decoded) ? $decoded : ['error' => $raw];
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
