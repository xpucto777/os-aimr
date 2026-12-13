<div class="content-box __mb">
    <div class="content-box-main">
        {{ partial("layout_partials/base_form", ['fields': formGeneralSettings, 'id': 'frm_general_settings']) }}
    </div>
</div>
{{ partial("layout_partials/base_apply_button", [
    'data_endpoint': '/api/aili/service/reconfigure',
    'data_service_widget': 'aili'
]) }}
<script>
$(document).ready(function() {
    var data_get_map = {'frm_general_settings': '/api/aili/settings/get'};
    mapDataToFormUI(data_get_map).done(function() {
        formatTokenizersUI();
        $('.selectpicker').selectpicker('refresh');
    });

    $('#reconfigureAct').SimpleActionButton({
        onPreAction: function() {
            var dfObj = new $.Deferred();
            saveFormToEndpoint('/api/aili/settings/set', 'frm_general_settings', function() {
                dfObj.resolve();
            }, true, function() {
                dfObj.reject();
            });
            return dfObj;
        }
    });
});
</script>
