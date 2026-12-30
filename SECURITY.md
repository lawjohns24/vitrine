# Security policy

## Reporting a vulnerability

Please **do not open a public issue** for a security problem. Use GitHub's private reporting instead:
**https://github.com/lawjohns24/vitrine/security/advisories/new** (the repository's Security tab, "Report a vulnerability").

Include what you found, how to reproduce it, and which version (Settings > Updates shows it, or `vitrine/_version.py`).
This is a volunteer project, so replies are best effort, but a report is read and acknowledged.

## Supported versions

Only the latest release (and the `main` branch) is supported. Fixes are not backported.

## What is in scope

Vitrine runs on your own computer, with your own privileges, and talks to QEMU sockets that you own. Things worth reporting:

- a way to make Vitrine run commands or write files it should not (for example through a crafted VM config, a libvirt XML file, or a hostile VM name),
- `setup.sh` or the packages doing something to the system that they do not say they do,
- a flaw in how updates are fetched or applied.

Good to know when judging a report:

- **Updates run what the git remote holds.** Vitrine fast-forwards its checkout to the remote's branch and nothing is signed beyond git itself, so whoever controls that remote controls the update. This is documented in the README.
- `setup.sh` uses `sudo` only for installing packages and for the `kvm` group, and only after asking.
- Vitrine never asks for or stores passwords. The macOS licence screens and Apple account in macbox VMs are the user's own.
