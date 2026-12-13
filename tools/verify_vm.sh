#!/bin/sh
set -eu

VM="${AIMR_VM_HOST:-root@192.168.1.1}"

echo "[verify_vm] Verifying os-aimr on ${VM}..."

ssh -o BatchMode=yes "${VM}" '/bin/sh -s' <<'EOF'
set -eu
FAIL=0

echo "=== 1. PHP SYNTAX ==="
for f in \
    /usr/local/etc/inc/plugins.inc.d/aimr.inc \
    /usr/local/opnsense/mvc/app/models/OPNsense/Aimr/Aimr.php \
    /usr/local/opnsense/mvc/app/controllers/OPNsense/Aimr/IndexController.php \
    /usr/local/opnsense/mvc/app/controllers/OPNsense/Aimr/Api/SettingsController.php \
    /usr/local/opnsense/mvc/app/controllers/OPNsense/Aimr/Api/ServiceController.php \
    /usr/local/opnsense/mvc/app/controllers/OPNsense/Aimr/Api/ReportsController.php; do
    php -l "$f" || FAIL=1
done

echo "=== 2. PYTHON COMPILE ==="
find /usr/local/opnsense/scripts/OPNsense/Aimr -name "*.py" -exec python3 -m py_compile {} + || FAIL=1

echo "=== 3. CONFIGCTL CHECKS ==="
configctl aimr check-config || FAIL=1
configctl aimr health || FAIL=1
configctl aimr status || FAIL=1

echo "=== 4. SERVICE STATUS ==="
service aimr status || echo "(expected stopped when enabled=0 default)"

echo "=== 5. UNPRIVILEGED _aimr ISOLATION ==="
if su -m _aimr -c "touch /var/db/aimr/.probe && rm -f /var/db/aimr/.probe"; then
    echo "PASS: _aimr can write to /var/db/aimr"
else
    echo "FAIL: _aimr cannot write to /var/db/aimr"
    FAIL=1
fi
if su -m _aimr -c "touch /var/log/aimr/summary/.probe && rm -f /var/log/aimr/summary/.probe"; then
    echo "PASS: _aimr can write to /var/log/aimr/summary"
else
    echo "FAIL: _aimr cannot write to /var/log/aimr/summary"
    FAIL=1
fi
for forbidden in /var/log/system/.aimr_probe /var/log/filter/.aimr_probe; do
    if su -m _aimr -c "touch $forbidden" 2>/dev/null; then
        echo "FAIL: _aimr wrote to forbidden $forbidden"
        rm -f "$forbidden"
        FAIL=1
    else
        echo "PASS: _aimr blocked from writing $forbidden"
    fi
done
if su -m _aimr -c "cat /conf/config.xml" >/dev/null 2>&1; then
    echo "FAIL: _aimr can read /conf/config.xml"
    FAIL=1
else
    echo "PASS: _aimr blocked from reading /conf/config.xml"
fi
if su -m _aimr -c "test -w /conf/config.xml" 2>/dev/null; then
    echo "FAIL: _aimr can write /conf/config.xml"
    FAIL=1
else
    echo "PASS: _aimr blocked from writing /conf/config.xml"
fi

echo "=== 6. RUN-ONCE SMOKE TEST (as _aimr, offline mode) ==="
su -m _aimr -c "/usr/local/bin/python3 /usr/local/opnsense/scripts/OPNsense/Aimr/aimrd.py --once" || FAIL=1
for rel in summary/latest.json security/latest.json system/latest.json recommendations/latest.json; do
    if [ -s "/var/log/aimr/${rel}" ]; then
        echo "PASS: generated /var/log/aimr/${rel}"
    else
        echo "FAIL: missing /var/log/aimr/${rel}"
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
