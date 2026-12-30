# Vitrine

![Vitrine showing a running Linux VM: the VM list on the left, the guest screen with its quick action bar, and the disk, CD, USB and network icons in the status bar](docs/screenshot.png)

[![CI](https://github.com/lawjohns24/vitrine/actions/workflows/ci.yml/badge.svg)](https://github.com/lawjohns24/vitrine/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE) ![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue) ![Linux](https://img.shields.io/badge/platform-Linux-lightgrey)

Vitrine is a native desktop app for **managing QEMU virtual machines**: install an OS, start and stop VMs, watch their screens and type into them,
all from one window. It was built to manage QEMU VMs and the [**macbox**](https://github.com/0xdaniell/macbox) project's macOS VM
**without a web browser as the front end**. macbox serves the Mac's screen to a browser tab; Vitrine talks to QEMU directly instead
(frames from QMP `screendump`, input through QMP `input-send-event`), so there is no browser, no web stream and no video encoding in between.

- **Any QEMU VM works.** A VM needs only a QMP socket. Vitrine can also create VMs itself (Linux, Windows 10/11, BSD and others), find the ones already on your machine, and import them.
- **macbox's macOS VM is a first-class VM.** It is found automatically, and extra macOS VMs can be added as completely separate macbox installs.
- **Optional sound patch for macbox VMs.** [`vitrine/data/macbox-audio.patch`](vitrine/data/macbox-audio.patch) turns on sound in macbox's macOS VMs (see [Sound for macbox VMs](#sound-for-macbox-vms)). It is not part of macbox and macbox does not support it.

Vitrine is its own project. It is not part of macbox, and it never sends anything to it or to anyone else.

Project page and source: https://github.com/lawjohns24/vitrine · Report a problem: https://github.com/lawjohns24/vitrine/issues

## Contents
- [Requirements](#requirements)
- [Install](#install): [easy setup](#easy-setup-recommended), [manual](#manual-setup) or a [package](#packages)
- [Run it](#run-it)
- [First steps](#first-steps)
- [macbox (macOS VMs)](#macbox-macos-vms)
- [Sound for macbox VMs](#sound-for-macbox-vms)
- [Updates](#updates)
- [What it does](#what-it-does)
- [Config and files](#config-and-files)
- [Troubleshooting](#troubleshooting)
- [Project layout and tests](#project-layout-and-tests)
- [Contributing, security and license](#contributing-security-and-license)

## Requirements

Developed and tested on **Linux Mint 22 (Ubuntu 24.04 base), X11, Python 3.12, QEMU 8.2, PySide6 6.12**. `setup.sh` also installs and starts Vitrine on **Fedora** and **Rocky Linux 9** (Red Hat family, `dnf`) and **Arch Linux** (`pacman`); that was checked in containers, so KVM, a real desktop session and running VMs were only tried on Mint. Other distributions need the same tools under their own package names.
Wayland sessions have not been tested.

| What | Needed for | Notes |
|---|---|---|
| Linux, x86-64 | everything | |
| Python 3.10 or newer, with `venv` | the app | CI runs 3.10 and 3.12 |
| PySide6 (Qt 6) | the app | installed into the project's virtual environment by `requirements.txt` |
| `qemu-system-x86` (Fedora: `qemu-system-x86-core`; Red Hat, Rocky, Alma: `qemu-kvm`) | creating and starting x86 VMs | not needed if you only attach to VMs that something else runs |
| `qemu-utils` (`qemu-img`) | creating disks | |
| KVM (`/dev/kvm`, your user in the `kvm` group) | fast VMs | without it QEMU emulates (slow); Vitrine falls back to that |
| `ovmf` | UEFI VMs (Windows 11, modern Linux) | |
| `swtpm` | a TPM (Windows 11) | |
| `openssh-client` | stop, clipboard and file transfer for VMs that have an ssh host | |
| `pulseaudio-utils` (`pactl`) | muting a VM on the host | optional |
| `libvirt-clients` (`virsh`) | importing libvirt domains | optional |
| Qt's system libraries: X11 (`libxcb-cursor`, `libxkbcommon-x11`, ...), OpenGL, fontconfig | the window | `setup.sh` checks and installs them; a desktop install usually has most already |
| `git` | downloading and updating Vitrine, macOS VMs, the sound patch | needed to download with `setup.sh` on its own and for self-updates; otherwise optional |
| macbox | macOS VMs | optional, see below |

Other architectures (`aarch64`, `arm`, `riscv64`) need their own `qemu-system-*` and UEFI firmware. They are generated the same way but are marked experimental.

**macOS VMs additionally need everything [macbox requires](https://github.com/0xdaniell/macbox#what-you-need):** at the time of writing, an x86-64 CPU with KVM and AVX2,
a GPU with Mesa's Vulkan driver (Intel, or AMD), 16 GB of RAM or more, about 150 GB free on an SSD, and Docker or Podman. Check macbox's own page for the current list; Vitrine does not change it.

## Install

### Easy setup (recommended)

You do not need to clone anything. Download `setup.sh` by itself and run it; it downloads just the files Vitrine needs (no tests or docs), sets everything up, and can update it later.

```sh
curl -fsSLO https://raw.githubusercontent.com/lawjohns24/vitrine/main/setup.sh      # or: wget https://raw.githubusercontent.com/lawjohns24/vitrine/main/setup.sh
bash setup.sh
```

Read the script before you run it if you like; it is plain shell. It can also be piped in, which asks its questions on your terminal
(or uses the defaults when there is none): `curl -fsSL https://raw.githubusercontent.com/lawjohns24/vitrine/main/setup.sh | bash`.
It downloads from https://github.com/lawjohns24/vitrine; use `--repo URL` (or set `VITRINE_REPO`) for a fork or a mirror.

Already have a clone? Run `./setup.sh` in it: the same script installs that copy.

The script checks what Vitrine needs, asks a few questions, and then installs with a progress bar. Every question has a default, so pressing Enter through all of them gives a normal install.

1. **Checks this computer:** Python 3.10+ and its `venv` module (it finds `python3.12` and friends when the default `python3` is older, as on Rocky 9), Qt's system libraries, QEMU, `qemu-img`, `ssh`, UEFI firmware, `swtpm`, KVM access, `git` (needed to download Vitrine when the script is on its own), and the optional `virsh` and `pactl`. It also says whether macbox was found.
2. **Asks:**
   - the **install folder** (default `~/apps/vitrine`; the clone itself is used if you pick its own folder);
   - whether to **install missing packages** with `sudo` and your package manager (default yes), and separately the optional ones (default no). It knows **apt** (Debian, Ubuntu, Mint), **dnf** and **yum** (Fedora, Red Hat, Rocky, Alma) and **pacman** (Arch, Manjaro, EndeavourOS); on anything else it lists what is missing and what each is for;
   - whether to **add you to the `kvm` group**, if KVM is there but you cannot use it (default yes; log out and in afterwards);
   - whether to add Vitrine to the **application menu** (Office) (default yes);
   - whether to put a **`vitrine` command** in `~/.local/bin` (default yes).
3. **Installs** with a progress bar showing the percentage and the current step. Nothing is changed before you confirm, and `sudo` is only used for the packages and the group.

| Option | |
|---|---|
| `-v`, `--verbose` | show all output as it happens, instead of the progress bar |
| `-y`, `--yes` | ask nothing, use the defaults |
| `-d DIR`, `--dir DIR` | the install folder (skips that question) |
| `--repo URL` | where to download Vitrine from when the script is on its own (default: https://github.com/lawjohns24/vitrine.git; or set `VITRINE_REPO`) |
| `-h`, `--help` | usage |

The full output of every step is always kept in `~/.cache/vitrine/setup.log`; if a step fails, the script shows its last lines and that path. The install folder is a git checkout, so running `setup.sh` again (or **Help > Check for updates**, see [Updates](#updates)) brings it up to date and keeps its `.venv`.
It never touches your VMs or your macbox install.

### Manual setup

Install the packages for your distribution (the Qt libraries are only missing on minimal installs), then add yourself to the `kvm` group (`sudo usermod -aG kvm "$USER"`, then log out and in) if `/dev/kvm` is not usable:

```sh
# Debian, Ubuntu, Linux Mint
sudo apt install python3 python3-venv libgl1 libegl1 libxkbcommon-x11-0 libfontconfig1 libdbus-1-3 libglib2.0-0 libx11-xcb1 \
                 libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 libxcb-render0 libxcb-render-util0 \
                 libxcb-shape0 libxcb-shm0 libxcb-sync1 libxcb-util1 libxcb-xfixes0 libxcb-xkb1 \
                 qemu-system-x86 qemu-utils ovmf swtpm openssh-client pulseaudio-utils libvirt-clients git

# Fedora (on Red Hat, Rocky, Alma: python3.12 instead of python3, and qemu-kvm instead of qemu-system-x86-core)
sudo dnf install python3 python3-pip mesa-libGL mesa-libEGL libxkbcommon-x11 fontconfig dbus-libs glib2 libX11-xcb libxcb \
                 xcb-util xcb-util-cursor xcb-util-image xcb-util-keysyms xcb-util-renderutil xcb-util-wm \
                 qemu-system-x86-core qemu-img edk2-ovmf swtpm openssh-clients pulseaudio-utils libvirt-client git

# Arch, Manjaro, EndeavourOS
sudo pacman -S python libglvnd mesa libxkbcommon-x11 fontconfig dbus glib2 libx11 libxcb xcb-util xcb-util-cursor xcb-util-image \
               xcb-util-keysyms xcb-util-renderutil xcb-util-wm \
               qemu-system-x86 qemu-img edk2-ovmf swtpm openssh libpulse libvirt git
```

Then get Vitrine and give it its own virtual environment:

```sh
git clone https://github.com/lawjohns24/vitrine.git vitrine
cd vitrine
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Nothing is installed system-wide by Vitrine. If a tool it needs is missing, the dialog that needs it names the package and the install command for your package manager (`apt`, `dnf`, `yum` or `pacman`).

#### Add it to the application menu (optional)

Create `~/.local/share/applications/vitrine.desktop`, with the path changed to where you cloned it:

```ini
[Desktop Entry]
Type=Application
Name=Vitrine
Comment=Install, view and control QEMU virtual machines
Exec=/path/to/vitrine/bin/vitrine
Path=/path/to/vitrine
Icon=/path/to/vitrine/assets/vitrine.svg
Terminal=false
Categories=Office;
Keywords=vm;qemu;virtual machine;macos;macbox;kvm;
StartupWMClass=vitrine
```

## Packages

Vitrine can be built into a package, so a package manager installs, upgrades and removes it.

**Python wheel** (for `pip` or `pipx`):

```sh
python3 -m pip install build
python3 -m build --wheel                          # dist/vitrine-<version>-py3-none-any.whl
pipx install dist/vitrine-*.whl                   # or: python3 -m pip install dist/vitrine-*.whl
```

That installs a `vitrine` command and PySide6, and bundles the sound patch. Upgrade with `pipx upgrade`/`pip install -U`, remove with `pipx uninstall vitrine`/`pip uninstall vitrine`. Qt's system libraries and QEMU still come from your distribution.

**Debian package** (Debian, Ubuntu, Linux Mint):

```sh
packaging/build-deb.sh                            # dist/vitrine_<version>_all.deb
sudo apt install ./dist/vitrine_*.deb             # apt also installs the dependencies
sudo apt remove vitrine                           # removes it, including its private PySide6 environment
```

The package holds Vitrine's own files under `/usr/lib/vitrine`, a `vitrine` command, the menu entry and the icon. Its dependencies are Python 3.10+, `python3-venv` and the system libraries Qt needs; QEMU, `ovmf`, `swtpm` and `openssh-client` are recommended.
When the package is configured it downloads PySide6 from PyPI into a private virtual environment (`/usr/lib/vitrine/venv`), the Qt version Vitrine is tested with, so the machine needs network access at that moment;
if it does not, run `sudo dpkg --configure vitrine` once it does. Set the maintainer line with `VITRINE_MAINTAINER="Name <mail>"` when building, and the version in `vitrine/_version.py`.

A packaged Vitrine does not update itself; use `apt`, `pip` or `pipx`. The self-update below is for installs made with `setup.sh`.

## Updates

Vitrine can update itself from the git remote it was installed from (`setup.sh` installs a git checkout). Everything is under **Settings > Updates**, also reachable through **Help > Check for updates**:

- **Update**: checks and, if something new is there, installs it. **Check for updates** only looks. The page lists the new changes.
- **Check for updates once a week** (default on): a background check, started when Vitrine opens and then hourly until a week has passed since the last one.
- **Install updates automatically** (default off): installs what the weekly check finds.
- **Alert me about updates while a VM is running** (default on): see below.

An update fast-forwards the checkout to the remote's branch. It **never overwrites local work**: if the folder has edits that conflict, or commits of its own, the update is refused and says why. If `requirements.txt` changed, the Python packages are installed again.
The new version runs the next time you start Vitrine.

**Updating never closes or stops a VM.** Only Vitrine's own files change; running VMs are separate QEMU processes and are not touched. Because a restart of Vitrine is needed to use the update,
Vitrine **alerts you when an update is found, installed automatically, or started with the Update button while a VM is running**, and says which VMs are running and that they stay up.
The Update button asks for confirmation in that case. The alert has a "Do not alert me again" check box, and the same switch is in Settings > Updates.

Notes:
- An update runs whatever the remote holds, so only update from a remote you trust. Nothing is signed or verified beyond git itself.
- Private remotes need an ssh key or a git credential helper; Vitrine never asks for a password. The URL shown in Settings has any `user:password@` part removed.
- The only network access is to that git remote, for the check and the update. Nothing about you or your VMs is sent.
- A copy that is not a git checkout (a package, or a download without `.git`) says so and points to its package manager or to `setup.sh`.

## Run it

```sh
bin/vitrine                # uses this checkout's .venv
.venv/bin/python -m vitrine   # the same thing
```

Double-clicking a VM in the list starts it if it is off, then opens its screen.

## First steps

1. **New VM** (sidebar): pick the OS type, the architecture, an installer ISO and the hardware. Vitrine makes the disk, the UEFI firmware and the TPM when the OS needs them, and a `run.sh`. Install from the ISO, then **VM > Installer ISO > Detach**.
2. **Already have QEMU VMs?** **Scan for VMs** finds running QEMU processes with a QMP socket, run scripts, disk images and libvirt domains, and imports what you tick. **Add existing** is for one VM you start yourself: start QEMU with
   `-qmp unix:/run/user/1000/myvm.qmp,server=on,wait=off`, and the dialog tests the connection (including a screen capture).
3. **A macOS VM?** See the next section.

## macbox (macOS VMs)

[macbox](https://github.com/0xdaniell/macbox) gives a Linux machine a full macOS VM, with a GPU-accelerated Mac desktop, Xcode and the iOS Simulator, in Docker. It is a separate project by someone else.
Set it up first by following its own page, or use **Help > Set up macbox** in Vitrine, which opens its GitHub page and offers a prompt to give an AI agent to do the install from macbox's own documentation.

Once macbox is installed, its VM appears in Vitrine's list by itself and starts, stops and opens like any other.

**More macOS VMs.** In **New VM**, pick **macOS (macbox)**. Every extra macOS VM is a completely separate macbox install: its own copy of macbox (a git clone of your checkout),
its own MACBOX_HOME (tools, macOS installer, VM disk), Docker image, container, ssh alias, ports and config (`~/.config/macbox/<name>.env`). The only things shared with your other macOS VMs are the host itself (GPU, Docker) and
the ssh key file macbox hard-codes. **Build and install macOS** opens a terminal that runs that copy's `macbox doctor`, `macbox build` (20 to 60 minutes) and `macbox create` (macOS downloads from Apple, about 19 GB; the licence screens are yours to accept).
**Add, install later** only prepares the folders and config; the VM shows as *Setup pending* until `macbox create` has run. Removing an extra macOS VM deletes its config and ssh alias, and its folder and image if you choose. Your first install cannot be removed from Vitrine.

## Sound for macbox VMs

macbox's macOS VMs have no sound by default. [`vitrine/data/macbox-audio.patch`](vitrine/data/macbox-audio.patch) adds it. It is a small patch to macbox's `macbox` script that,
when `MACBOX_AUDIO=on`, passes the host's PulseAudio/PipeWire socket into the container and adds a `virtio-sound` device to the VM. macOS 26 has a built-in driver for it, so nothing is installed in the guest. With the setting off (the default) macbox behaves exactly as before.

**This patch is not part of macbox, and the macbox project does not support it.** Vitrine only offers it. It is never applied unless you ask.

- **In Vitrine:** tick the sound check box in **New VM** (macOS), or use **Help > Sound for macbox VMs**. That lists every macOS VM with its patch state and sound switch, and installs or removes the patch **per VM**, in that VM's own copy of macbox. Other VMs and your own checkout are not touched.
  If macbox has changed so much that the patch no longer applies, the dialog says *incompatible* and changes nothing.
- **By hand**, in a macbox checkout:
  ```sh
  cd /path/to/macbox
  git apply /path/to/vitrine/vitrine/data/macbox-audio.patch      # git apply -R undoes it
  echo 'MACBOX_AUDIO=on' >> ~/.config/macbox/macbox.env
  macbox down && macbox up                                   # sound takes effect when the VM restarts
  ```
- Needs a PulseAudio or PipeWire session on the host, with its socket at `$XDG_RUNTIME_DIR/pulse/native`. If it is missing, macbox warns and starts without sound.

## What it does

- **A sidebar of all your VMs**, collapsible to a rail or hidden, with a light beside each: **grey** off, **red** suspended, **green** running, an open ring while a macOS VM is waiting for its install. Search, right-click for more.
  The main view shows one of three things: the selected VM's **setup and notes**, its **screen**, or a message to select or create a VM. Switching between VMs and views never stops a running VM.
- **Quitting asks about running VMs:** *Yes, keep running* (they carry on in the background), *Shut down* (each VM is stopped the way its own tooling does it, then you can force-stop what did not stop), or *Cancel*.
- **Device icons** (disk, CD/DVD, USB, network) for the selected VM, with quick changes through QMP: insert or eject an ISO, mount an image as a new CD or USB drive, attach a USB device from this computer, connect or disconnect the network.
  Only what was attached from Vitrine can be detached; the VM's own disks are never touched.
- **View and control:** scaling, absolute mouse, all keys (including Super and Alt+Tab with Capture keys), clipboard and file transfer over ssh, start / pause / restart / stop / force stop, a Monitor window (HMP or raw QMP), per-VM hooks and custom actions.
- **Light and dark:** follows your desktop's light or dark setting and changes when it does. Settings > Appearance sets Light or Dark instead.
- **Quick actions bar:** icon-only, floats over the VM screen so it never resizes it. Drag its handle to any edge; pin it open or let it fold into a handle. Settings and Monitor are separate windows.
- **Sound control for macbox VMs**, and host-side mute (`pactl`) when the VM is playing.

## Config and files

`~/.config/vitrine/config.json` is written by the dialogs; hand edits are kept. The file is private to you (mode 0600).

```json
{"vms": {"dev": {"qmp": "/run/user/1000/dev.qmp", "frame_dir": "/run/user/1000", "start": "my-vm-script",
                 "ssh": "devhost", "shutdown": "sudo -n shutdown -h now", "guest_dir": "Downloads",
                 "hooks": {"before_start": "...", "on_running": "...", "on_paused": "...", "on_stopped": "...", "on_reset": "..."},
                 "actions": [{"name": "Status", "kind": "hmp", "payload": "info status"}]}}}
```

- `frame_dir` must be writable by the QEMU process and readable by you. Hooks run with `sh -c` with `VM_NAME`, `VM_EVENT`, `VM_STATE` and `VM_QMP` set. Action kinds: `qmp`, `hmp`, `shell`, `keys`.
- VMs that Vitrine creates live in `~/VMs/<name>/` (`disk.qcow2`, `run.sh`, `OVMF_VARS.fd`, `qmp.sock`) and also run without Vitrine: `sh ~/VMs/<name>/run.sh`.
- Extra macOS VMs live in `~/.local/share/vitrine/macbox/<name>/`, with their config in `~/.config/macbox/<name>.env`.
- Start and stop commands run detached, one at a time, and are logged to `~/.cache/vitrine/<vm>.log` (Monitor window).
- Each request opens its own short QMP connection, because QEMU serves one QMP client at a time.

## Troubleshooting

- **"Could not load the Qt platform plugin xcb"**, or a `lib... cannot open shared object file` error: a system library Qt needs is missing. Run `setup.sh` again (it checks them and installs what is missing), or install `libxcb-cursor0` (Debian family) / `xcb-util-cursor` (Fedora, Arch) and the others from the manual setup list. `ldd .venv/lib/python3*/site-packages/PySide6/Qt/plugins/platforms/libqxcb.so | grep "not found"` names what is missing.
- **A VM stays grey**: nothing is listening on its QMP socket. Start the VM, or check the `qmp` path in its settings.
- **A VM is green but shows no screen**: `frame_dir` must be a folder QEMU can write to and you can read.
- **KVM is slow or missing**: check `ls -l /dev/kvm` and that you are in the `kvm` group (log out and in again after adding yourself).
- **The macOS VM is not listed**: macbox is not set up yet (Help > Set up macbox), or its config is not at `~/.config/macbox/macbox.env`.
- **"Not a git checkout" under Updates**: this copy came from a package or a download without `.git`. Update packages with their package manager, or install with `setup.sh` to get a copy that updates itself.
- **An update is refused**: the folder has local edits or commits of its own. Commit or discard them (`git status` in the install folder), then update again.
- **No sound in a macOS VM**: enable it per VM under Help > Sound for macbox VMs, then restart the VM.

## Project layout and tests

```
setup.sh             the setup script (works on its own, or from a clone)
scripts/check.sh     lint and the tests CI runs (pyflakes, black, bandit, shellcheck)
LICENSE  CHANGELOG.md  CONTRIBUTING.md  SECURITY.md     the project documents
.github/             CI, release build, issue and pull request templates, dependabot
pyproject.toml       builds the Python wheel
packaging/           build-deb.sh, the Debian package builder
bin/vitrine          launcher (uses this checkout's .venv)
assets/vitrine.svg   icon
docs/                the screenshot
tests/               UI and live tests (each takes a scratch folder)
vitrine/
  config.py          paths, config file, macbox env files, discover()
  qmp.py  keys.py  frames.py  viewer.py       QMP, key mapping, frame polling, the screen widget
  theme.py  widgets.py  qt.py                 look, shared widget helpers
  quickbar.py  sidebar.py  detail.py  devicestrip.py  vminfo.py   the pieces of the main window
  workers.py         background threads (states, scan, devices, updates)
  updates.py         no Qt: check for and install updates from the git remote
  data/              the optional macbox sound patch
  _version.py        the version, used by the wheel and the Debian package
  dialogs/           New VM, Add VM, Scan, Sound, Setup prompt
  window/            the main window, one mixin per concern (menus, settings, inventory, lifecycle, guest, devices, macbox, quit, updates)
  qemuvm.py  macboxvm.py  scan.py  devices.py   no Qt: creating VMs, macbox installs, scanning, live device changes
```

Tests run offscreen against real QEMU where they can: `.venv/bin/python tests/<name>.py <scratch folder>`.
They need KVM and QEMU (`ui_newvm.py` also needs `xorriso`, `input_xephyr.py` needs `Xephyr`). `ui_menus.py`, `generic_vm.py` and `lifecycle_live.py` use a running macbox VM,
and `lifecycle_live.py` reboots it several times. The others stub macbox.

| Test | Covers |
|---|---|
| `ui_sidebar.py` | sidebar, lights, setup and notes, the empty message, switching never stops a VM |
| `ui_library.py` | search, double-click start, remove, scan and import |
| `ui_devices.py` | device icons and their quick changes |
| `ui_newvm.py` | create, boot an ISO, detach, UEFI+TPM, existing disk, i386 |
| `ui_macbox.py` | extra macOS installs, with a stubbed macbox |
| `ui_setup.py` | empty list, auto-attach, Add VM, setup prompt, sound offer |
| `ui_quit.py` | the quit question: keep running, shut down, cancel |
| `hints.py` | install hints for apt, dnf, yum and pacman, Red Hat's `qemu-kvm`, the Arch firmware path |
| `ui_updates.py` | check, Update, weekly check, auto-update and the alert, against a real git remote and a real running QEMU that must stay up |
| `ui_menus.py`, `ui_dialogs.py` | menus, quick bar, Settings and Monitor, small screens |
| `generic_vm.py`, `input_xephyr.py`, `lifecycle_live.py` | a plain QEMU VM, real X input, the live macOS VM |

## Contributing, security and license

- **Contributing:** issues and pull requests are welcome; [CONTRIBUTING.md](CONTRIBUTING.md) has the development setup, the checks to run (`scripts/check.sh`, which CI also runs) and the style.
- **Changes:** see [CHANGELOG.md](CHANGELOG.md).
- **Security:** report vulnerabilities privately, as described in [SECURITY.md](SECURITY.md); please do not open a public issue for them.
- **License:** [MIT](LICENSE).
- **No Apple code or files:** Vitrine's source, setup script and packages include no Apple code, files, firmware, keys or macOS images. macOS is downloaded from Apple by macbox, on your own machine.
- **Other people's code:** QEMU, the UEFI firmware, PySide6 and macbox come from their own sources and are not bundled. No third-party copyrighted code or files are included, with one exception: the optional [`vitrine/data/macbox-audio.patch`](vitrine/data/macbox-audio.patch), like any patch, quotes and changes a few lines of macbox's `macbox` script. Those lines are not MIT licensed; they stay under macbox's license, [PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0).<br>
  Required Notice: Copyright 2026 0xdaniell (https://github.com/0xdaniell)
