<div class="content-box __mb">
    <div class="content-box-main">
        <div class="row">
            <div class="col-md-8">
                <h3>{{ lang._('AI Log Intelligence — Dashboard') }}</h3>
                <p class="text-muted">
                    {{ lang._('Strictly read-only monitoring & reporting. Zero shell execution, zero firewall API access, zero LLM tool calling.') }}
                </p>
            </div>
            <div class="col-md-4 text-right">
                <button id="btnRunOnce" class="btn btn-primary" type="button">
                    <i class="fa fa-play"></i> {{ lang._('Run Once Now') }}
                </button>
            </div>
        </div>
        <hr/>
        <div class="row">
            <div class="col-md-3">
                <strong>{{ lang._('Service Status') }}:</strong>
                <span id="ailiRunning" class="label label-default">Unknown</span>
            </div>
            <div class="col-md-3">
                <strong>{{ lang._('Egress Mode') }}:</strong>
                <span id="ailiEgress" class="label label-info">-</span>
            </div>
            <div class="col-md-3">
                <strong>{{ lang._('Ollama Status') }}:</strong>
                <span id="ailiOllama" class="label label-default">-</span>
            </div>
            <div class="col-md-3">
                <strong>{{ lang._('Last Tick') }}:</strong>
                <span id="ailiLastTick">-</span>
            </div>
        </div>
        <hr/>
        <h4>{{ lang._('Scheduled Tasks') }}</h4>
        <table class="table table-condensed table-striped">
            <thead>
                <tr>
                    <th>{{ lang._('Task') }}</th>
                    <th>{{ lang._('Interval (s)') }}</th>
                    <th>{{ lang._('Policy') }}</th>
                    <th>{{ lang._('Runs') }}</th>
                    <th>{{ lang._('Skipped') }}</th>
                    <th>{{ lang._('Errors') }}</th>
                </tr>
            </thead>
            <tbody id="ailiTasksBody"></tbody>
        </table>
    </div>
</div>
<script>
$(document).ready(function() {
    function loadStatus() {
        ajaxGet('/api/aili/reports/status', {}, function(data) {
            var running = !!data.running;
            $('#ailiRunning').text(running ? 'Running' : 'Stopped')
                .removeClass('label-default label-success label-warning')
                .addClass(running ? 'label-success' : 'label-warning');
            $('#ailiEgress').text(data.egress_mode || 'offline');
            $('#ailiOllama').text(data.ollama_status || 'disabled');
            $('#ailiLastTick').text(data.last_tick || '-');
            var $tbody = $('#ailiTasksBody').empty();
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

    $('#btnRunOnce').click(function() {
        var $btn = $(this).prop('disabled', true);
        ajaxCall('/api/aili/service/runOnce', {}, function() {
            $btn.prop('disabled', false);
            loadStatus();
        });
    });

    loadStatus();
});
</script>
