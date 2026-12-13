#!/bin/sh
set -eu

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIST_DIR="${REPO_ROOT}/dist"

if [ ! -f "${DIST_DIR}/os-aili-0.1.0.pkg" ]; then
    echo "ERROR: ${DIST_DIR}/os-aili-0.1.0.pkg not found. Run tools/build_pkg.sh first."
    exit 1
fi

if command -v pkg >/dev/null 2>&1; then
    pkg repo "${DIST_DIR}"
fi

cat > "${DIST_DIR}/os-aili.conf.sample" <<'EOF'
# Copy to /usr/local/etc/pkg/repos/os-aili.conf
os-aili: {
  url: "https://YOUR_HOST/os-aili/${ABI}",
  mirror_type: "none",
  signature_type: "none",
  enabled: yes,
  priority: 5
}
EOF
echo "[build_repo] Generated ${DIST_DIR}/os-aili.conf.sample"
