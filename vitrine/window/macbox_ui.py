"""macOS VMs through macbox: new installs, setup steps, the setup prompt."""

import os
import re
import shlex
import shutil

from PySide6 import QtCore, QtGui, QtWidgets

from .. import config, macboxvm
from ..dialogs import SetupDialog
from ..host import terminal_argv


class MacboxMixin:
    """macOS VMs through macbox: new installs, setup steps, the setup prompt."""

    def run_terminal(self, inner, what):
        """Run a command where the user can see it and answer it (macbox create downloads macOS and asks questions)."""
        argv = terminal_argv(inner + '; echo; read -rp "Press Enter to close" _')
        if argv:
            QtCore.QProcess.startDetached(argv[0], argv[1:])
            self.msg(f"{what} is running in a terminal window")
        else:
            QtWidgets.QApplication.clipboard().setText(inner)
            QtWidgets.QMessageBox.information(self, "Vitrine", f"No terminal program found. The command is on the clipboard:\n\n{inner}")

    def create_macbox(self, spec, install_now):
        """Another macOS VM, completely separate: its own copy of macbox, home, image, container, ports and ssh alias. Then build and macbox create."""
        source = macboxvm.checkout()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", spec.get("macos") or "tahoe"):
            return QtWidgets.QMessageBox.warning(
                self, "New VM", "The macOS version may use letters, digits, dot, dash and underscore (tahoe, latest, 26.6.2)."
            )
        try:
            p = macboxvm.plan(spec, macboxvm.installs(config.ENV_PATH), config.ENV_PATH, os.path.dirname(config.ENV_PATH), source)
            if os.path.exists(p["root"]):
                raise ValueError(f"{p['root']} already exists")
            macboxvm.make_repo(p, macboxvm.apply_sound if spec.get("sound") else None)  # the sound patch goes into this VM's copy only
            try:
                macboxvm.write(p, config.SSH_CONFIG if spec.get("ssh_alias", True) else None)
            except (ValueError, OSError):
                shutil.rmtree(p["root"], ignore_errors=True)
                raise
        except (ValueError, OSError) as e:
            return QtWidgets.QMessageBox.warning(self, "New VM", f"Nothing was created:\n{e}")
        self.reload_vms()
        self.select_vm(p["name"], "detail")
        self.msg(f"{p['name']}: its own macbox copy, home and config are ready ({p['root']})")
        if install_now:
            self.continue_macbox(p["name"])

    def continue_macbox(self, name):
        """Create the macOS VM if it does not exist yet, else show macbox's next step."""
        vm = self.vms.get(name)
        inst = next((i for i in macboxvm.installs(config.ENV_PATH) if i["name"] == name), None)
        if not vm or not inst:
            return
        if not inst["created"]:
            self.run_terminal(f"cd ~ && {macboxvm.create_command(inst, vm['macbox'])}", "macbox create")
        else:
            self.run_terminal(f"cd ~ && {self.mbcmd('next', vm)}", "macbox next")

    def macbox_next(self):
        if self.vm and self.vm.get("macbox"):
            self.continue_macbox(self.vm["name"])

    def setup_macbox(self):
        SetupDialog(self).exec()

    def open_github(self):
        QtGui.QDesktopServices.openUrl(QtCore.QUrl(config.MACBOX_URL))

    def mbcmd(self, sub, vm=None):
        """A macbox command for this VM's install: the config file picks the VM, container and ports."""
        vm = vm or self.vm
        pre = "" if vm.get("default", True) or not vm.get("env") else f"env MACBOX_CONFIG={shlex.quote(vm['env'])} "
        return f"{pre}{shlex.quote(vm.get('macbox') or shutil.which('macbox') or 'macbox')} {sub}"

    def mbbin(self):
        return shlex.quote(self.vm.get("macbox") or shutil.which("macbox") or "macbox")
