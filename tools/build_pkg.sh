#!/bin/sh
set -eu

VM="${AIMR_VM:-root@192.168.30.1}"
VERSION="0.1.0"
PKG_NAME="os-aimr-${VERSION}.pkg"
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIST_DIR="${REPO_ROOT}/dist"

mkdir -p "${DIST_DIR}"

echo "[build_pkg] Uploading source tree to ${VM}:/tmp/os-aimr-build ..."
ssh -o BatchMode=yes "${VM}" '/bin/sh -s' <<'EOF'
set -eu
rm -rf /tmp/os-aimr-build /tmp/os-aimr-stage /tmp/os-aimr-out
mkdir -p /tmp/os-aimr-build /tmp/os-aimr-stage/usr/local /tmp/os-aimr-out
EOF

tar -C "${REPO_ROOT}" -cf - \
    src \
    pkg-descr \
    +POST_INSTALL.pre \
    +POST_INSTALL.post \
    +PRE_DEINSTALL.pre \
    +POST_DEINSTALL.post \
| ssh -o BatchMode=yes "${VM}" 'tar -C /tmp/os-aimr-build -xpf -'

echo "[build_pkg] Building ${PKG_NAME} on ${VM} ..."
ssh -o BatchMode=yes "${VM}" '/bin/sh -s' <<'EOF'
set -eu
cp -a /tmp/os-aimr-build/src/* /tmp/os-aimr-stage/usr/local/
chmod 0755 /tmp/os-aimr-stage/usr/local/etc/rc.d/aimr
chmod 0755 /tmp/os-aimr-stage/usr/local/opnsense/scripts/OPNsense/Aimr/aimrd.py
chmod 0755 /tmp/os-aimr-stage/usr/local/opnsense/scripts/OPNsense/Aimr/aimr_ctl.py

ABI=$(pkg -vv | awk -F'"' '/^ABI = / {print $2}')
if [ -z "${ABI}" ]; then
    ABI="FreeBSD:15:amd64"
fi

cat /tmp/os-aimr-build/+POST_INSTALL.pre /tmp/os-aimr-build/+POST_INSTALL.post > /tmp/os-aimr-build/+POST_INSTALL
cat /tmp/os-aimr-build/+PRE_DEINSTALL.pre > /tmp/os-aimr-build/+PRE_DEINSTALL
cat /tmp/os-aimr-build/+POST_DEINSTALL.post > /tmp/os-aimr-build/+POST_DEINSTALL
chmod 0755 /tmp/os-aimr-build/+POST_INSTALL /tmp/os-aimr-build/+PRE_DEINSTALL /tmp/os-aimr-build/+POST_DEINSTALL

(cd /tmp/os-aimr-stage && find usr -type f | sed 's|^|/|' | sort) > /tmp/os-aimr-build/plist

cat > /tmp/os-aimr-build/+MANIFEST <<MANIFEST
name: os-aimr
version: "0.1.0"
origin: opnsense/os-aimr
comment: "Read-only AI Log Intelligence and Reporting"
desc: "Strictly read-only log monitoring, deterministic alerting, and evidence-backed reporting plugin for OPNsense 26.7."
maintainer: os-aimr@local
www: https://github.com/opnsense/plugins
prefix: /usr/local
abi: "${ABI}"
arch: "${ABI}"
categories: [opnsense]
licenses: [BSD2CLAUSE]
flatsize: $(du -sk /tmp/os-aimr-stage | awk '{print $1 * 1024}')
MANIFEST

pkg create \
    -m /tmp/os-aimr-build \
    -r /tmp/os-aimr-stage \
    -p /tmp/os-aimr-build/plist \
    -o /tmp/os-aimr-out

ls -la /tmp/os-aimr-out/os-aimr-0.1.0.pkg
EOF

echo "[build_pkg] Downloading ${PKG_NAME} to ${DIST_DIR}/${PKG_NAME} ..."
scp -o BatchMode=yes "${VM}:/tmp/os-aimr-out/${PKG_NAME}" "${DIST_DIR}/${PKG_NAME}"
ls -la "${DIST_DIR}/${PKG_NAME}"
