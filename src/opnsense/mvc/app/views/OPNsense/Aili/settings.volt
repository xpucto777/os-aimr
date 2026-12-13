<style>
.aili-col-disabled {
    opacity: 0.45;
    background-color: #f5f5f5;
    color: #888;
}
.aili-setup-guide {
    margin-bottom: 16px;
}
</style>

<ul class="nav nav-tabs" data-tabs="tabs" id="ailiSettingsTabs">
    <li class="active"><a data-toggle="tab" href="#tab-general">{{ lang._('General & Security') }}</a></li>
    <li><a data-toggle="tab" href="#tab-sources">{{ lang._('Log Sources') }}</a></li>
    <li><a data-toggle="tab" href="#tab-schedules">{{ lang._('Schedules') }}</a></li>
    <li><a data-toggle="tab" href="#tab-llm">{{ lang._('LLM Providers') }}</a></li>
    <li><a data-toggle="tab" href="#tab-prompts">{{ lang._('AI Prompts') }}</a></li>
    <li><a data-toggle="tab" href="#tab-email">{{ lang._('Email') }}</a></li>
    <li><a data-toggle="tab" href="#tab-whatsapp">{{ lang._('WhatsApp') }}</a></li>
    <li><a data-toggle="tab" href="#tab-telegram">{{ lang._('Telegram') }}</a></li>
    <li><a data-toggle="tab" href="#tab-viber">{{ lang._('Viber') }}</a></li>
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
        <button id="btnTestLlm" class="btn btn-primary" type="button">
            <i id="spinTestLlm" class="fa fa-plug"></i> {{ lang._('Test LLM Connection') }}
        </button>
        <span class="text-muted" style="margin-left:10px;">
            <i class="fa fa-info-circle"></i>
            {{ lang._('Tests use the currently applied configuration. Click Apply after editing settings before testing.') }}
        </span>
        <div id="testLlmAlert" class="alert" role="alert" style="display:none;margin-top:12px;"></div>
    </div>

    <div id="tab-prompts" class="tab-pane fade content-box-main">
        <div class="panel panel-warning aili-setup-guide">
            <div class="panel-heading">
                <a data-toggle="collapse" href="#guideLockedGuardrails" style="color:inherit;text-decoration:none;">
                    <i class="fa fa-lock"></i> <strong>{{ lang._('Locked Security Guardrails & JSON Schema Contract (Read-Only — Always Enforced)') }}</strong>
                    <span class="pull-right"><i class="fa fa-chevron-down"></i></span>
                </a>
            </div>
            <div id="guideLockedGuardrails" class="panel-collapse collapse">
                <div class="panel-body">
                    <p class="text-muted">
                        {{ lang._('Every LLM call automatically prepends the Locked Security Preamble and appends the Locked JSON Output Contract below. Custom edits can NEVER remove or weaken these guardrails.') }}
                    </p>
                    <pre id="ailiLockedPreamble" style="white-space:pre-wrap;font-size:12px;">Loading...</pre>
                    <pre id="ailiLockedContract" style="white-space:pre-wrap;font-size:12px;">Loading...</pre>
                </div>
            </div>
        </div>

        {{ partial("layout_partials/base_form", ['fields': formPromptsSettings, 'id': 'frm_prompts_settings']) }}

        <hr/>
        <div class="row">
            <div class="col-md-6">
                <button id="btnResetAllPrompts" class="btn btn-warning" type="button">
                    <i class="fa fa-undo"></i> {{ lang._('Reset All Prompts to Defaults') }}
                </button>
                <span class="text-muted" style="margin-left:8px;">
                    {{ lang._('Click Apply after resetting to persist changes.') }}
                </span>
            </div>
            <div class="col-md-6 text-right">
                <select id="ailiPreviewProfile" class="form-control" style="display:inline-block;width:auto;">
                    <option value="system">System</option>
                    <option value="security">Security</option>
                    <option value="nginx">Nginx</option>
                    <option value="summary" selected="selected">Summary</option>
                    <option value="recommendations">Recommendations</option>
                    <option value="critical_alerts">Critical Alerts</option>
                </select>
                <button id="btnPreviewPrompt" class="btn btn-primary" type="button" style="margin-left:6px;">
                    <i class="fa fa-eye"></i> {{ lang._('Preview Full Prompt') }}
                </button>
            </div>
        </div>
        <pre id="ailiPromptPreviewBox" style="display:none;margin-top:12px;max-height:360px;overflow:auto;white-space:pre-wrap;"></pre>
    </div>

    <div id="tab-email" class="tab-pane fade content-box-main">
        <div class="panel panel-info aili-setup-guide">
            <div class="panel-heading">
                <a data-toggle="collapse" href="#guideEmail" style="color:inherit;text-decoration:none;">
                    <i class="fa fa-book"></i> <strong>{{ lang._('Setup Guide — Email (SMTP)') }}</strong>
                    <span class="pull-right"><i class="fa fa-chevron-down"></i></span>
                </a>
            </div>
            <div id="guideEmail" class="panel-collapse collapse">
                <div class="panel-body">
                    <ul>
                        <li><strong>Local Postfix:</strong> uses <code>127.0.0.1:25</code> (works even in <code>offline</code> mode when <em>Allow 127.0.0.1 Postfix in Offline Mode</em> is checked).</li>
                        <li><strong>External / LAN Relay SMTP:</strong> set <em>Egress Mode</em> to <code>lan_only</code> and add the relay <code>IP:port</code> to <em>Allowed Endpoints</em>.</li>
                        <li><strong>Authenticated External SMTP (Gmail / M365 / ISP):</strong> set <em>Egress Mode</em> to <code>restricted_external</code>, add <code>host:port</code> to <em>Allowed Endpoints</em>, use port <code>587</code> (STARTTLS) or <code>465</code> (SMTPS), and use an App Password where MFA is enabled.</li>
                    </ul>
                </div>
            </div>
        </div>
        {{ partial("layout_partials/base_form", ['fields': formEmailSettings, 'id': 'frm_email_settings']) }}
        <hr/>
        <button id="btnTestEmail" class="btn btn-primary" type="button">
            <i id="spinTestEmail" class="fa fa-envelope"></i> {{ lang._('Send Test Email') }}
        </button>
        <span class="text-muted" style="margin-left:10px;">
            <i class="fa fa-info-circle"></i>
            {{ lang._('Click Apply after editing settings before sending a test email. Passwords are never echoed.') }}
        </span>
        <div id="testEmailAlert" class="alert" role="alert" style="display:none;margin-top:12px;"></div>
    </div>

    <div id="tab-whatsapp" class="tab-pane fade content-box-main">
        <div class="panel panel-info aili-setup-guide">
            <div class="panel-heading">
                <a data-toggle="collapse" href="#guideWhatsapp" style="color:inherit;text-decoration:none;">
                    <i class="fa fa-book"></i> <strong>{{ lang._('Setup Guide — Official Meta WhatsApp Business Cloud API (v27.0)') }}</strong>
                    <span class="pull-right"><i class="fa fa-chevron-down"></i></span>
                </a>
            </div>
            <div id="guideWhatsapp" class="panel-collapse collapse">
                <div class="panel-body">
                    <ol>
                        <li><strong>Never register a personal WhatsApp number</strong> as the Cloud API sender; use Meta's free test sender number for testing or a dedicated SIM/VoIP number for production.</li>
                        <li>Create a Business app in Meta for Developers (<code>developers.facebook.com</code>), add the <strong>WhatsApp</strong> product, and note the <strong>WABA ID</strong> and <strong>Phone Number ID</strong>.</li>
                        <li>Add and verify your recipient phone number under <strong>API Setup &rarr; To &rarr; Manage phone number list</strong>.</li>
                        <li>Create a <strong>System User</strong> in Meta Business Portfolio with <code>whatsapp_business_messaging</code> + <code>whatsapp_business_management</code> to generate a <strong>permanent</strong> token (avoid the 24-hour temporary token).</li>
                        <li>Use <code>hello_world</code> (<code>en_US</code>) for initial testing, then create an approved <strong>Utility</strong> template for dynamic alerts.</li>
                        <li>Set <em>Egress Mode</em> to <code>restricted_external</code> and allow <code>https://graph.facebook.com</code> (or use <code>lan_only</code> with a LAN Integration Relay).</li>
                    </ol>
                </div>
            </div>
        </div>
        {{ partial("layout_partials/base_form", ['fields': formWhatsappSettings, 'id': 'frm_whatsapp_settings']) }}
        <hr/>
        <button id="btnTestWhatsapp" class="btn btn-primary" type="button">
            <i id="spinTestWhatsapp" class="fa fa-comment"></i> {{ lang._('Send Test WhatsApp') }}
        </button>
        <span class="text-muted" style="margin-left:10px;">
            <i class="fa fa-info-circle"></i>
            {{ lang._('Click Apply after editing settings before sending a test message. Access tokens are never echoed.') }}
        </span>
        <div id="testWhatsappAlert" class="alert" role="alert" style="display:none;margin-top:12px;"></div>
    </div>

    <div id="tab-telegram" class="tab-pane fade content-box-main">
        <div class="panel panel-info aili-setup-guide">
            <div class="panel-heading">
                <a data-toggle="collapse" href="#guideTelegram" style="color:inherit;text-decoration:none;">
                    <i class="fa fa-book"></i> <strong>{{ lang._('Setup Guide — Telegram Bot API') }}</strong>
                    <span class="pull-right"><i class="fa fa-chevron-down"></i></span>
                </a>
            </div>
            <div id="guideTelegram" class="panel-collapse collapse">
                <div class="panel-body">
                    <ol>
                        <li>Open Telegram, message <code>@BotFather</code>, send <code>/newbot</code>, choose a name and username ending in <code>bot</code>, and copy the HTTP API token.</li>
                        <li>Open a chat with your new bot and tap <strong>Start</strong> (<code>/start</code>) — Telegram bots cannot message a user first.</li>
                        <li>Get your numeric <strong>Chat ID</strong> (via <code>@userinfobot</code> or <code>getUpdates</code> after messaging your bot; for groups, add the bot and use the negative <code>-100...</code> group ID).</li>
                        <li>Set <em>Egress Mode</em> to <code>restricted_external</code> and add <code>https://api.telegram.org</code> to <em>Allowed Endpoints</em> (or keep <code>lan_only</code> with a LAN Integration Relay).</li>
                    </ol>
                </div>
            </div>
        </div>
        {{ partial("layout_partials/base_form", ['fields': formTelegramSettings, 'id': 'frm_telegram_settings']) }}
        <hr/>
        <button id="btnTestTelegram" class="btn btn-primary" type="button">
            <i id="spinTestTelegram" class="fa fa-paper-plane"></i> {{ lang._('Send Test Telegram') }}
        </button>
        <span class="text-muted" style="margin-left:10px;">
            <i class="fa fa-info-circle"></i>
            {{ lang._('Click Apply after editing settings before testing. Bot tokens are scrubbed from all URLs, errors, and audit logs.') }}
        </span>
        <div id="testTelegramAlert" class="alert" role="alert" style="display:none;margin-top:12px;"></div>
    </div>

    <div id="tab-viber" class="tab-pane fade content-box-main">
        <div class="panel panel-info aili-setup-guide">
            <div class="panel-heading">
                <a data-toggle="collapse" href="#guideViber" style="color:inherit;text-decoration:none;">
                    <i class="fa fa-book"></i> <strong>{{ lang._('Setup Guide — Rakuten Viber Bot API') }}</strong>
                    <span class="pull-right"><i class="fa fa-chevron-down"></i></span>
                </a>
            </div>
            <div id="guideViber" class="panel-collapse collapse">
                <div class="panel-body">
                    <ol>
                        <li><strong>Commercial terms notice:</strong> Since February 2024, Rakuten Viber bots require a commercial-terms agreement directly with Rakuten Viber or through an official messaging partner (unlike Telegram, there is no free self-service bot creation).</li>
                        <li>Once approved, copy your <strong>App Key / Auth Token</strong> (<em>More &rarr; Settings &rarr; Bots &rarr; Edit Info &rarr; Your app key</em>).</li>
                        <li>Viber requires a one-time webhook registration (<code>set_webhook</code>) and recipients must subscribe to the bot so you obtain their Viber User IDs (or route through an official BSP / LAN Integration Relay URL).</li>
                        <li>Set <em>Egress Mode</em> to <code>restricted_external</code> and add <code>https://chatapi.viber.com</code> to <em>Allowed Endpoints</em> (or <code>lan_only</code> with your LAN Integration Relay).</li>
                    </ol>
                </div>
            </div>
        </div>
        {{ partial("layout_partials/base_form", ['fields': formViberSettings, 'id': 'frm_viber_settings']) }}
        <hr/>
        <button id="btnTestViber" class="btn btn-primary" type="button">
            <i id="spinTestViber" class="fa fa-phone"></i> {{ lang._('Send Test Viber') }}
        </button>
        <span class="text-muted" style="margin-left:10px;">
            <i class="fa fa-info-circle"></i>
            {{ lang._('Click Apply after editing settings before testing. X-Viber-Auth-Token is never logged.') }}
        </span>
        <div id="testViberAlert" class="alert" role="alert" style="display:none;margin-top:12px;"></div>
    </div>

    <div id="tab-notifications" class="tab-pane fade content-box-main">
        <h4>{{ lang._('Report & Alert Routing Matrix') }}</h4>
        <p class="text-muted">
            {{ lang._('Select which enabled channels receive each report or alert type. Disabled channels are automatically grayed out and skipped server-side; re-enabling a channel restores its saved selections.') }}
        </p>
        <table class="table table-bordered table-condensed" id="ailiRoutingMatrix">
            <thead>
                <tr>
                    <th>{{ lang._('Report / Event') }}</th>
                    <th class="text-center">{{ lang._('Local File') }}</th>
                    <th class="text-center" data-channel="email">
                        Email <span id="badge-email" class="label label-default">Disabled</span>
                    </th>
                    <th class="text-center" data-channel="whatsapp">
                        WhatsApp <span id="badge-whatsapp" class="label label-default">Disabled</span>
                    </th>
                    <th class="text-center" data-channel="telegram">
                        Telegram <span id="badge-telegram" class="label label-default">Disabled</span>
                    </th>
                    <th class="text-center" data-channel="viber">
                        Viber <span id="badge-viber" class="label label-default">Disabled</span>
                    </th>
                </tr>
            </thead>
            <tbody id="ailiRoutingBody"></tbody>
        </table>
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
    var CHANNELS = [
        {key: 'email', label: 'Email', selector: '#aili\\.email\\.enabled'},
        {key: 'whatsapp', label: 'WhatsApp', selector: '#aili\\.whatsapp\\.enabled'},
        {key: 'telegram', label: 'Telegram', selector: '#aili\\.telegram\\.enabled'},
        {key: 'viber', label: 'Viber', selector: '#aili\\.viber\\.enabled'}
    ];
    var REPORT_ROWS = [
        {key: 'system', label: 'System Events & Errors'},
        {key: 'security', label: 'Network Security Analysis'},
        {key: 'nginx', label: 'Nginx Analysis'},
        {key: 'summary_system', label: 'System Summary'},
        {key: 'summary_security', label: 'Security Summary'},
        {key: 'daily', label: 'Daily Combined Report'},
        {key: 'weekly', label: 'Weekly Trend Report'},
        {key: 'recommendations', label: 'Remediation Recommendations'},
        {key: 'critical_alerts', label: 'Immediate Critical Alerts'}
    ];
    var routingState = {};

    function buildMatrix(routingData) {
        routingState = routingData || {};
        var $tbody = $('#ailiRoutingBody').empty();
        REPORT_ROWS.forEach(function(row) {
            var $tr = $('<tr>');
            $tr.append($('<td>').text(row.label));
            $tr.append($('<td class="text-center">').append(
                $('<span class="label label-success">').text('Always Saved')
            ));
            CHANNELS.forEach(function(ch) {
                var fieldKey = row.key + '_' + ch.key;
                var checked = String(routingState[fieldKey] || '0') === '1';
                var $cb = $('<input type="checkbox" class="aili-rt-cb">')
                    .attr('data-field', fieldKey)
                    .attr('data-channel', ch.key)
                    .prop('checked', checked);
                $cb.on('change', function() {
                    routingState[fieldKey] = $(this).is(':checked') ? '1' : '0';
                });
                $tr.append($('<td class="text-center">').attr('data-channel', ch.key).append($cb));
            });
            $tbody.append($tr);
        });
        syncChannelColumns();
    }

    function syncChannelColumns() {
        CHANNELS.forEach(function(ch) {
            var enabled = $(ch.selector).is(':checked');
            var $badge = $('#badge-' + ch.key);
            var tip = enabled ? '' : ('Enable ' + ch.label + ' in the ' + ch.label + ' tab first');
            $badge.text(enabled ? 'Enabled' : 'Disabled')
                  .removeClass('label-default label-success')
                  .addClass(enabled ? 'label-success' : 'label-default');
            $('#ailiRoutingMatrix [data-channel="' + ch.key + '"]')
                .toggleClass('aili-col-disabled', !enabled)
                .attr('title', tip);
            $('#ailiRoutingMatrix input[data-channel="' + ch.key + '"]')
                .prop('disabled', !enabled)
                .attr('title', tip);
        });
    }

    var forms = {
        'frm_general_settings': '/api/aili/settings/get',
        'frm_sources_settings': '/api/aili/settings/get',
        'frm_schedules_settings': '/api/aili/settings/get',
        'frm_llm_settings': '/api/aili/settings/get',
        'frm_prompts_settings': '/api/aili/settings/get',
        'frm_email_settings': '/api/aili/settings/get',
        'frm_whatsapp_settings': '/api/aili/settings/get',
        'frm_telegram_settings': '/api/aili/settings/get',
        'frm_viber_settings': '/api/aili/settings/get'
    };
    mapDataToFormUI(forms).done(function() {
        formatTokenizersUI();
        $('.selectpicker').selectpicker('refresh');
        ajaxGet('/api/aili/settings/get', {}, function(data) {
            var rt = (data && data.aili && data.aili.routing) ? data.aili.routing : {};
            buildMatrix(rt);
        });
        CHANNELS.forEach(function(ch) {
            $(ch.selector).on('change', syncChannelColumns);
        });
    });

    function saveRoutingMatrix(onDone, onFail) {
        var payload = {'aili': {'routing': {}}};
        REPORT_ROWS.forEach(function(row) {
            CHANNELS.forEach(function(ch) {
                var fieldKey = row.key + '_' + ch.key;
                payload.aili.routing[fieldKey] = String(routingState[fieldKey] || '0') === '1' ? '1' : '0';
            });
        });
        ajaxCall('/api/aili/settings/set', payload, function(res) {
            if (res && res.result === 'saved') { onDone(); } else { onDone(); }
        }, onFail);
    }

    var promptDefaults = {};
    var lockedPreamble = '';
    var lockedContract = '';
    var PROFILE_KEY_MAP = {
        'system': 'system_prompt',
        'security': 'security_prompt',
        'nginx': 'nginx_prompt',
        'summary': 'summary_prompt',
        'recommendations': 'recommendation_prompt',
        'critical_alerts': 'critical_alert_prompt'
    };

    ajaxGet('/api/aili/settings/getPromptDefaults', {}, function(data) {
        if (!data) { return; }
        promptDefaults = data.defaults || {};
        lockedPreamble = data.locked_preamble || '';
        lockedContract = data.locked_contract || '';
        $('#ailiLockedPreamble').text(lockedPreamble);
        $('#ailiLockedContract').text(lockedContract);

        Object.keys(promptDefaults).forEach(function(key) {
            var $field = $('#aili\\.prompts\\.' + key);
            if ($field.length && !$field.parent().find('.aili-reset-btn').length) {
                var $btn = $('<button type="button" class="btn btn-xs btn-default aili-reset-btn" style="margin-top:4px;">')
                    .html('<i class="fa fa-undo"></i> Reset to Default')
                    .click(function() {
                        $field.val(promptDefaults[key] || '');
                    });
                $field.after($btn);
            }
        });
    });

    $('#btnResetAllPrompts').click(function() {
        if (!window.confirm('Reset all AI Prompt fields to built-in defaults? Click Apply afterward to save.')) {
            return;
        }
        Object.keys(promptDefaults).forEach(function(key) {
            $('#aili\\.prompts\\.' + key).val(promptDefaults[key] || '');
        });
    });

    $('#btnPreviewPrompt').click(function() {
        var prof = $('#ailiPreviewProfile').val() || 'summary';
        var pkey = PROFILE_KEY_MAP[prof] || 'summary_prompt';
        var envCtx = ($('#aili\\.prompts\\.environment_context').val() || '').trim();
        var profText = ($('#aili\\.prompts\\.' + pkey).val() || promptDefaults[pkey] || '').trim();
        var sections = [lockedPreamble];
        if (envCtx) {
            sections.push('ADMINISTRATOR ENVIRONMENT CONTEXT:\n' + envCtx);
        }
        sections.push('ANALYSIS PROFILE INSTRUCTIONS (' + prof + '):\n' + profText);
        sections.push(lockedContract);
        $('#ailiPromptPreviewBox').text(sections.join('\n\n')).show();
    });

    function saveAllForms(onDone, onFail) {
        var formIds = [
            'frm_general_settings', 'frm_sources_settings', 'frm_schedules_settings',
            'frm_llm_settings', 'frm_prompts_settings', 'frm_email_settings',
            'frm_whatsapp_settings', 'frm_telegram_settings', 'frm_viber_settings'
        ];
        function next(i) {
            if (i >= formIds.length) {
                saveRoutingMatrix(onDone, onFail);
                return;
            }
            saveFormToEndpoint('/api/aili/settings/set', formIds[i], function() { next(i + 1); }, true, onFail);
        }
        next(0);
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

    function bindChannelTest(btnId, spinId, baseIcon, alertId, endpoint, label) {
        $(btnId).click(function() {
            var $btn = $(this).prop('disabled', true);
            var $icon = $(spinId);
            var $alert = $(alertId).hide();
            setSpin($icon, baseIcon, true);
            ajaxCall(endpoint, {}, function(res) {
                setSpin($icon, baseIcon, false);
                $btn.prop('disabled', false);
                var status = (res && res.status) ? res.status : 'error';
                var detail = (res && (res.detail || res.reason || res.raw)) ? (res.detail || res.reason || res.raw) : 'No response.';
                showResult($alert, !!(res && (res.sent || res.ok)), label + ' [' + status + ']: ' + detail);
            });
        });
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

    bindChannelTest('#btnTestEmail', '#spinTestEmail', 'fa-envelope', '#testEmailAlert', '/api/aili/service/testEmail', 'Email');
    bindChannelTest('#btnTestWhatsapp', '#spinTestWhatsapp', 'fa-comment', '#testWhatsappAlert', '/api/aili/service/testWhatsapp', 'WhatsApp');
    bindChannelTest('#btnTestTelegram', '#spinTestTelegram', 'fa-paper-plane', '#testTelegramAlert', '/api/aili/service/testTelegram', 'Telegram');
    bindChannelTest('#btnTestViber', '#spinTestViber', 'fa-phone', '#testViberAlert', '/api/aili/service/testViber', 'Viber');

    $('a[href="#tab-audit"]').on('shown.bs.tab', function() {
        ajaxGet('/api/aili/reports/audit', {}, function(res) {
            $('#ailiAuditViewer').text(JSON.stringify(res.entries || [], null, 2));
        });
    });
});
</script>
