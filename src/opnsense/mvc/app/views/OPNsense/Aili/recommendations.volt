<ul class="nav nav-tabs __mb">
    <li><a href="/ui/aili/index/reports">{{ lang._('Local Reports') }}</a></li>
    <li><a href="/ui/aili/index/events">{{ lang._('Security Events') }}</a></li>
    <li class="active"><a href="/ui/aili/index/recommendations">{{ lang._('Recommendations') }}</a></li>
</ul>
<div class="content-box __mb">
    <div class="content-box-main">
        <h3>
            {{ lang._('AI Monitoring and Reporting — Recommendations') }}
            <span class="label label-warning">{{ lang._('Human Review Only — auto_executed: false') }}</span>
        </h3>
        <p id="ailiRecMeta" class="text-muted">{{ lang._('Loading latest recommendations report...') }}</p>
        <hr/>
        <div id="ailiRecList"></div>
    </div>
</div>
<script>
$(document).ready(function() {
    function setStatus(recId, status) {
        ajaxCall('/api/aili/reports/recStatus/' + encodeURIComponent(recId) + '/' + encodeURIComponent(status), {}, loadRecs);
    }

    function loadRecs() {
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
                var $head = $('<div class="panel-heading">').text(
                    '[' + (rec.priority || 'p3').toUpperCase() + '] ' + (rec.suggested_action || rec.title || '') +
                    '  (status: ' + (rec.status || 'new') + ')'
                );
                var $body = $('<div class="panel-body">');
                $body.append($('<p>').text(rec.rationale || rec.finding || ''));
                if (rec.expected_benefit) {
                    $body.append($('<p>').text('Expected benefit: ' + rec.expected_benefit));
                }
                if (rec.risk_and_side_effects) {
                    $body.append($('<p>').text('Risk / side effects: ' + rec.risk_and_side_effects));
                }
                if (rec.validation) {
                    $body.append($('<p>').text('Validation: ' + rec.validation));
                }
                var ev = (rec.evidence && rec.evidence.report_ids) ? rec.evidence.report_ids : (rec.evidence_report_ids || []);
                if (ev.length) {
                    $body.append($('<p>').text('Evidence reports: ' + ev.join(', ')));
                }
                if (rec.manual_steps && rec.manual_steps.length) {
                    var $ul = $('<ul>');
                    rec.manual_steps.forEach(function(step) { $ul.append($('<li>').text(step)); });
                    $body.append($ul);
                }
                if (rec.recommendation_id) {
                    var $btns = $('<div class="btn-group btn-group-xs">');
                    [['Acknowledge', 'acknowledged'], ['Mark Resolved', 'resolved'], ['Reopen', 'recurring']].forEach(function(pair) {
                        var $b = $('<button class="btn btn-default" type="button">').text(pair[0]);
                        $b.click(function() { setStatus(rec.recommendation_id, pair[1]); });
                        $btns.append($b);
                    });
                    $body.append($btns);
                }
                $panel.append($head).append($body);
                $list.append($panel);
            });
        });
    }
    loadRecs();
});
</script>
