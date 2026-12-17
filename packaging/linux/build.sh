#!/bin/bash
# Fabrique les paquets .deb et .rpm à partir du dossier produit par PyInstaller.
#   bash packaging/linux/build.sh            (depuis la racine du dépôt, après pyinstaller)
# Résultat dans packaging/out/ :
#   zebu-theme-studio_<version>_amd64.deb   zebu-theme-studio-<version>-1.x86_64.rpm
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
VERSION=$(python3 -c "import re;print(re.search(r'VERSION = \"(.+)\"', open('$ROOT/studio/__init__.py').read())[1])")
DIST=${DIST:-$ROOT/dist/zebu-theme-studio}
OUT=$ROOT/packaging/out
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$OUT"
[ -x "$DIST/zebu-theme-studio" ] || { echo "Lancer d'abord : pyinstaller packaging/zebu-theme-studio.spec"; exit 1; }

# arborescence commune : /opt/zebu-theme-studio, lien dans /usr/bin, raccourci, icônes
stage() {   # $1 = dossier, $2 = format (deb ou rpm)
    local S=$1
    mkdir -p "$S/opt" "$S/usr/bin" "$S/usr/share/applications"
    cp -a "$DIST" "$S/opt/zebu-theme-studio"
    echo "$2" > "$S/opt/zebu-theme-studio/package-format"         # lu par la mise à jour automatique
    ln -s /opt/zebu-theme-studio/zebu-theme-studio "$S/usr/bin/zebu-theme-studio"
    install -m 644 "$ROOT/packaging/linux/zebu-theme-studio.desktop" "$S/usr/share/applications/"
    for size in 48 64 128 256 512; do
        mkdir -p "$S/usr/share/icons/hicolor/${size}x${size}/apps"
        python3 - "$ROOT/packaging/icon-512.png" "$S/usr/share/icons/hicolor/${size}x${size}/apps/zebu-theme-studio.png" "$size" <<'PY'
import sys
from PIL import Image
Image.open(sys.argv[1]).resize((int(sys.argv[3]),) * 2, Image.LANCZOS).save(sys.argv[2])
PY
    done
    install -D -m 644 "$ROOT/LICENSE" "$S/usr/share/doc/zebu-theme-studio/copyright"
}

# ------------------------------------------------------------------ .deb
D=$WORK/deb
stage "$D" deb
mkdir -p "$D/DEBIAN"
SIZE=$(du -sk "$D" | cut -f1)
cat > "$D/DEBIAN/control" <<EOF
Package: zebu-theme-studio
Version: $VERSION
Section: graphics
Priority: optional
Architecture: amd64
Installed-Size: $SIZE
Depends: libc6 (>= 2.31), libegl1, libgl1, libfontconfig1, libfreetype6, libxkbcommon0, libxkbcommon-x11-0, libxcb-cursor0, libxcb-icccm4, libxcb-keysyms1, libxcb-shape0, libxcb-xinerama0, libxcb-randr0, libxcb-render-util0, libxcb-image0, libdbus-1-3, libglib2.0-0
Recommends: pkexec | policykit-1
Maintainer: Luigi Laplace <slauto08@gmail.com>
Homepage: https://github.com/Luigi084/ZEBU-Theme-Studio
Description: Create, try and publish themes for ZEBU Screen
 Desktop editor for ZEBU Screen themes (Klipper touch screen), with a live
 preview of the real screen connected to a simulated printer.
EOF
cat > "$D/DEBIAN/postinst" <<'EOF'
#!/bin/sh
command -v update-desktop-database >/dev/null && update-desktop-database -q /usr/share/applications || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -f /usr/share/icons/hicolor || true
EOF
chmod 755 "$D/DEBIAN/postinst"
dpkg-deb --root-owner-group -Zxz --build "$D" "$OUT/zebu-theme-studio_${VERSION}_amd64.deb"

# ------------------------------------------------------------------ .rpm
R=$WORK/rpm
mkdir -p "$R"/{BUILD,RPMS,SOURCES,SPECS,SRPMS}
stage "$R/root" rpm
cat > "$R/SPECS/zebu-theme-studio.spec" <<EOF
Name:           zebu-theme-studio
Version:        $VERSION
Release:        1
Summary:        Create, try and publish themes for ZEBU Screen
License:        GPL-3.0-only
URL:            https://github.com/Luigi084/ZEBU-Theme-Studio
BuildArch:      x86_64
# l'application embarque Python et Qt : ne pas lui chercher de dépendances internes
AutoReqProv:    no
Requires:       glibc >= 2.31, mesa-libEGL, mesa-libGL, fontconfig, freetype, libxkbcommon, libxkbcommon-x11, xcb-util-cursor, xcb-util-wm, xcb-util-keysyms, xcb-util-image, xcb-util-renderutil, dbus-libs, glib2
Recommends:     polkit

%global __os_install_post %{nil}
%global debug_package %{nil}
%global _build_id_links none

%description
Desktop editor for ZEBU Screen themes (Klipper touch screen), with a live
preview of the real screen connected to a simulated printer.

%install
cp -a $R/root/. %{buildroot}/

%post
update-desktop-database -q /usr/share/applications >/dev/null 2>&1 || :
gtk-update-icon-cache -q -f /usr/share/icons/hicolor >/dev/null 2>&1 || :

%files
/opt/zebu-theme-studio
/usr/bin/zebu-theme-studio
/usr/share/applications/zebu-theme-studio.desktop
/usr/share/icons/hicolor/*/apps/zebu-theme-studio.png
%license /usr/share/doc/zebu-theme-studio/copyright
EOF
rm -f "$OUT"/*.rpm
rpmbuild --quiet --define "_topdir $R" --define "_binary_payload w9.xzdio" -bb "$R/SPECS/zebu-theme-studio.spec"
cp "$R"/RPMS/x86_64/*.rpm "$OUT/"
ls -la "$OUT"
