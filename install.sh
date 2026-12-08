#!/usr/bin/env bash
# Universal one-line installer for TURBO (Fedora/RHEL/DNF & Debian/Ubuntu/APT)
set -euo pipefail

REPO_BASE="https://aliheidari3650-arch.github.io/turbo"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Please run as root (e.g., curl -fsSL https://raw.githubusercontent.com/aliheidari3650-arch/turbo/main/install.sh | sudo bash)" >&2
  exit 1
fi

if command -v dnf >/dev/null 2>&1; then
  echo "Adding TURBO DNF repository..."
  cat > /etc/yum.repos.d/turbo.repo <<EOF
[turbo]
name=TURBO Speedtest Repository
baseurl=${REPO_BASE}/rpm
enabled=1
gpgcheck=0
repo_gpgcheck=0
EOF
  dnf install -y turbo
elif command -v apt-get >/dev/null 2>&1; then
  echo "Adding TURBO APT repository..."
  echo "deb [trusted=yes] ${REPO_BASE}/deb ./" > /etc/apt/sources.list.d/turbo.list
  apt-get update
  apt-get install -y turbo
else
  echo "Unsupported package manager. Download .rpm or .deb from https://github.com/aliheidari3650-arch/turbo/releases" >&2
  exit 1
fi

echo ""
echo "Installed! Run 'turbo' in your terminal."
