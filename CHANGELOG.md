# Changelog

All notable changes are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Light and dark looks. Vitrine follows the desktop's setting by default and changes with it; Settings > Appearance sets Light or Dark instead.
- Needs PySide6 6.5 or newer.

## [0.1.0] - 2026-12-30

First public version.

### Added
- A native viewer and controller for QEMU virtual machines over QMP: screen, keyboard and mouse, clipboard and files over ssh, start, pause, reset, stop, a Monitor window, hooks and custom actions.
- A sidebar of all VMs with status lights, a setup-and-notes page per VM, an icon-only quick action bar, and Settings and Monitor windows.
- New VM (Linux, Windows 10 and 11 with UEFI and TPM, BSD and others), Add existing VM, and a scan for installed VMs (running QEMU, run scripts, disk images, libvirt) with import.
- macOS VMs through [macbox](https://github.com/0xdaniell/macbox), each extra one a completely separate macbox install, and optional, unsupported sound that is switched on after setup.
- Device icons (disk, CD, USB, network) with live changes, and a quit prompt that never stops VMs without asking.
- Updates: a weekly check, optional automatic install and a manual Update button, with an alert while a VM is running. Updating never stops a VM.
- `setup.sh` (works on its own or from a clone; Debian, Fedora and Red Hat rebuilds, Arch), a Python wheel and a Debian package.
