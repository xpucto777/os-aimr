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

alloc_sys_id() {
    if ! pw groupshow -g 978 >/dev/null 2>&1 && ! pw usershow -u 978 >/dev/null 2>&1; then
        echo 978
        return 0
    fi
    i=900
    while [ "$i" -le 999 ]; do
        if ! pw groupshow -g "$i" >/dev/null 2>&1 && ! pw usershow -u "$i" >/dev/null 2>&1; then
            echo "$i"
            return 0
        fi
        i=$((i + 1))
    done
    echo 978
}

NEED_CREATE=0
if pw usershow _aili >/dev/null 2>&1; then
    CUR_UID=$(id -u _aili)
    CUR_GID=$(id -g _aili)
    if [ "$CUR_UID" -ge 2000 ] || [ "$CUR_GID" -ge 2000 ]; then
        TARGET_ID=$(alloc_sys_id)
        echo "[deploy_dev] Migrating _aili from ${CUR_UID}:${CUR_GID} to system UID/GID ${TARGET_ID}:${TARGET_ID} (<2000)..."
        service aili onestop >/dev/null 2>&1 || true
        pw groupmod -n _aili -g "${TARGET_ID}"
        pw usermod -n _aili -u "${TARGET_ID}" -g "${TARGET_ID}"
    fi
else
    NEED_CREATE=1
fi

if [ "$NEED_CREATE" -eq 1 ]; then
    TARGET_ID=$(alloc_sys_id)
    if ! pw groupshow _aili >/dev/null 2>&1; then
        pw groupadd -n _aili -g "${TARGET_ID}"
    fi
    pw useradd -n _aili -u "${TARGET_ID}" -g _aili -d /nonexistent -s /usr/sbin/nologin -c "OPNsense AI Log Intelligence"
fi

chmod 0755 /usr/local/etc/rc.d/aili
chmod 0755 /usr/local/opnsense/scripts/OPNsense/Aili/ailid.py
chmod 0755 /usr/local/opnsense/scripts/OPNsense/Aili/aili_ctl.py

mkdir -p /usr/local/etc/aili /usr/local/etc/newsyslog.conf.d /var/db/aili /var/log/aili/sources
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
chmod 0640 /usr/local/etc/aili/aili.conf /usr/local/etc/aili/secrets.env /usr/local/etc/aili/prompts.json
chown root:_aili /usr/local/etc/aili/aili.conf /usr/local/etc/aili/secrets.env /usr/local/etc/aili/prompts.json

echo "[deploy_dev] _aili id: $(id _aili)"
echo "[deploy_dev] Deploy complete."
EOF
