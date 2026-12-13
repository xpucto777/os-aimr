<ul class="nav nav-tabs __mb">
    <li><a href="/ui/aili/index/reports">{{ lang._('Local Reports') }}</a></li>
    <li class="active"><a href="/ui/aili/index/events">{{ lang._('Security Events') }}</a></li>
    <li><a href="/ui/aili/index/recommendations">{{ lang._('Recommendations') }}</a></li>
</ul>
<div class="content-box __mb">
    <div class="content-box-main">
        <h3>{{ lang._('AI Monitoring and Reporting — Security Events & Delivery History') }}</h3>
        <hr/>
        <h4>{{ lang._('Deterministic & Hybrid Alerts') }}</h4>
        <table class="table table-condensed table-striped">
            <thead>
                <tr><th>Rule</th><th>Severity</th><th>Status</th><th>Escalation</th><th>Count</th><th>Description</th></tr>
            </thead>
            <tbody id="ailiAlertsBody"></tbody>
        </table>
        <hr/>
        <h4>{{ lang._('Notification Delivery Log') }}</h4>
        <table class="table table-condensed table-striped">
            <thead>
                <tr><th>Timestamp</th><th>Event</th><th>Channel</th><th>Status</th><th>Detail</th></tr>
            </thead>
            <tbody id="ailiNotifBody"></tbody>
        </table>
    </div>
</div>
<script>
$(document).ready(function() {
    ajaxGet('/api/aili/reports/events', {}, function(data) {
        var $ab = $('#ailiAlertsBody').empty();
        (data.alerts || []).forEach(function(a) {
            var $tr = $('<tr>');
            $tr.append($('<td>').text(a.rule_id || ''));
            $tr.append($('<td>').text(a.severity || ''));
            $tr.append($('<td>').text(a.status || ''));
            $tr.append($('<td>').text(String(a.escalation_level || 1)));
            $tr.append($('<td>').text(String(a.count || 1)));
            $tr.append($('<td>').text(a.description || ''));
            $ab.append($tr);
        });
        var $nb = $('#ailiNotifBody').empty();
        (data.notifications || []).forEach(function(n) {
            var $tr = $('<tr>');
            $tr.append($('<td>').text(n.timestamp || ''));
            $tr.append($('<td>').text(n.event_type || ''));
            $tr.append($('<td>').text(n.channel || ''));
            $tr.append($('<td>').text(n.status || ''));
            $tr.append($('<td>').text(n.detail || ''));
            $nb.append($tr);
        });
    });
});
</script>
