<div class="content-box __mb">
    <div class="content-box-main">
        <h3>
            {{ lang._('AI Log Intelligence — Recommendations') }}
            <span class="label label-warning">{{ lang._('Human Review Only — No Auto-Execution') }}</span>
        </h3>
        <p id="ailiRecMeta" class="text-muted">{{ lang._('Loading latest recommendations report...') }}</p>
        <hr/>
        <div id="ailiRecList"></div>
    </div>
</div>
<script>
$(document).ready(function() {
    ajaxGet('/api/aili/reports/view/recommendations/latest/json', {}, function(data) {
        var meta = (data && data.summary) ? data.summary : 'No recommendation report generated yet.';
        $('#ailiRecMeta').text(meta);
        var $list = $('#ailiRecList').empty();
        var recs = (data && data.recommendations) ? data.recommendations : [];
        if (!recs.length) {
            $list.append($('<p class="text-muted">').text('No recurring issues requiring manual action.'));
            return;
        }
        recs.forEach(function(rec) {
            var $panel = $('<div class="panel panel-default">');
            var $head = $('<div class="panel-heading">').text('[' + (rec.priority || 'medium').toUpperCase() + '] ' + (rec.title || ''));
            var $body = $('<div class="panel-body">');
            $body.append($('<p>').text(rec.rationale || ''));
            if (rec.evidence_report_ids && rec.evidence_report_ids.length) {
                $body.append($('<p>').text('Evidence reports: ' + rec.evidence_report_ids.join(', ')));
            }
            if (rec.manual_steps && rec.manual_steps.length) {
                var $ul = $('<ul>');
                rec.manual_steps.forEach(function(step) {
                    $ul.append($('<li>').text(step));
                });
                $body.append($ul);
            }
            $panel.append($head).append($body);
            $list.append($panel);
        });
    });
});
</script>
