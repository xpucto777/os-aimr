<ul class="nav nav-tabs" data-tabs="tabs" id="ailiSettingsTabs">
    <li class="active"><a data-toggle="tab" href="#tab-general">{{ lang._('General & Security') }}</a></li>
    <li><a data-toggle="tab" href="#tab-sources">{{ lang._('Log Sources') }}</a></li>
    <li><a data-toggle="tab" href="#tab-schedules">{{ lang._('Schedules') }}</a></li>
    <li><a data-toggle="tab" href="#tab-llm">{{ lang._('LLM Providers') }}</a></li>
    <li><a data-toggle="tab" href="#tab-notifications">{{ lang._('Notifications') }}</a></li>
    <li><a data-toggle="tab" href="#tab-audit">{{ lang._('Audit Trail') }}</a></li>
</ul>
<div class="tab-content content-box __mb">
    <div id="tab-general" class="tab-pane fade in active content-box-main">
        {{ partial("layout_partials/base_form", ['fields': formGeneralSettings, 'id': 'frm_general_settings']) }}
    </div>
    <div id="tab-sources" class="tab-pane fade content-box-main">
        {{ partial("layout_partials/base_form", ['fields': formSourcesSettings, 'id': 'frm_sources_settings']) }}
    </div>
    <div id="tab-schedules" class="tab-pane fade content-box-main">
        {{ partial("layout_partials/base_form", ['fields': formSchedulesSettings, 'id': 'frm_schedules_settings']) }}
    </div>
    <div id="tab-llm" class="tab-pane fade content-box-main">
        {{ partial("layout_partials/base_form", ['fields': formLlmSettings, 'id': 'frm_llm_settings']) }}
        <hr/>
        <button id="btnTestLlm" class="btn btn-info" type="button"><i class="fa fa-plug"></i> {{ lang._('Test LLM Connection') }}</button>
        <span id="testLlmResult" style="margin-left:10px;"></span>
    </div>
    <div id="tab-notifications" class="tab-pane fade content-box-main">
        {{ partial("layout_partials/base_form", ['fields': formNotificationsSettings, 'id': 'frm_notifications_settings']) }}
        <hr/>
        <button id="btnTestEmail" class="btn btn-info" type="button"><i class="fa fa-envelope"></i> {{ lang._('Send Test Email') }}</button>
        <button id="btnTestWhatsapp" class="btn btn-info" type="button" style="margin-left:6px;"><i class="fa fa-comment"></i> {{ lang._('Send Test WhatsApp') }}</button>
        <span id="testNotifResult" style="margin-left:10px;"></span>
    </div>
    <div id="tab-audit" class="tab-pane fade content-box-main">
        <pre id="ailiAuditViewer" style="max-height:420px;overflow:auto;">Loading audit trail...</pre>
    </div>
</div>
{{ partial("layout_partials/base_apply_button", [
    'data_endpoint': '/api/aili/service/reconfigure',
    'data_service_widget': 'aili'
]) }}
<script>
$(document).ready(function() {
    var forms = {
        'frm_general_settings': '/api/aili/settings/get',
        'frm_sources_settings': '/api/aili/settings/get',
        'frm_schedules_settings': '/api/aili/settings/get',
        'frm_llm_settings': '/api/aili/settings/get',
        'frm_notifications_settings': '/api/aili/settings/get'
    };
    mapDataToFormUI(forms).done(function() {
        formatTokenizersUI();
        $('.selectpicker').selectpicker('refresh');
    });

    function saveAllForms(onDone, onFail) {
        saveFormToEndpoint('/api/aili/settings/set', 'frm_general_settings', function() {
            saveFormToEndpoint('/api/aili/settings/set', 'frm_sources_settings', function() {
                saveFormToEndpoint('/api/aili/settings/set', 'frm_schedules_settings', function() {
                    saveFormToEndpoint('/api/aili/settings/set', 'frm_llm_settings', function() {
                        saveFormToEndpoint('/api/aili/settings/set', 'frm_notifications_settings', onDone, true, onFail);
                    }, true, onFail);
                }, true, onFail);
            }, true, onFail);
        }, true, onFail);
    }

    $('#reconfigureAct').SimpleActionButton({
        onPreAction: function() {
            var dfObj = new $.Deferred();
            saveAllForms(function() { dfObj.resolve(); }, function() { dfObj.reject(); });
            return dfObj;
        }
    });

    $('#btnTestLlm').click(function() {
        $('#testLlmResult').text('Testing...');
        ajaxCall('/api/aili/service/testLlm/primary', {}, function(res) {
            $('#testLlmResult').text(res.ok ? ('OK (' + res.latency_ms + ' ms)') : ('FAILED: ' + (res.reason || res.egress)));
        });
    });

    $('#btnTestEmail').click(function() {
        $('#testNotifResult').text('Sending test email...');
        ajaxCall('/api/aili/service/testEmail', {}, function(res) {
            $('#testNotifResult').text('Email: ' + (res.status || 'unknown') + ' — ' + (res.detail || ''));
        });
    });

    $('#btnTestWhatsapp').click(function() {
        $('#testNotifResult').text('Sending test WhatsApp...');
        ajaxCall('/api/aili/service/testWhatsapp', {}, function(res) {
            $('#testNotifResult').text('WhatsApp: ' + (res.status || 'unknown') + ' — ' + (res.detail || ''));
        });
    });

    $('a[href="#tab-audit"]').on('shown.bs.tab', function() {
        ajaxGet('/api/aili/reports/audit', {}, function(res) {
            $('#ailiAuditViewer').text(JSON.stringify(res.entries || [], null, 2));
        });
    });
});
</script>
