<div class="content-box __mb">
    <div class="content-box-main">
        <div class="row">
            <div class="col-md-6">
                <h3>{{ lang._('AI Log Intelligence — Reports') }}</h3>
            </div>
            <div class="col-md-6 text-right">
                <select id="ailiCategory" class="form-control" style="display:inline-block;width:auto;">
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
                    <th>{{ lang._('Report ID') }}</th>
                    <th>{{ lang._('Generated At') }}</th>
                    <th>{{ lang._('Severity') }}</th>
                    <th>{{ lang._('Mode') }}</th>
                    <th>{{ lang._('Summary') }}</th>
                    <th>{{ lang._('Action') }}</th>
                </tr>
            </thead>
            <tbody id="ailiReportsBody"></tbody>
        </table>
        <hr/>
        <h4>{{ lang._('Report Viewer (Escaped Read-Only Text)') }}</h4>
        <pre id="ailiReportViewer" style="max-height:420px;overflow:auto;">Select a report above to inspect its contents.</pre>
    </div>
</div>
<script>
$(document).ready(function() {
    function loadReports() {
        var cat = $('#ailiCategory').val();
        ajaxGet('/api/aili/reports/list/' + encodeURIComponent(cat) + '/50', {}, function(data) {
            var $tbody = $('#ailiReportsBody').empty();
            var items = (data && data.reports) ? data.reports : [];
            items.forEach(function(item) {
                var $tr = $('<tr>');
                $tr.append($('<td>').text(item.report_id || ''));
                $tr.append($('<td>').text(item.generated_at || ''));
                $tr.append($('<td>').text(item.severity || 'info'));
                $tr.append($('<td>').text(item.analysis_mode || 'deterministic'));
                $tr.append($('<td>').text(item.summary || ''));
                var $btn = $('<button class="btn btn-xs btn-primary" type="button">').text('View');
                $btn.click(function() {
                    ajaxGet('/api/aili/reports/view/' + encodeURIComponent(cat) + '/' + encodeURIComponent(item.report_id) + '/txt', {}, function(rep) {
                        $('#ailiReportViewer').text(rep.content || JSON.stringify(rep, null, 2));
                    });
                });
                $tr.append($('<td>').append($btn));
                $tbody.append($tr);
            });
        });
    }

    $('#ailiCategory').change(loadReports);
    $('#btnRefreshReports').click(loadReports);
    loadReports();
});
</script>
