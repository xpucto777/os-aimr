#!/bin/sh
set -eu

VM="${AILI_VM:-root@192.168.30.1}"
VERSION="0.1.0"
PKG_NAME="os-aili-${VERSION}.pkg"
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIST_DIR="${REPO_ROOT}/dist"

mkdir -p "${DIST_DIR}"

echo "[build_pkg] Uploading source tree to ${VM}:/tmp/os-aili-build ..."
ssh -o BatchMode=yes "${VM}" '/bin/sh -s' <<'EOF'
set -eu
rm -rf /tmp/os-aili-build /tmp/os-aili-stage /tmp/os-aili-out
mkdir -p /tmp/os-aili-build /tmp/os-aili-stage/usr/local /tmp/os-aili-out
EOF

tar -C "${REPO_ROOT}" -cf - \
    src \
    pkg-descr \
    +POST_INSTALL.pre \
    +POST_INSTALL.post \
    +PRE_DEINSTALL.pre \
    +POST_DEINSTALL.post \
| ssh -o BatchMode=yes "${VM}" 'tar -C /tmp/os-aili-build -xpf -'

echo "[build_pkg] Building ${PKG_NAME} on ${VM} ..."
ssh -o BatchMode=yes "${VM}" '/bin/sh -s' <<'EOF'
set -eu
cp -a /tmp/os-aili-build/src/* /tmp/os-aili-stage/usr/local/
chmod 0755 /tmp/os-aili-stage/usr/local/etc/rc.d/aili
chmod 0755 /tmp/os-aili-stage/usr/local/opnsense/scripts/OPNsense/Aili/ailid.py
chmod 0755 /tmp/os-aili-stage/usr/local/opnsense/scripts/OPNsense/Aili/aili_ctl.py

ABI=$(pkg -vv | awk -F'"' '/^ABI = / {print $2}')
if [ -z "${ABI}" ]; then
    ABI="FreeBSD:15:amd64"
fi

cat /tmp/os-aili-build/+POST_INSTALL.pre /tmp/os-aili-build/+POST_INSTALL.post > /tmp/os-aili-build/+POST_INSTALL
cat /tmp/os-aili-build/+PRE_DEINSTALL.pre > /tmp/os-aili-build/+PRE_DEINSTALL
cat /tmp/os-aili-build/+POST_DEINSTALL.post > /tmp/os-aili-build/+POST_DEINSTALL
chmod 0755 /tmp/os-aili-build/+POST_INSTALL /tmp/os-aili-build/+PRE_DEINSTALL /tmp/os-aili-build/+POST_DEINSTALL

(cd /tmp/os-aili-stage && find usr -type f | sed 's|^|/|' | sort) > /tmp/os-aili-build/plist

cat > /tmp/os-aili-build/+MANIFEST <<MANIFEST
name: os-aili
version: "0.1.0"
origin: opnsense/os-aili
comment: "Read-only AI Log Intelligence and Reporting"
desc: "Strictly read-only log monitoring, deterministic alerting, and evidence-backed reporting plugin for OPNsense 26.7."
maintainer: os-aili@local
www: https://github.com/opnsense/plugins
prefix: /usr/local
abi: "${ABI}"
arch: "${ABI}"
categories: [opnsense]
licenses: [BSD2CLAUSE]
flatsize: $(du -sk /tmp/os-aili-stage | awk '{print $1 * 1024}')
MANIFEST

pkg create \
    -m /tmp/os-aili-build \
    -r /tmp/os-aili-stage \
    -p /tmp/os-aili-build/plist \
    -o /tmp/os-aili-out

ls -la /tmp/os-aili-out/os-aili-0.1.0.pkg
EOF

echo "[build_pkg] Downloading ${PKG_NAME} to ${DIST_DIR}/${PKG_NAME} ..."
scp -o BatchMode=yes "${VM}:/tmp/os-aili-out/${PKG_NAME}" "${DIST_DIR}/${PKG_NAME}"
ls -la "${DIST_DIR}/${PKG_NAME}"
