#!/usr/bin/env bash
# Build portable .rpm and .deb packages for turbo into ./dist/
set -euo pipefail

PKG_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$PKG_DIR")"
PKG_NAME="turbo"
VERSION="1.1.0"
RELEASE="1"

DIST_DIR="$ROOT_DIR/dist"
BUILD_DIR="$ROOT_DIR/build"

rm -rf "$BUILD_DIR"
mkdir -p "$DIST_DIR" "$BUILD_DIR"
rm -f "$DIST_DIR"/*.rpm "$DIST_DIR"/*.deb "$DIST_DIR/SHA256SUMS"

chmod 0755 \
  "$ROOT_DIR/bin/ryoku-speedtest" \
  "$ROOT_DIR/bin/turbo-gui" \
  "$PKG_DIR/deb/postinst" \
  "$PKG_DIR/deb/postrm"

# -----------------------------------------------------------------------------
# 1. Build .rpm package
# -----------------------------------------------------------------------------
RPM_TOP="$BUILD_DIR/rpmbuild"
mkdir -p "$RPM_TOP"/{BUILD,BUILDROOT,RPMS,SOURCES,SPECS,SRPMS}

TAR_STAGE="$BUILD_DIR/${PKG_NAME}-${VERSION}"
mkdir -p "$TAR_STAGE/bin" "$TAR_STAGE/assets" "$TAR_STAGE/packaging/desktop"
cp -a "$ROOT_DIR/bin/ryoku-speedtest" "$ROOT_DIR/bin/turbo-gui" "$TAR_STAGE/bin/"
cp -a "$ROOT_DIR/ryoku_speedtest" "$TAR_STAGE/"
cp -a "$ROOT_DIR/assets/turbo.svg" "$TAR_STAGE/assets/"
cp -a "$ROOT_DIR/packaging/desktop/turbo.desktop" "$TAR_STAGE/packaging/desktop/"
cp -a "$ROOT_DIR/LICENSE" "$ROOT_DIR/README.md" "$ROOT_DIR/README.fa.md" "$TAR_STAGE/"
find "$TAR_STAGE" -type d -name '__pycache__' -exec rm -rf {} +

tar -C "$BUILD_DIR" -czf "$RPM_TOP/SOURCES/${PKG_NAME}-${VERSION}.tar.gz" "${PKG_NAME}-${VERSION}"
cp "$PKG_DIR/rpm/${PKG_NAME}.spec" "$RPM_TOP/SPECS/${PKG_NAME}.spec"

rpmbuild -bb \
  --define "_topdir $RPM_TOP" \
  --define "_tmppath ${TMPDIR:-/tmp}" \
  --define "dist %{nil}" \
  "$RPM_TOP/SPECS/${PKG_NAME}.spec"

RPM_FILE="$(find "$RPM_TOP/RPMS" -type f -name '*.rpm' | head -n1)"
cp -f "$RPM_FILE" "$DIST_DIR/"

# -----------------------------------------------------------------------------
# 2. Build .deb package
# -----------------------------------------------------------------------------
DEB_ROOT="$BUILD_DIR/deb-root"
mkdir -p \
  "$DEB_ROOT/DEBIAN" \
  "$DEB_ROOT/usr/bin" \
  "$DEB_ROOT/usr/lib/ryoku-speedtest" \
  "$DEB_ROOT/usr/share/doc/turbo" \
  "$DEB_ROOT/usr/share/applications" \
  "$DEB_ROOT/usr/share/icons/hicolor/scalable/apps"

install -m 0755 "$ROOT_DIR/bin/ryoku-speedtest" "$DEB_ROOT/usr/bin/turbo"
install -m 0755 "$ROOT_DIR/bin/turbo-gui" "$DEB_ROOT/usr/bin/turbo-gui"
ln -sf turbo "$DEB_ROOT/usr/bin/ryoku-speedtest"
cp -a "$ROOT_DIR/ryoku_speedtest" "$DEB_ROOT/usr/lib/ryoku-speedtest/"
find "$DEB_ROOT/usr/lib/ryoku-speedtest" -type d -name '__pycache__' -exec rm -rf {} +

install -m 0644 "$ROOT_DIR/packaging/desktop/turbo.desktop" "$DEB_ROOT/usr/share/applications/turbo.desktop"
install -m 0644 "$ROOT_DIR/assets/turbo.svg" "$DEB_ROOT/usr/share/icons/hicolor/scalable/apps/turbo.svg"
install -m 0644 "$ROOT_DIR/LICENSE" "$DEB_ROOT/usr/share/doc/turbo/LICENSE"
install -m 0644 "$ROOT_DIR/README.md" "$DEB_ROOT/usr/share/doc/turbo/README.md"
install -m 0644 "$ROOT_DIR/README.fa.md" "$DEB_ROOT/usr/share/doc/turbo/README.fa.md"

INSTALLED_SIZE_KB="$(du -sk "$DEB_ROOT" | awk '{print $1}')"
cp "$PKG_DIR/deb/control" "$DEB_ROOT/DEBIAN/control"
printf 'Installed-Size: %s\n' "$INSTALLED_SIZE_KB" >> "$DEB_ROOT/DEBIAN/control"
install -m 0755 "$PKG_DIR/deb/postinst" "$DEB_ROOT/DEBIAN/postinst"
install -m 0755 "$PKG_DIR/deb/postrm" "$DEB_ROOT/DEBIAN/postrm"

DEB_OUT="$DIST_DIR/${PKG_NAME}_${VERSION}-${RELEASE}_all.deb"
dpkg-deb --build --root-owner-group "$DEB_ROOT" "$DEB_OUT"

# -----------------------------------------------------------------------------
# 3. Clean staging & generate checksums
# -----------------------------------------------------------------------------
rm -rf "$BUILD_DIR"
(
  cd "$DIST_DIR"
  sha256sum ./*.rpm ./*.deb > SHA256SUMS
)

echo ""
echo "Build complete:"
ls -lh "$DIST_DIR"
