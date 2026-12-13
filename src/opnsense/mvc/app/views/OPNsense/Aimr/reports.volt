<ul class="nav nav-tabs __mb">
    <li class="active"><a href="/ui/aimr/index/reports">{{ lang._('Local Reports') }}</a></li>
    <li><a href="/ui/aimr/index/events">{{ lang._('Security Events') }}</a></li>
    <li><a href="/ui/aimr/index/recommendations">{{ lang._('Recommendations') }}</a></li>
</ul>
<div class="content-box __mb">
    <div class="content-box-main">
        <div class="row">
            <div class="col-md-5">
                <h3>{{ lang._('AI Monitoring and Reporting — Reports') }}</h3>
            </div>
            <div class="col-md-7 text-right">
                <select id="aimrCategory" class="form-control" style="display:inline-block;width:auto;height:34px;line-height:1.4;padding:4px 26px 4px 10px;vertical-align:middle;">
                    <option value="summary">Summary</option>
                    <option value="security">Security</option>
                    <option value="system">System</option>
                    <option value="nginx">Nginx</option>
                    <option value="alerts">Alerts</option>
                </select>
                <button id="btnRefreshReports" class="btn btn-default" type="button">
                    <i class="fa fa-refresh"></i> {{ lang._('Refresh') }}
                </button>
            </div>
        </div>
        <hr/>
        <table class="table table-condensed table-striped">
            <thead>
                <tr>
                    <th>Report ID</th><th>Created At</th><th>Severity</th><th>Mode</th><th>Summary</th><th>View</th>
                </tr>
            </thead>
            <tbody id="aimrReportsBody"></tbody>
        </table>
        <hr/>
        <h4>{{ lang._('Report Viewer (XSS-Safe Read-Only Text)') }}</h4>
        <pre id="aimrReportViewer" style="max-height:420px;overflow:auto;">Select a report above to inspect its contents.</pre>
    </div>
</div>
<script>
$(document).ready(function() {
    function loadReports() {
        var cat = $('#aimrCategory').val();
        ajaxGet('/api/aimr/reports/list/' + encodeURIComponent(cat) + '/50', {}, function(data) {
            var $tbody = $('#aimrReportsBody').empty();
            var items = (data && data.reports) ? data.reports : [];
            items.forEach(function(item) {
                var $tr = $('<tr>');
                $tr.append($('<td>').text(item.report_id || ''));
                $tr.append($('<td>').text(item.generated_at || ''));
                $tr.append($('<td>').text(item.severity || 'info'));
                $tr.append($('<td>').text(item.analysis_mode || 'deterministic'));
                $tr.append($('<td>').text(item.summary || ''));
                var $td = $('<td>');
                var $btnTxt = $('<button class="btn btn-xs btn-primary" type="button">').text('TXT');
                $btnTxt.click(function() {
                    ajaxGet('/api/aimr/reports/view/' + encodeURIComponent(cat) + '/' + encodeURIComponent(item.report_id) + '/txt', {}, function(rep) {
                        $('#aimrReportViewer').text(rep.content || JSON.stringify(rep, null, 2));
                    });
                });
                var $btnJson = $('<button class="btn btn-xs btn-default" type="button" style="margin-left:4px;">').text('JSON');
                $btnJson.click(function() {
                    ajaxGet('/api/aimr/reports/view/' + encodeURIComponent(cat) + '/' + encodeURIComponent(item.report_id) + '/json', {}, function(rep) {
                        $('#aimrReportViewer').text(JSON.stringify(rep, null, 2));
                    });
                });
                $td.append($btnTxt).append($btnJson);
                $tr.append($td);
                $tbody.append($tr);
            });
        });
    }
    $('#aimrCategory').change(loadReports);
    $('#btnRefreshReports').click(loadReports);
    loadReports();
});
</script>
