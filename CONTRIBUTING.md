# Contributing to Vitrine

Thanks for helping. Bug reports, ideas and pull requests are all welcome.

## Reporting a bug or asking for a feature

Open an issue and pick the template. A bug report is most useful with your distribution, how you installed Vitrine (`setup.sh`, wheel or `.deb`),
the Vitrine version (Settings > Updates), your QEMU version, and what the **Monitor > Start/stop log** tab shows. For a security problem, see [SECURITY.md](SECURITY.md) instead.

## Getting set up

```sh
git clone https://github.com/lawjohns24/vitrine.git && cd vitrine
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"        # PySide6 plus the lint tools
bin/vitrine                               # run it from the checkout
```

You also need QEMU for most of the tests (see the README's requirements).

## Before you send a pull request

```sh
PYTHON=.venv/bin/python scripts/check.sh   # pyflakes, black, bandit, shellcheck, and the tests that need no VM display or macbox
```

CI runs the same script on every push and pull request. The rest of `tests/` needs more than CI has, so run the ones your change touches:

| Test | Needs |
|---|---|
| `hints.py`, `ui_updates.py` | nothing beyond QEMU (these run in CI) |
| `ui_sidebar.py`, `ui_library.py`, `ui_devices.py`, `ui_quit.py`, `ui_dialogs.py`, `ui_setup.py`, `ui_macbox.py`, `ui_newvm.py` | QEMU (KVM helps), `xorriso` for `ui_newvm.py`; a runtime dir at `/run/user/<uid>` |
| `ui_menus.py`, `generic_vm.py`, `lifecycle_live.py` | a running macbox VM (`lifecycle_live.py` reboots it) |
| `input_xephyr.py` | `Xephyr` |

Each takes a scratch folder: `.venv/bin/python tests/<name>.py /tmp/scratch`. Tests that start VMs clean up after themselves; if one crashes, check for a stray `qemu-system` process.

## Style

- Python is formatted with **black** (line length 150, settings in `pyproject.toml`); `scripts/check.sh` checks it. Shell scripts must pass `shellcheck`.
- Keep Qt out of the backend modules (`qemuvm`, `macboxvm`, `scan`, `devices`, `updates`, `host`) so they stay testable.
- The main window is split into one mixin per concern under `vitrine/window/`; put new behaviour where it belongs rather than in `panel.py`.
- Add or update a test for behaviour you change. Tests that touch the filesystem use a scratch folder and a fake config, never your real `~/.config`.
- Package names for each Linux family live in two places that must agree: `pkgname()` in `setup.sh` and `PACKAGES` in `vitrine/host.py`.

## Commits and pull requests

Write commit messages that describe what changed and why, in plain detail. One logical change per pull request, with the tests that cover it.
Updating the version is the maintainer's job (`vitrine/_version.py` and `CHANGELOG.md`).

## Conduct

Be kind and assume good faith. Criticise code, not people. Harassment or personal attacks get a warning and then a ban from the project's spaces.
