#!/usr/bin/env bash
# Vitrine setup: checks what is needed, asks a few questions, then installs with a progress bar.
#
# It works from a clone of the repository, or on its own: run by itself (or piped from curl) it downloads just the files Vitrine needs.
set -u -o pipefail
export GIT_TERMINAL_PROMPT=0   # a private repository must work through ssh keys or a credential helper; never wait for a prompt the progress bar hides

# Where a standalone run downloads Vitrine from (override with --repo or VITRINE_REPO, for a fork or a mirror).
DEFAULT_REPO="https://github.com/lawjohns24/vitrine.git"

usage() {
  cat <<'EOF'
Usage: ./setup.sh [-d DIR] [--repo URL] [-y] [-v] [-h]

Checks what Vitrine needs, asks a few questions (every one has a default), then installs it.
Run from a clone it installs that copy; run on its own it downloads Vitrine first (needs git).

  -d, --dir DIR   install folder (default: ~/apps/vitrine)
  --repo URL      where to download Vitrine from, when run on its own (default: https://github.com/lawjohns24/vitrine.git)
  -y, --yes       do not ask anything: use the defaults (and DIR from -d)
  -v, --verbose   show all output instead of a progress bar
  -h, --help      this text

The full output of every step is also kept in ~/.cache/vitrine/setup.log
EOF
}

VERBOSE=0 YES=0 DEST='' REPO=${VITRINE_REPO:-$DEFAULT_REPO}
while [ $# -gt 0 ]; do
  case $1 in
    -v|--verbose) VERBOSE=1 ;;
    -y|--yes) YES=1 ;;
    --repo) [ $# -ge 2 ] || { echo "--repo needs a URL" >&2; exit 2; }; REPO=$2; shift ;;
    -d|--dir) [ $# -ge 2 ] || { echo "-d needs a folder" >&2; exit 2; }; DEST=$2; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

# Where is the source? Next to this script (a clone), or nowhere (run alone, or piped from curl): then it is downloaded.
SRC='' STANDALONE=1 FROM_PIPE=0
[ -f "$0" ] || FROM_PIPE=1
if [ $FROM_PIPE = 0 ]; then
  SRC=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
  [ -f "$SRC/vitrine/__main__.py" ] && STANDALONE=0
fi
if [ $STANDALONE = 1 ] && [ -z "$REPO" ]; then
  echo "This script is on its own, so it needs to know where to download Vitrine from: pass --repo URL (or set VITRINE_REPO)." >&2
  exit 2
fi
LOG=${XDG_CACHE_HOME:-$HOME/.cache}/vitrine/setup.log
mkdir -p "$(dirname "$LOG")" && printf 'Vitrine setup %s\n' "$(date)" >"$LOG" || { echo "cannot write $LOG" >&2; exit 1; }

IS_TTY=0; [ -t 1 ] && IS_TTY=1
if [ "$IS_TTY" = 1 ] && [ -z "${NO_COLOR:-}" ]; then
  B=$'\033[1m' G=$'\033[32m' R=$'\033[31m' Y=$'\033[33m' D=$'\033[2m' N=$'\033[0m'
else
  B='' G='' R='' Y='' D='' N=''
fi

have() { command -v "$1" >/dev/null 2>&1; }

# ---------------------------------------------------------------- questions
IN=/dev/stdin
if [ ! -t 0 ] && (: </dev/tty) 2>/dev/null; then IN=/dev/tty; fi          # piped from curl: the terminal, not the script, answers
if [ "$FROM_PIPE" = 1 ] && [ "$IN" != /dev/tty ] && [ "$YES" = 0 ]; then YES=1; echo "No terminal to ask on: using the defaults."; fi

ask() {  # ask "question" Y|N  -> exit status 0 for yes; the default is used with -y and at the end of input
  local def=$2 ans='' hint='Y/n'
  [ "$def" = N ] && hint='y/N'
  if [ "$YES" = 0 ]; then printf '%s [%s] ' "$1" "$hint"; read -r ans <"$IN" || { ans=; echo; }; fi
  case ${ans:-$def} in [Yy]*) return 0 ;; *) return 1 ;; esac
}

ask_text() {  # ask_text "question" default -> $REPLY
  local shown=${2/#"$HOME"/'~'}
  REPLY=$2
  if [ "$YES" = 0 ]; then printf '%s [%s] ' "$1" "$shown"; read -r REPLY <"$IN" || { REPLY=; echo; }; fi
  REPLY=${REPLY:-$2}
  REPLY=${REPLY/#\~/$HOME}
  case $REPLY in /*) ;; *) REPLY=$PWD/$REPLY ;; esac
}

# ---------------------------------------------------------------- the package manager
PM=none
if have apt-get; then PM=apt; elif have dnf; then PM=dnf; elif have yum; then PM=yum; elif have pacman; then PM=pacman; fi
OSID=$(. /etc/os-release 2>/dev/null && echo "${ID:-}")

# What to install, by package manager. The keys are what Vitrine needs; vitrine/host.py keeps a matching table for the app's own hints.
pkgname() {  # pkgname KEY -> the package that provides it here (empty: nothing to install)
  local pm=$PM el=0
  [ "$pm" = yum ] && pm=dnf
  case $OSID in rhel|centos|rocky|almalinux|ol) el=1 ;; esac   # Red Hat and its rebuilds: qemu-kvm, and a default Python that is too old
  case $pm:$1 in
    apt:python) echo python3 ;;
    dnf:python) if [ $el = 1 ]; then echo python3.12; else echo python3; fi ;;
    pacman:python) echo python ;;
    apt:venv) echo python3-venv ;;
    dnf:venv) echo python3-pip ;;
    pacman:venv) echo python ;;
    apt:qtlibs) echo libgl1 libegl1 libxkbcommon-x11-0 libfontconfig1 libdbus-1-3 libglib2.0-0 libx11-xcb1 libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 libxcb-render0 libxcb-render-util0 libxcb-shape0 libxcb-shm0 libxcb-sync1 libxcb-util1 libxcb-xfixes0 libxcb-xkb1 ;;
    dnf:qtlibs) echo mesa-libGL mesa-libEGL libxkbcommon-x11 fontconfig dbus-libs glib2 libX11-xcb libxcb xcb-util xcb-util-cursor xcb-util-image xcb-util-keysyms xcb-util-renderutil xcb-util-wm ;;
    pacman:qtlibs) echo libglvnd mesa libxkbcommon-x11 fontconfig dbus glib2 libx11 libxcb xcb-util xcb-util-cursor xcb-util-image xcb-util-keysyms xcb-util-renderutil xcb-util-wm ;;
    apt:qemu|pacman:qemu) echo qemu-system-x86 ;;
    dnf:qemu) if [ $el = 1 ]; then echo qemu-kvm; else echo qemu-system-x86-core; fi ;;
    apt:qemu-img) echo qemu-utils ;;
    dnf:qemu-img|pacman:qemu-img) echo qemu-img ;;
    apt:ssh) echo openssh-client ;;
    dnf:ssh) echo openssh-clients ;;
    pacman:ssh) echo openssh ;;
    apt:ovmf) echo ovmf ;;
    dnf:ovmf|pacman:ovmf) echo edk2-ovmf ;;
    *:swtpm) [ "$pm" = none ] || echo swtpm ;;
    apt:virsh) echo libvirt-clients ;;
    dnf:virsh) echo libvirt-client ;;
    pacman:virsh) echo libvirt ;;
    apt:pactl|dnf:pactl) echo pulseaudio-utils ;;
    pacman:pactl) echo libpulse ;;
    *:git) [ "$pm" = none ] || echo git ;;
  esac
}

desc() {
  case $1 in
    python) echo "Python 3.10 or newer" ;;
    venv) echo "Python virtual environments" ;;
    qtlibs) echo "the system libraries Qt needs: X11, OpenGL, fonts" ;;
    qemu) echo "run x86 VMs" ;;
    qemu-img) echo "make VM disks (qemu-img)" ;;
    ssh) echo "stop VMs, clipboard and files over ssh" ;;
    ovmf) echo "UEFI VMs (Windows 11, modern Linux)" ;;
    swtpm) echo "a TPM, for Windows 11" ;;
    virsh) echo "import libvirt VMs (virsh)" ;;
    pactl) echo "mute a VM on this computer (pactl)" ;;
    git) echo "download and update Vitrine, macOS VMs" ;;
  esac
}

show_wanted() {  # show_wanted KEY... : the package names, or what each is for when this computer's package manager is not one we know
  local k n
  for k in "$@"; do
    n=$(pkgname "$k" | tr '\n' ' ')
    if [ -n "$n" ]; then printf '    - %s(%s)\n' "$n" "$(desc "$k")"; else printf '    - %s\n' "$(desc "$k")"; fi
  done
}

pick_python() {  # pick_python [venv] -> the first Python 3.10+ (with venv and ensurepip when asked), found by name
  local p mods=sys
  [ "${1:-}" = venv ] && mods='sys, venv, ensurepip'
  for p in python3 python3.13 python3.12 python3.11 python3.10; do
    if have "$p" && "$p" -c "import $mods; sys.exit(sys.version_info < (3, 10))" 2>/dev/null; then echo "$p"; return 0; fi
  done
  return 1
}

# ---------------------------------------------------------------- dependency check
NEED=() REQ=() OPT=() KVM_FIX=0
report() {  # report ok|req|rec|opt|warn|info "text" [key]
  local tag
  case $1 in
    ok)   tag="${G}[ ok ]$N" ;;
    req)  tag="${R}[miss]$N"; REQ+=("$3"); NEED+=("$3") ;;
    rec)  tag="${Y}[miss]$N"; NEED+=("$3") ;;
    opt)  tag="${D}[ -- ]$N"; OPT+=("$3") ;;
    warn) tag="${Y}[ !! ]$N" ;;
    *)    tag="${D}[ -- ]$N" ;;
  esac
  printf '  %s %s\n' "$tag" "$2"
}

echo "${B}Checking this computer${N}"
[ "$(uname -s)" = Linux ] || { echo "Vitrine needs Linux." >&2; exit 1; }
[ "$(uname -m)" = x86_64 ] || report warn "CPU is $(uname -m): only x86-64 has been tested"
[ "$PM" = none ] && report warn "no apt, dnf, yum or pacman found: missing tools will be listed, not installed"

if py=$(pick_python); then report ok "Python $("$py" -c 'import platform; print(platform.python_version())')"; else report req "Python 3.10 or newer" python; fi
if pick_python venv >/dev/null; then report ok "Python venv module"; else report req "Python venv module" venv; fi

ld=$( (/sbin/ldconfig -p || /usr/sbin/ldconfig -p || ldconfig -p) 2>/dev/null )
qt_missing=''   # the libraries Qt's X11 plugin loads, by soname (ldd on the plugin lists them)
for lib in libGL.so.1 libEGL.so.1 libxkbcommon.so.0 libxkbcommon-x11.so.0 libfontconfig.so.1 libdbus-1.so.3 libglib-2.0.so.0 libX11-xcb.so.1 libxcb-cursor.so.0 libxcb-icccm.so.4 \
           libxcb-image.so.0 libxcb-keysyms.so.1 libxcb-randr.so.0 libxcb-render.so.0 libxcb-render-util.so.0 libxcb-shape.so.0 libxcb-shm.so.0 libxcb-sync.so.1 libxcb-util.so.1 \
           libxcb-xfixes.so.0 libxcb-xkb.so.1; do
  case $ld in *"$lib"*) ;; *) qt_missing="$qt_missing $lib" ;; esac
done
if [ -z "$qt_missing" ]; then report ok "Qt's system libraries (X11, OpenGL, fonts)"; else report rec "Qt's system libraries (X11, OpenGL, fonts): missing$qt_missing" qtlibs; fi
if have qemu-system-x86_64 || [ -x /usr/libexec/qemu-kvm ]; then report ok "QEMU (qemu-system-x86_64)"; else report rec "QEMU (qemu-system-x86_64)" qemu; fi
have qemu-img && report ok "qemu-img" || report rec "qemu-img" qemu-img
have ssh && report ok "ssh" || report rec "ssh" ssh
ovmf=0
for f in /usr/share/OVMF/OVMF_CODE*.fd /usr/share/edk2/ovmf/OVMF_CODE*.fd /usr/share/edk2/x64/OVMF_CODE*.fd /usr/share/edk2-ovmf/x64/OVMF_CODE*.fd; do [ -e "$f" ] && ovmf=1; done
[ $ovmf = 1 ] && report ok "UEFI firmware (OVMF)" || report rec "UEFI firmware (OVMF)" ovmf
have swtpm && report ok "swtpm (TPM)" || report rec "swtpm (TPM)" swtpm
if [ -r /dev/kvm ] && [ -w /dev/kvm ]; then
  report ok "KVM (fast VMs)"
elif [ -e /dev/kvm ]; then
  KVM_FIX=1; report warn "KVM is there but you cannot use it yet (you are not in the kvm group)"
else
  report warn "no /dev/kvm: VMs would be emulated, which is slow (turn on virtualisation in the BIOS)"
fi
have virsh && report ok "virsh (libvirt)" || report opt "virsh (libvirt), to import libvirt VMs" virsh
have pactl && report ok "pactl (PulseAudio / PipeWire)" || report opt "pactl, to mute a VM on this computer" pactl
if have git; then report ok "git"; elif [ $STANDALONE = 1 ]; then report req "git (to download Vitrine)" git; else report opt "git, to update Vitrine and for macOS VMs" git; fi
if have macbox || [ -d "$HOME/macbox" ]; then report ok "macbox (for macOS VMs)"; else report info "macbox not found: only needed for macOS VMs (see the README)"; fi

# ---------------------------------------------------------------- questions
SUDO=sudo; CAN_ROOT=1
if [ "$(id -u)" -eq 0 ]; then SUDO=; elif ! have sudo; then CAN_ROOT=0; fi
case $PM in apt) PM_SUDO="sudo apt" ;; dnf) PM_SUDO="sudo dnf" ;; yum) PM_SUDO="sudo yum" ;; pacman) PM_SUDO="sudo pacman" ;; *) PM_SUDO= ;; esac
CAN_INSTALL=0; [ "$PM" != none ] && [ $CAN_ROOT = 1 ] && CAN_INSTALL=1
echo; echo "${B}Setup${N}"
if [ -n "$DEST" ]; then case $DEST in /*) ;; *) DEST=$PWD/$DEST ;; esac; else ask_text "Install folder?" "$HOME/apps/vitrine"; DEST=$REPLY; fi
DEST=${DEST%/}
case $DEST in *[\"\\\$\`]*) echo "The folder name may not contain \" \\ \$ or a backtick." >&2; exit 1 ;; esac
IN_PLACE=0
if [ $STANDALONE = 1 ]; then
  if [ -n "$(ls -A "$DEST" 2>/dev/null)" ]; then
    [ -d "$DEST/.git" ] && [ -f "$DEST/vitrine/__main__.py" ] || { echo "$DEST already has files that are not a Vitrine checkout. Pick another folder." >&2; exit 1; }
    ask "$DEST already has Vitrine. Update it in place (its .venv is kept)?" Y || { echo "Nothing changed."; exit 0; }
  fi
else
SRC_REAL=$(readlink -f "$SRC"); DEST_REAL=$(readlink -m "$DEST")
if [ "$DEST_REAL" = "$SRC_REAL" ]; then
  IN_PLACE=1
else
  case $DEST_REAL/ in "$SRC_REAL"/*) echo "The install folder cannot be inside the folder this script is in." >&2; exit 1 ;; esac
  case $SRC_REAL/ in "$DEST_REAL"/*) echo "The install folder cannot contain the folder this script is in." >&2; exit 1 ;; esac
  if [ -n "$(ls -A "$DEST" 2>/dev/null)" ]; then
    ask "$DEST already has files. Update it in place (its .venv is kept)?" Y || { echo "Nothing changed."; exit 0; }
  fi
fi
fi

INSTALL_KEYS=()
if [ ${#NEED[@]} -gt 0 ]; then
  echo "  Missing and wanted:"; show_wanted "${NEED[@]}"
  if [ $CAN_INSTALL = 1 ]; then
    ask "Install them with $PM_SUDO?" Y && INSTALL_KEYS+=("${NEED[@]}")
  else
    echo "  Install these with your package manager."
  fi
fi
for k in "${REQ[@]}"; do
  case " ${INSTALL_KEYS[*]} " in *" $k "*) ;; *) echo "${R}Cannot continue without: $(desc "$k").${N}" >&2; exit 1 ;; esac
done
if [ ${#OPT[@]} -gt 0 ] && [ $CAN_INSTALL = 1 ]; then
  echo "  Optional:"; show_wanted "${OPT[@]}"
  ask "Install these too?" N && INSTALL_KEYS+=("${OPT[@]}")
fi
INSTALL_PKGS=()   # the names for this package manager, each once
for k in "${INSTALL_KEYS[@]}"; do
  for n in $(pkgname "$k"); do case " ${INSTALL_PKGS[*]} " in *" $n "*) ;; *) INSTALL_PKGS+=("$n") ;; esac; done
done
DO_KVM=0
if [ $KVM_FIX = 1 ] && [ $CAN_ROOT = 1 ]; then ask "Add $(id -un) to the kvm group, for fast VMs (needs sudo; log out and in afterwards)?" Y && DO_KVM=1; fi
DO_MENU=0; ask "Add Vitrine to the application menu (Office)?" Y && DO_MENU=1
DO_LINK=0; ask "Put a 'vitrine' command in ~/.local/bin?" Y && DO_LINK=1

echo; echo "${B}Ready:${N} install in $DEST$([ $IN_PLACE = 1 ] && echo ' (this folder)')$([ $STANDALONE = 1 ] && echo ", downloaded from $REPO")"
ask "Continue?" Y || { echo "Nothing changed."; exit 0; }

# ---------------------------------------------------------------- steps
s_packages() {
  case $PM in
    apt) $SUDO apt-get update || true; $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y "${INSTALL_PKGS[@]}" ;;
    dnf|yum) $SUDO "$PM" install -y "${INSTALL_PKGS[@]}" ;;
    pacman) $SUDO pacman -S --needed --noconfirm "${INSTALL_PKGS[@]}" || { echo "pacman failed. If its package database is out of date, run 'sudo pacman -Syu', then run this script again."; return 1; } ;;
  esac
}
s_kvm() { $SUDO usermod -aG kvm "$(id -un)"; }
s_fetch() {  # only what Vitrine needs (a sparse checkout: no tests or docs); a later run pulls the changes
  if [ -d "$DEST/.git" ]; then git -C "$DEST" pull --ff-only; return; fi
  mkdir -p "$(dirname "$DEST")" || return
  { git clone --sparse "$REPO" "$DEST" || git clone "$REPO" "$DEST"; } && { git -C "$DEST" sparse-checkout set vitrine bin assets || true; }
}
s_copy() { mkdir -p "$DEST" && tar -C "$SRC" --exclude=./.venv --exclude=__pycache__ --exclude='*.pyc' -cf - . | tar -C "$DEST" -xf -; }   # with its .git, so it can update itself
s_venv() { "$(pick_python venv)" -m venv "$DEST/.venv"; }
s_pip() { "$DEST/.venv/bin/pip" install --disable-pip-version-check -r "$DEST/requirements.txt"; }
s_check() {
  chmod +x "$DEST/bin/vitrine" && QT_QPA_PLATFORM=offscreen PYTHONPATH="$DEST" "$DEST/.venv/bin/python" -c 'import PySide6.QtWidgets, vitrine; print("Vitrine imports fine")' || return
  # the X11 plugin needs more system libraries than importing Qt does
  local qt gone
  qt=$("$DEST/.venv/bin/python" -c 'import os, PySide6; print(os.path.dirname(PySide6.__file__))') || return
  if have ldd && [ -f "$qt/Qt/plugins/platforms/libqxcb.so" ]; then
    gone=$(ldd "$qt/Qt/plugins/platforms/libqxcb.so" 2>&1 | awk '/not found/ {printf "%s ", $1}')
    [ -z "$gone" ] || { echo "Qt's X11 plugin is missing these system libraries: $gone"; return 1; }
    echo "Qt's X11 plugin finds all its libraries"
  fi
}
s_menu() {
  local d="$HOME/.local/share/applications"
  mkdir -p "$d" && cat >"$d/vitrine.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Vitrine
Comment=Install, view and control QEMU virtual machines
Exec="$DEST/bin/vitrine"
Path=$DEST
Icon=$DEST/assets/vitrine.svg
Terminal=false
Categories=Office;
Keywords=vm;qemu;virtual machine;macos;macbox;kvm;
StartupWMClass=vitrine
EOF
  ! have update-desktop-database || update-desktop-database "$d" || true
}
s_link() { mkdir -p "$HOME/.local/bin" && ln -sf "$DEST/bin/vitrine" "$HOME/.local/bin/vitrine"; }

STEPS=()
[ ${#INSTALL_PKGS[@]} -gt 0 ] && STEPS+=("Installing packages|s_packages")
[ $DO_KVM = 1 ] && STEPS+=("Adding you to the kvm group|s_kvm")
[ $STANDALONE = 1 ] && STEPS+=("Downloading Vitrine|s_fetch")
[ $STANDALONE = 0 ] && [ $IN_PLACE = 0 ] && STEPS+=("Copying Vitrine to $DEST|s_copy")
STEPS+=("Creating the Python environment|s_venv" "Installing PySide6 (Qt)|s_pip" "Checking that Vitrine starts|s_check")
[ $DO_MENU = 1 ] && STEPS+=("Adding the menu entry|s_menu")
[ $DO_LINK = 1 ] && STEPS+=("Adding the vitrine command|s_link")

bar() {  # bar percent label
  local w=30 f=$(( $1 * 30 / 100 )) full empty
  if [ "$IS_TTY" = 1 ]; then
    printf -v full '%*s' "$f" ''; printf -v empty '%*s' $(( w - f )) ''
    printf '\r\033[K[%s%s] %3d%%  %s' "${full// /#}" "${empty// /-}" "$1" "$2"
  else
    printf '[%3d%%] %s\n' "$1" "$2"
  fi
}

fail() {
  [ "$IS_TTY" = 1 ] && [ "$VERBOSE" = 0 ] && echo
  echo "${R}Failed:${N} $1" >&2
  [ "$VERBOSE" = 0 ] && { echo "Last lines of the output:" >&2; tail -n 15 "$LOG" | sed 's/^/    /' >&2; }
  echo "Full output: $LOG (run again with -v to see it as it happens)" >&2
  exit 1
}

if [ ${#INSTALL_PKGS[@]} -gt 0 ] || [ $DO_KVM = 1 ]; then
  if [ -n "$SUDO" ]; then echo; echo "Administrator rights are needed for the packages / the kvm group."; $SUDO -v || fail "sudo"; fi
fi

echo
n=${#STEPS[@]}; i=0
for s in "${STEPS[@]}"; do
  label=${s%%|*}; fn=${s#*|}
  printf '### %s\n' "$label" >>"$LOG"
  if [ "$VERBOSE" = 1 ]; then
    printf '\n%s==> [%3d%%] %s%s\n' "$B" $(( i * 100 / n )) "$label" "$N"
    "$fn" 2>&1 | tee -a "$LOG"; rc=${PIPESTATUS[0]}
  else
    bar $(( i * 100 / n )) "$label"
    "$fn" >>"$LOG" 2>&1; rc=$?
  fi
  [ "$rc" -eq 0 ] || fail "$label"
  i=$(( i + 1 ))
done
if [ "$VERBOSE" = 1 ]; then printf '\n'; else bar 100 "Done"; [ "$IS_TTY" = 1 ] && echo; fi

# ---------------------------------------------------------------- done
echo
echo "${G}Vitrine is installed in $DEST${N}"
echo "  Start it:   $DEST/bin/vitrine"
[ $DO_LINK = 1 ] && { echo "  or:         vitrine"; case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) echo "              (add ~/.local/bin to your PATH first)" ;; esac; }
[ $DO_MENU = 1 ] && echo "  Menu:       Office > Vitrine"
[ $DO_KVM = 1 ] && echo "  ${Y}Log out and in again${N} so the kvm group takes effect."
echo "  Update:     Help > Check for updates in Vitrine, or run $DEST/setup.sh again"
echo "  Log:        $LOG"
