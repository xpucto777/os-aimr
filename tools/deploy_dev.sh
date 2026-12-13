#!/bin/sh
set -eu

VM="${AILI_VM:-root@192.168.30.1}"
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "[deploy_dev] Deploying ONLY os-aili files to ${VM}..."

tar -C "${REPO_ROOT}/src" -cf - \
    opnsense/mvc/app/models/OPNsense/Aili \
    opnsense/mvc/app/controllers/OPNsense/Aili \
    opnsense/mvc/app/views/OPNsense/Aili \
    opnsense/scripts/OPNsense/Aili \
    opnsense/service/conf/actions.d/actions_aili.conf \
    opnsense/service/templates/OPNsense/Aili \
    etc/rc.d/aili \
    etc/inc/plugins.inc.d/aili.inc \
| ssh -o BatchMode=yes "${VM}" 'tar -C /usr/local -xpf -'

ssh -o BatchMode=yes "${VM}" '/bin/sh -s' <<'EOF'
set -eu
if ! pw groupshow _aili >/dev/null 2>&1; then
    pw groupadd -n _aili
fi
if ! pw usershow _aili >/dev/null 2>&1; then
    pw useradd -n _aili -g _aili -d /nonexistent -s /usr/sbin/nologin -c "OPNsense AI Log Intelligence"
fi

chmod 0755 /usr/local/etc/rc.d/aili
chmod 0755 /usr/local/opnsense/scripts/OPNsense/Aili/ailid.py
chmod 0755 /usr/local/opnsense/scripts/OPNsense/Aili/aili_ctl.py

mkdir -p /usr/local/etc/aili /var/db/aili /var/log/aili/sources
for cat in system security nginx summary recommendations alerts archive; do
    mkdir -p "/var/log/aili/${cat}"
    chown -R _aili:_aili "/var/log/aili/${cat}"
    chmod 0750 "/var/log/aili/${cat}"
done
chown root:_aili /usr/local/etc/aili /var/log/aili/sources /var/log/aili
chmod 0750 /usr/local/etc/aili /var/log/aili/sources /var/log/aili
chown -R _aili:_aili /var/db/aili
chmod 0750 /var/db/aili

service configd restart
configctl template reload OPNsense/Aili
chmod 0640 /usr/local/etc/aili/aili.conf /usr/local/etc/aili/secrets.env
chown root:_aili /usr/local/etc/aili/aili.conf /usr/local/etc/aili/secrets.env

echo "[deploy_dev] Running php -l on deployed PHP/inc files..."
for f in \
    /usr/local/etc/inc/plugins.inc.d/aili.inc \
    /usr/local/opnsense/mvc/app/models/OPNsense/Aili/Aili.php \
    /usr/local/opnsense/mvc/app/controllers/OPNsense/Aili/IndexController.php \
    /usr/local/opnsense/mvc/app/controllers/OPNsense/Aili/Api/SettingsController.php \
    /usr/local/opnsense/mvc/app/controllers/OPNsense/Aili/Api/ServiceController.php \
    /usr/local/opnsense/mvc/app/controllers/OPNsense/Aili/Api/ReportsController.php; do
    php -l "$f"
done
echo "[deploy_dev] Deploy complete."
EOF
