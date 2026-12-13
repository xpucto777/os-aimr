#!/bin/sh
set -eu

VM="${AILI_VM:-root@192.168.30.1}"

echo "[verify_vm] Verifying os-aili on ${VM}..."

ssh -o BatchMode=yes "${VM}" '/bin/sh -s' <<'EOF'
set -eu
FAIL=0

echo "=== 1. PHP SYNTAX ==="
for f in \
    /usr/local/etc/inc/plugins.inc.d/aili.inc \
    /usr/local/opnsense/mvc/app/models/OPNsense/Aili/Aili.php \
    /usr/local/opnsense/mvc/app/controllers/OPNsense/Aili/IndexController.php \
    /usr/local/opnsense/mvc/app/controllers/OPNsense/Aili/Api/SettingsController.php \
    /usr/local/opnsense/mvc/app/controllers/OPNsense/Aili/Api/ServiceController.php \
    /usr/local/opnsense/mvc/app/controllers/OPNsense/Aili/Api/ReportsController.php; do
    php -l "$f" || FAIL=1
done

echo "=== 2. PYTHON COMPILE ==="
find /usr/local/opnsense/scripts/OPNsense/Aili -name "*.py" -exec python3 -m py_compile {} + || FAIL=1

echo "=== 3. CONFIGCTL CHECKS ==="
configctl aili check-config || FAIL=1
configctl aili health || FAIL=1
configctl aili status || FAIL=1

echo "=== 4. SERVICE STATUS ==="
service aili status || echo "(expected stopped when enabled=0 default)"

echo "=== 5. UNPRIVILEGED _aili ISOLATION ==="
if su -m _aili -c "touch /var/db/aili/.probe && rm -f /var/db/aili/.probe"; then
    echo "PASS: _aili can write to /var/db/aili"
else
    echo "FAIL: _aili cannot write to /var/db/aili"
    FAIL=1
fi
if su -m _aili -c "touch /var/log/aili/summary/.probe && rm -f /var/log/aili/summary/.probe"; then
    echo "PASS: _aili can write to /var/log/aili/summary"
else
    echo "FAIL: _aili cannot write to /var/log/aili/summary"
    FAIL=1
fi
for forbidden in /var/log/system/.aili_probe /var/log/filter/.aili_probe; do
    if su -m _aili -c "touch $forbidden" 2>/dev/null; then
        echo "FAIL: _aili wrote to forbidden $forbidden"
        rm -f "$forbidden"
        FAIL=1
    else
        echo "PASS: _aili blocked from writing $forbidden"
    fi
done
if su -m _aili -c "cat /conf/config.xml" >/dev/null 2>&1; then
    echo "FAIL: _aili can read /conf/config.xml"
    FAIL=1
else
    echo "PASS: _aili blocked from reading /conf/config.xml"
fi
if su -m _aili -c "test -w /conf/config.xml" 2>/dev/null; then
    echo "FAIL: _aili can write /conf/config.xml"
    FAIL=1
else
    echo "PASS: _aili blocked from writing /conf/config.xml"
fi

echo "=== 6. RUN-ONCE SMOKE TEST (as _aili, offline mode) ==="
su -m _aili -c "/usr/local/bin/python3 /usr/local/opnsense/scripts/OPNsense/Aili/ailid.py --once" || FAIL=1
for rel in summary/latest.json security/latest.json system/latest.json recommendations/latest.json; do
    if [ -s "/var/log/aili/${rel}" ]; then
        echo "PASS: generated /var/log/aili/${rel}"
    else
        echo "FAIL: missing /var/log/aili/${rel}"
        FAIL=1
    fi
done

echo "=== 7. CORE LOG PERMISSIONS UNCHANGED ==="
ls -ld /var/log/system /var/log/filter /var/log/audit /var/log/resolver /var/log/configd

if [ "$FAIL" -ne 0 ]; then
    echo "[verify_vm] RESULT: FAIL"
    exit 1
fi
echo "[verify_vm] RESULT: PASS"
EOF
