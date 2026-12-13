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
        <div class="row">
            <div class="col-md-12">
                <button id="btnTestLlm" class="btn btn-primary" type="button">
                    <i id="spinTestLlm" class="fa fa-plug"></i> {{ lang._('Test LLM Connection') }}
                </button>
                <span class="text-muted" style="margin-left:10px;">
                    <i class="fa fa-info-circle"></i>
                    {{ lang._('Tests use the currently applied configuration. Click Apply after making edits before testing.') }}
                </span>
                <div id="testLlmAlert" class="alert" role="alert" style="display:none;margin-top:12px;"></div>
            </div>
        </div>
    </div>
    <div id="tab-notifications" class="tab-pane fade content-box-main">
        {{ partial("layout_partials/base_form", ['fields': formNotificationsSettings, 'id': 'frm_notifications_settings']) }}
        <hr/>
        <p class="text-muted">
            <i class="fa fa-info-circle"></i>
            {{ lang._('Notification tests use the currently applied configuration and enforce egress_guard.py. Click Apply after editing settings before running a test. Passwords and access tokens are never displayed.') }}
        </p>
        <div class="row">
            <div class="col-md-6">
                <button id="btnTestEmail" class="btn btn-primary" type="button">
                    <i id="spinTestEmail" class="fa fa-envelope"></i> {{ lang._('Send Test Email') }}
                </button>
                <div id="testEmailAlert" class="alert" role="alert" style="display:none;margin-top:12px;"></div>
            </div>
            <div class="col-md-6">
                <button id="btnTestWhatsapp" class="btn btn-primary" type="button">
                    <i id="spinTestWhatsapp" class="fa fa-comment"></i> {{ lang._('Send Test WhatsApp') }}
                </button>
                <div id="testWhatsappAlert" class="alert" role="alert" style="display:none;margin-top:12px;"></div>
            </div>
        </div>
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

    function showResult($el, ok, text) {
        $el.removeClass('alert-success alert-danger alert-warning')
           .addClass(ok ? 'alert-success' : 'alert-danger')
           .text(text)
           .show();
    }

    function setSpin($icon, baseClass, spinning) {
        $icon.removeClass(baseClass + ' fa-spinner fa-spin')
             .addClass(spinning ? 'fa-spinner fa-spin' : baseClass);
    }

    $('#btnTestLlm').click(function() {
        var $btn = $(this).prop('disabled', true);
        var $icon = $('#spinTestLlm');
        var $alert = $('#testLlmAlert').hide();
        setSpin($icon, 'fa-plug', true);
        ajaxCall('/api/aili/service/testLlm/primary', {}, function(res) {
            setSpin($icon, 'fa-plug', false);
            $btn.prop('disabled', false);
            if (res && res.ok) {
                showResult($alert, true, 'Connected to ' + (res.provider || 'LLM') + ' (' + (res.model || '') + ') in ' + (res.latency_ms || 0) + ' ms [HTTP ' + (res.http_status || 200) + '].');
            } else {
                var detail = (res && (res.reason || res.egress || res.raw)) ? (res.reason || res.egress || res.raw) : 'Connection failed.';
                var egressNote = (res && res.egress) ? ' [egress: ' + res.egress + ']' : '';
                showResult($alert, false, 'LLM test failed: ' + detail + egressNote);
            }
        });
    });

    $('#btnTestEmail').click(function() {
        var $btn = $(this).prop('disabled', true);
        var $icon = $('#spinTestEmail');
        var $alert = $('#testEmailAlert').hide();
        setSpin($icon, 'fa-envelope', true);
        ajaxCall('/api/aili/service/testEmail', {}, function(res) {
            setSpin($icon, 'fa-envelope', false);
            $btn.prop('disabled', false);
            var status = (res && res.status) ? res.status : 'error';
            var detail = (res && (res.detail || res.raw)) ? (res.detail || res.raw) : 'No response.';
            showResult($alert, !!(res && res.sent), 'Email [' + status + ']: ' + detail);
        });
    });

    $('#btnTestWhatsapp').click(function() {
        var $btn = $(this).prop('disabled', true);
        var $icon = $('#spinTestWhatsapp');
        var $alert = $('#testWhatsappAlert').hide();
        setSpin($icon, 'fa-comment', true);
        ajaxCall('/api/aili/service/testWhatsapp', {}, function(res) {
            setSpin($icon, 'fa-comment', false);
            $btn.prop('disabled', false);
            var status = (res && res.status) ? res.status : 'error';
            var detail = (res && (res.detail || res.raw)) ? (res.detail || res.raw) : 'No response.';
            showResult($alert, !!(res && res.sent), 'WhatsApp [' + status + ']: ' + detail);
        });
    });

    $('a[href="#tab-audit"]').on('shown.bs.tab', function() {
        ajaxGet('/api/aili/reports/audit', {}, function(res) {
            $('#ailiAuditViewer').text(JSON.stringify(res.entries || [], null, 2));
        });
    });
});
</script>
