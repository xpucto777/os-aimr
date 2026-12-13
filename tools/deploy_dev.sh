#!/bin/sh
set -eu

VM="${AIMR_VM_HOST:-root@192.168.1.1}"
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "[deploy_dev] Deploying ONLY os-aimr files to ${VM}..."

tar -C "${REPO_ROOT}/src" -cf - \
    opnsense/mvc/app/models/OPNsense/Aimr \
    opnsense/mvc/app/controllers/OPNsense/Aimr \
    opnsense/mvc/app/views/OPNsense/Aimr \
    opnsense/scripts/OPNsense/Aimr \
    opnsense/service/conf/actions.d/actions_aimr.conf \
    opnsense/service/templates/OPNsense/Aimr \
    etc/rc.d/aimr \
    etc/inc/plugins.inc.d/aimr.inc \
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
if pw usershow _aimr >/dev/null 2>&1; then
    CUR_UID=$(id -u _aimr)
    CUR_GID=$(id -g _aimr)
    if [ "$CUR_UID" -ge 2000 ] || [ "$CUR_GID" -ge 2000 ]; then
        TARGET_ID=$(alloc_sys_id)
        echo "[deploy_dev] Migrating _aimr from ${CUR_UID}:${CUR_GID} to system UID/GID ${TARGET_ID}:${TARGET_ID} (<2000)..."
        service aimr onestop >/dev/null 2>&1 || true
        pw groupmod -n _aimr -g "${TARGET_ID}"
        pw usermod -n _aimr -u "${TARGET_ID}" -g "${TARGET_ID}"
    fi
else
    NEED_CREATE=1
fi

if [ "$NEED_CREATE" -eq 1 ]; then
    TARGET_ID=$(alloc_sys_id)
    if ! pw groupshow _aimr >/dev/null 2>&1; then
        pw groupadd -n _aimr -g "${TARGET_ID}"
    fi
    pw useradd -n _aimr -u "${TARGET_ID}" -g _aimr -d /nonexistent -s /usr/sbin/nologin -c "OPNsense AI Log Intelligence"
fi

chmod 0755 /usr/local/etc/rc.d/aimr
chmod 0755 /usr/local/opnsense/scripts/OPNsense/Aimr/aimrd.py
chmod 0755 /usr/local/opnsense/scripts/OPNsense/Aimr/aimr_ctl.py

mkdir -p /usr/local/etc/aimr /usr/local/etc/newsyslog.conf.d /var/db/aimr /var/log/aimr/sources
for cat in system security nginx summary recommendations alerts archive; do
    mkdir -p "/var/log/aimr/${cat}"
    chown -R _aimr:_aimr "/var/log/aimr/${cat}"
    chmod 0750 "/var/log/aimr/${cat}"
done
chown root:_aimr /usr/local/etc/aimr /var/log/aimr/sources /var/log/aimr
chmod 0750 /usr/local/etc/aimr /var/log/aimr/sources /var/log/aimr
chown -R _aimr:_aimr /var/db/aimr
chmod 0750 /var/db/aimr

service configd restart
configctl template reload OPNsense/Aimr
chmod 0640 /usr/local/etc/aimr/aimr.conf /usr/local/etc/aimr/secrets.env /usr/local/etc/aimr/prompts.json
chown root:_aimr /usr/local/etc/aimr/aimr.conf /usr/local/etc/aimr/secrets.env /usr/local/etc/aimr/prompts.json

echo "[deploy_dev] _aimr id: $(id _aimr)"
echo "[deploy_dev] Deploy complete."
EOF
