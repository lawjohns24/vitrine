#!/usr/bin/env bash
# Builds a Debian package of Vitrine: packaging/build-deb.sh [-o OUTDIR]   (default OUTDIR: dist/)
#
# The package holds only Vitrine's own files. PySide6 is installed into a private virtualenv (/usr/lib/vitrine/venv) when the package is
# configured, because that is the Qt version Vitrine is tested with; the system's own Python packages are left alone.
set -eu

here=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
out=$here/dist
while getopts o:h opt; do
  case $opt in
    o) out=$(readlink -m "$OPTARG") ;;
    *) echo "Usage: $0 [-o OUTDIR]" >&2; exit 2 ;;
  esac
done

command -v dpkg-deb >/dev/null || { echo "dpkg-deb is needed (Debian, Ubuntu, Linux Mint)." >&2; exit 1; }
version=$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' "$here/vitrine/_version.py")
[ -n "$version" ] || { echo "cannot read the version from vitrine/_version.py" >&2; exit 1; }
maintainer=${VITRINE_MAINTAINER:-Vitrine <vitrine@localhost>}

stage=$(mktemp -d); trap 'rm -rf "$stage"' EXIT
root=$stage/vitrine_${version}_all
install -d "$root/DEBIAN" "$root/usr/lib/vitrine" "$root/usr/bin" "$root/usr/share/applications" \
           "$root/usr/share/icons/hicolor/scalable/apps" "$root/usr/share/doc/vitrine"

tar -C "$here" --exclude=__pycache__ --exclude='*.pyc' -cf - vitrine requirements.txt | tar -C "$root/usr/lib/vitrine" -xf -
install -m 644 "$here/assets/vitrine.svg" "$root/usr/share/icons/hicolor/scalable/apps/vitrine.svg"
install -m 644 "$here/README.md" "$root/usr/share/doc/vitrine/README.md"
install -m 644 "$here/LICENSE" "$root/usr/share/doc/vitrine/copyright"
install -m 644 "$here/CHANGELOG.md" "$root/usr/share/doc/vitrine/changelog"

cat >"$root/usr/bin/vitrine" <<'EOF'
#!/bin/sh
PYTHONPATH=/usr/lib/vitrine exec /usr/lib/vitrine/venv/bin/python -m vitrine "$@"
EOF

cat >"$root/usr/share/applications/vitrine.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Vitrine
Comment=Install, view and control QEMU virtual machines
Exec=vitrine
Icon=vitrine
Terminal=false
Categories=Office;
Keywords=vm;qemu;virtual machine;macos;macbox;kvm;
StartupWMClass=vitrine
EOF

cat >"$root/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
LIB=${VITRINE_LIB:-/usr/lib/vitrine}
if [ "$1" = configure ]; then
  python3 -m venv "$LIB/venv" &&
  "$LIB/venv/bin/pip" install --disable-pip-version-check -q -r "$LIB/requirements.txt" || {
    echo "Vitrine could not install PySide6 (it is downloaded from PyPI). Check the network, then run: sudo dpkg --configure vitrine" >&2
    exit 1
  }
fi
exit 0
EOF

cat >"$root/DEBIAN/postrm" <<'EOF'
#!/bin/sh
set -e
LIB=${VITRINE_LIB:-/usr/lib/vitrine}
case "$1" in remove|purge) rm -rf "$LIB" ;; esac   # the virtualenv postinst made is not in the package's file list
exit 0
EOF

cat >"$root/DEBIAN/control" <<EOF
Package: vitrine
Version: $version
Architecture: all
Maintainer: $maintainer
Section: utils
Priority: optional
Homepage: https://github.com/lawjohns24/vitrine
Depends: python3 (>= 3.10), python3-venv, libgl1, libegl1, libxkbcommon-x11-0, libfontconfig1, libdbus-1-3, libglib2.0-0, libx11-xcb1, libxcb-cursor0, libxcb-icccm4,
 libxcb-image0, libxcb-keysyms1, libxcb-randr0, libxcb-render0, libxcb-render-util0, libxcb-shape0, libxcb-shm0, libxcb-sync1, libxcb-util1, libxcb-xfixes0, libxcb-xkb1
Recommends: qemu-system-x86, qemu-utils, ovmf, swtpm, openssh-client
Suggests: libvirt-clients, pulseaudio-utils, git
Description: Install, view and control QEMU virtual machines
 Vitrine is a native desktop app for QEMU virtual machines: create VMs, start
 and stop them, watch their screens and type into them, without a web browser.
 It also manages the macbox project's macOS VMs.
EOF
printf 'Installed-Size: %s\n' "$(du -sk "$root/usr" | cut -f1)" >>"$root/DEBIAN/control"

chmod -R go-w "$root"; chmod -R a+rX "$root"
chmod 755 "$root/usr/bin/vitrine" "$root/DEBIAN/postinst" "$root/DEBIAN/postrm"
mkdir -p "$out"
dpkg-deb --root-owner-group --build "$root" "$out/" >/dev/null
echo "$out/vitrine_${version}_all.deb"
