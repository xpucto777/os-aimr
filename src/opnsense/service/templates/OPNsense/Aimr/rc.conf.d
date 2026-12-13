{% if helpers.exists('OPNsense.Aimr.general.enabled') and OPNsense.Aimr.general.enabled == '1' %}
aimr_enable="YES"
{% else %}
aimr_enable="NO"
{% endif %}
aimr_daemon_user="_aimr"
aimr_config="/usr/local/etc/aimr/aimr.conf"
