<div class="content-box __mb">
    <div class="content-box-main">
        <div class="row">
            <div class="col-md-7">
                <h3>{{ lang._('AI Monitoring and Reporting — Dashboard') }}</h3>
                <p class="text-muted">
                    {{ lang._('Strictly read-only monitoring & reporting. Zero shell execution, zero firewall API access, zero LLM tool calling.') }}
                </p>
            </div>
            <div class="col-md-5 text-right">
                <button id="btnStart" class="btn btn-default btn-sm" type="button"><i class="fa fa-play"></i> Start</button>
                <button id="btnStop" class="btn btn-default btn-sm" type="button"><i class="fa fa-stop"></i> Stop</button>
                <button id="btnRestart" class="btn btn-default btn-sm" type="button"><i class="fa fa-refresh"></i> Restart</button>
                <button id="btnRunOnce" class="btn btn-primary btn-sm" type="button"><i class="fa fa-bolt"></i> Run Once</button>
            </div>
        </div>
        <hr/>
        <div class="row">
            <div class="col-md-3"><strong>Service:</strong> <span id="aimrRunning" class="label label-default">Unknown</span></div>
            <div class="col-md-2"><strong>Egress:</strong> <span id="aimrEgress" class="label label-info">-</span></div>
            <div class="col-md-3"><strong>LLM:</strong> <span id="aimrOllama" class="label label-default">-</span></div>
            <div class="col-md-2"><strong>Disk:</strong> <span id="aimrDisk">-</span></div>
            <div class="col-md-2"><strong>Last Tick:</strong> <span id="aimrLastTick">-</span></div>
        </div>
        <hr/>
        <div class="row">
            <div class="col-md-6">
                <h4>{{ lang._('Active Log Sources') }}</h4>
                <p id="aimrActiveSources" class="text-muted">-</p>
            </div>
            <div class="col-md-6">
                <h4>{{ lang._('Collection Gaps') }}</h4>
                <p id="aimrGaps" class="text-muted">None</p>
            </div>
        </div>
        <hr/>
        <h4>{{ lang._('Scheduled Tasks') }}</h4>
        <table class="table table-condensed table-striped">
            <thead>
                <tr>
                    <th>Task</th><th>Interval (s)</th><th>Policy</th><th>Runs</th><th>Skipped</th><th>Errors</th>
                </tr>
            </thead>
            <tbody id="aimrTasksBody"></tbody>
        </table>
    </div>
</div>
<script>
$(document).ready(function() {
    function loadStatus() {
        ajaxGet('/api/aimr/reports/status', {}, function(data) {
            var running = !!data.running;
            $('#aimrRunning').text(running ? 'Running' : 'Stopped')
                .removeClass('label-default label-success label-warning')
                .addClass(running ? 'label-success' : 'label-warning');
            $('#aimrEgress').text(data.egress_mode || 'offline');
            $('#aimrOllama').text(data.llm_status || data.ollama_status || 'disabled');
            $('#aimrLastTick').text((data.last_tick || '-').slice(0, 19));
            var disk = data.disk_usage || {};
            $('#aimrDisk').text((disk.total_mb !== undefined ? disk.total_mb : 0) + ' MB');
            var active = data.active_sources || [];
            $('#aimrActiveSources').text(active.length ? active.join(', ') : 'None yet');
            var gaps = data.collection_gaps || [];
            $('#aimrGaps').text(gaps.length ? gaps.map(function(g) { return g.source + ' (' + g.status + ')'; }).join(', ') : 'None');

            var $tbody = $('#aimrTasksBody').empty();
            var sched = data.scheduler || {};
            Object.keys(sched).sort().forEach(function(name) {
                var st = sched[name];
                var $tr = $('<tr>');
                $tr.append($('<td>').text(name));
                $tr.append($('<td>').text(String(st.interval_seconds || '-')));
                $tr.append($('<td>').text(st.overlap_policy || '-'));
                $tr.append($('<td>').text(String(st.run_count || 0)));
                $tr.append($('<td>').text(String(st.skipped_count || 0)));
                $tr.append($('<td>').text(String(st.error_count || 0)));
                $tbody.append($tr);
            });
        });
    }

    $('#btnStart').click(function() { ajaxCall('/api/aimr/service/start', {}, loadStatus); });
    $('#btnStop').click(function() { ajaxCall('/api/aimr/service/stop', {}, loadStatus); });
    $('#btnRestart').click(function() { ajaxCall('/api/aimr/service/restart', {}, loadStatus); });
    $('#btnRunOnce').click(function() {
        var $btn = $(this).prop('disabled', true);
        ajaxCall('/api/aimr/service/runOnce', {}, function() {
            $btn.prop('disabled', false);
            loadStatus();
        });
    });

    loadStatus();
});
</script>
