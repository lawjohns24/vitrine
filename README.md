# Vitrine

A native desktop app to **install, run, view and control QEMU virtual machines**. No browser, no video encoding: frames come from QMP `screendump`,
input goes through QMP `input-send-event`, everything else is standard QMP/HMP. Run `bin/vitrine` (PySide6, venv in `.venv`; or `python -m vitrine`), or pick **Vitrine** in the Office menu. Double-clicking a VM in the list starts it if it is off, then opens it.

It works with **any QEMU**: macbox's macOS VM is listed by itself when it exists, and any other VM needs only a QMP socket.

## What it does
- **A sidebar of all your VMs**, collapsible to a rail of just the lights or hidden (View menu): a light to the left of each VM, **grey** off, **red** suspended, **green** running,
  an open ring while a macOS VM is still waiting for its install. Search, right-click for Remove and more, and buttons for **New VM**, **Add existing** and **Scan**.
  The main view shows one of three things: the selected VM's **setup and notes** (click a VM; notes are saved per VM), its **screen** (double-click it, or Open screen; an off VM is started first),
  or a message to select or create a VM. Switching between VMs and views never stops a running VM: only what is shown changes, and closing the window leaves every VM running.
- **Quitting asks about running VMs** (nothing is asked when none is running): **Yes, keep running** (Vitrine closes, they carry on in the background), **Shut down** (each VM is asked to shut down the way its own tooling does it:
  macbox down for macOS VMs, ssh shutdown, or the power button; a suspended VM is resumed first; after a minute you can force-stop what did not stop or leave it running), or **Cancel**.
- **Device icons in the status bar** (disk, CD/DVD, USB, network) for the selected VM, with quick changes through QMP: insert or eject an ISO, attach a disk image as a USB drive and detach it again,
  attach a USB device from this computer, connect or disconnect the network. Dim = none, light = present, green = in use, a red slash = disconnected. Only what was attached from here can be detached;
  the VM's own disks are never touched. Disconnecting the network is tracked by Vitrine (QEMU does not report link state), so it resets when the VM restarts.
- **Scan for installed VMs** finds, in a background thread, what is already on this machine and not in the list: running QEMU processes with a QMP socket,
  run scripts that start QEMU with `-qmp`, VMs Vitrine made, disk images (qcow2, vmdk, vdi, vhdx, vhd) in the usual folders, and libvirt domains when `virsh` is installed
  (memory, CPUs, firmware and disk are read from the domain). Tick what to import. Running VMs, scripts and Vitrine folders are added as they are; a disk or a libvirt
  domain's disk opens New VM filled in, so Vitrine writes its own run.sh and leaves the original alone.
- **macOS (macbox) is a type in New VM, and every macOS VM is a completely separate macbox install.** An extra macOS VM gets its own copy of macbox (a git clone of your
  macbox checkout, in `~/.local/share/vitrine/macbox/<name>/repo`), its own MACBOX_HOME (`.../<name>/home`: its own build of the tools, macOS installer and VM disk), its own Docker image
  (`macbox-<name>:run`), container (`macbox-<name>`), ssh alias, ports and config (`~/.config/macbox/<name>.env`). Nothing is shared with your other macOS VMs except the host (GPU, Docker) and the ssh key
  file macbox hard-codes (`~/.ssh/macbox_ed25519`). "Build and install macOS" opens a terminal that runs that copy's `macbox doctor`, `macbox build` (20 to 60 minutes) and `macbox create`
  (macOS downloads from Apple, about 19 GB; the licence screens are yours); "Add, install later" only prepares the folders and config, and the VM shows as *Setup pending* until `macbox create` has run
  (double-click it). Each macOS VM has its own Start/Stop/settings (Settings > VM (macbox) edits that VM's config) and **VM > macbox: next step** runs `macbox next` for it. Removing an extra macOS VM
  deletes its config and ssh alias and, if you choose, its whole folder and image; your first install cannot be removed from here. It needs macbox set up already (Help > Set up macbox).
- **Sound is per VM** and is an optional patch that is not part of macbox and not supported by it. In New VM it is its own check box and the patch goes into that VM's own copy of macbox only;
  Help > Sound for macbox VMs lists every macOS VM with its patch state and sound switch, installs it per VM on request, and removes it per VM. Other VMs and your own checkout are not touched.
- **New VM: install an OS.** Pick the OS type (Linux, Windows 11, Windows 10, BSD/other), the architecture, an installer ISO and the hardware.
  Vitrine makes the disk (qcow2, or use an existing image), UEFI firmware and a TPM when the OS needs them, and a `run.sh`; it lists the VM and shows it.
  Install from the ISO, then **VM > Installer ISO > Detach**. x86_64 and i386 are complete and tested here (KVM when available, otherwise emulated);
  aarch64, arm and riscv64 are generated the same way, marked experimental, and need their UEFI firmware installed. Nothing is installed on your host for you:
  missing pieces (qemu-system-*, ovmf, swtpm) are named with the apt command.
- **Add an existing QEMU VM**: a dialog shows the `-qmp` flag QEMU needs and tests the connection, including a screen capture.
- **View and control**: scaling, absolute mouse, all keys (including Super/Alt+Tab with Capture keys), clipboard and files over ssh when the VM has an ssh host,
  start / pause / restart / stop (graceful) / force stop, Monitor (HMP or raw QMP), per-VM hooks and custom actions.
- **Menus and a quick actions bar.** The bar is icon-only (hover for the name) and floats over the VM screen, so it never resizes it. Drag its handle to any edge or along one,
  or use View > Quick actions bar. **Pinned** keeps it open; **unpinned** folds it into a small handle that opens while the pointer is on it. Hide removes it (View brings it back).
  Settings and Monitor are separate windows.
- **Optional extras for macbox** (Help menu): a prompt that has an AI agent set macbox up from its own documentation, a link to its GitHub page, and **Sound for macbox VMs** (see above).

Vitrine is its own project. It is not part of macbox and never sends anything to it.

## VMs and config
`~/.config/vitrine/config.json` (written by the dialogs; hand edits are kept):
```json
{"vms": {"dev": {"qmp": "/run/user/1000/dev.qmp", "frame_dir": "/run/user/1000", "start": "my-vm-script",
                 "ssh": "devhost", "stop_all": "...", "shutdown": "sudo -n shutdown -h now", "guest_dir": "Downloads",
                 "hooks": {"before_start": "...", "on_running": "...", "on_paused": "...", "on_stopped": "...", "on_reset": "..."},
                 "actions": [{"name": "Status", "kind": "hmp", "payload": "info status"}]}}}
```
`frame_dir` must be writable by the QEMU process and readable by you. Hooks run with `sh -c`; env VM_NAME VM_EVENT VM_STATE VM_QMP. Action kinds: qmp, hmp, shell, keys.
VMs created by Vitrine live in `~/VMs/<name>/` (disk.qcow2, run.sh, OVMF_VARS.fd, installer.iso link, qmp.sock) and run without Vitrine too: `sh ~/VMs/<name>/run.sh`.
Each request opens its own short QMP connection, because QEMU serves one QMP client at a time.
Start/stop commands run detached, one at a time (flock), logged to `~/.cache/vitrine/<vm>.log`.

## Layout
```
bin/vitrine          launcher (uses this checkout's .venv)
assets/vitrine.svg   icon
extras/              the optional macbox sound patch
tests/               UI and live tests (each takes a scratch folder)
vitrine/
  config.py          paths, config file, macbox env files, discover()
  qmp.py  keys.py  frames.py  viewer.py       QMP, key mapping, frame polling, the screen widget
  theme.py  widgets.py  qt.py                 look, shared widget helpers
  quickbar.py  sidebar.py  detail.py  devicestrip.py  vminfo.py   the pieces of the main window
  workers.py         background threads (states, scan, devices)
  dialogs/           New VM, Add VM, Scan, Sound, Setup prompt
  window/            the main window, one mixin per concern (menus, settings, inventory, lifecycle, guest, devices, macbox, quit)
  qemuvm.py  macboxvm.py  scan.py  devices.py   no Qt: creating VMs, macbox installs, scanning, live device changes
```

## Tests (tests/, each takes a scratch dir)
`ui_quit.py` (the quit question: keep running, shut down, cancel, with real QEMU), `ui_sidebar.py` (sidebar, lights, setup and notes, message, nothing stops when switching), `ui_devices.py` (the device icons and their quick changes, real QEMU), `ui_dialogs.py` (small screens), `ui_macbox.py` (extra macOS installs, with a stubbed macbox and real QEMU), `ui_library.py` (sidebar search, double-click start, remove, scan and import with real QEMU), `ui_menus.py` (menus, quick bar, Settings/Monitor windows), `ui_setup.py` (empty list, auto-attach, Add VM, setup prompt, sound offer on a temporary macbox clone),
`ui_newvm.py` (real QEMU+KVM: create, boot an ISO, detach/attach, UEFI+TPM, existing disk, i386), `generic_vm.py`, `input_xephyr.py` (real X input in a nested Xephyr),
`lifecycle_live.py` (reboots the live macbox VM several times).
