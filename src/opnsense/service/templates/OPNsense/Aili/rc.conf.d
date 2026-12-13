{% if helpers.exists('OPNsense.Aili.general.enabled') and OPNsense.Aili.general.enabled == '1' %}
aili_enable="YES"
{% else %}
aili_enable="NO"
{% endif %}
aili_daemon_user="_aili"
aili_config="/usr/local/etc/aili/aili.conf"
