"""Quitting: running VMs are asked about, never silently left or stopped."""

import os
import shlex
import subprocess
import time

from PySide6 import QtCore, QtWidgets

from .. import config
from ..qmp import Offline, Qmp


class QuitMixin:
    """Quitting: running VMs are asked about, never silently left or stopped."""

    SHUTDOWN_WAIT = 60  # seconds to give the guests to shut down

    def fresh_states(self):
        """{name: QMP status} for every VM that answers right now (a busy socket counts as running)."""
        out = {}
        for n, v in self.vms.items():
            if not (v.get("qmp") and os.path.exists(v["qmp"])):
                continue
            try:
                out[n] = Qmp(v["qmp"]).call("query-status").get("return", {}).get("status", "running")
            except Offline as e:
                if not e.refused:
                    out[n] = "running"
            except (OSError, ValueError):
                pass
        return out

    def running_vms(self):
        return sorted(
            n
            for n, s in self.fresh_states().items()
            if s in ("running", "paused", "suspended", "guest-panicked", "io-error", "inmigrate", "prelaunch")
        )

    def ask_quit(self, names):
        """'yes' (keep them running) | 'cancel' | 'shutdown'"""
        box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Question, "Quit Vitrine", "", parent=self)
        many = len(names) > 1
        box.setText(f"{len(names)} virtual machine{'s are' if many else ' is'} running: {', '.join(names)}.")
        box.setInformativeText(
            "Keep " + ("them" if many else "it") + " running in the background? Vitrine closes either way; "
            "you can open it again later and carry on where you left off."
        )
        yes = box.addButton("Yes, keep running", QtWidgets.QMessageBox.AcceptRole)
        down = box.addButton("Shut down", QtWidgets.QMessageBox.DestructiveRole)
        cancel = box.addButton("Cancel", QtWidgets.QMessageBox.RejectRole)
        box.setDefaultButton(yes)
        box.setEscapeButton(cancel)
        box.exec()
        return "yes" if box.clickedButton() is yes else "shutdown" if box.clickedButton() is down else "cancel"

    def ask_leftover(self, names):
        """'force' | 'leave' | 'cancel' for VMs that did not shut down in time"""
        box = QtWidgets.QMessageBox(
            QtWidgets.QMessageBox.Warning, "Quit Vitrine", f"Still running after {self.SHUTDOWN_WAIT} s: {', '.join(names)}.", parent=self
        )
        box.setInformativeText("A guest that ignores the power button, or has no OS installed, will not shut down by itself.")
        force = box.addButton("Force stop them", QtWidgets.QMessageBox.DestructiveRole)
        leave = box.addButton("Quit and leave them running", QtWidgets.QMessageBox.AcceptRole)
        cancel = box.addButton("Cancel", QtWidgets.QMessageBox.RejectRole)
        box.setEscapeButton(cancel)
        box.exec()
        return "force" if box.clickedButton() is force else "leave" if box.clickedButton() is leave else "cancel"

    def shutdown_request(self, name):
        """Ask one VM to shut down the way its own tooling does: macbox down, ssh shutdown, or the power button. A suspended VM is resumed first so it can answer."""
        v = self.vms[name]
        q = Qmp(v["qmp"])
        try:
            if q.call("query-status").get("return", {}).get("status") in ("paused", "suspended"):
                q.call("cont")
        except Offline:
            return
        if v.get("stop_all"):
            log = os.path.join(config.CACHE_DIR, f"{name}.log")
            os.makedirs(config.CACHE_DIR, exist_ok=True)
            subprocess.Popen(
                ["/bin/sh", "-c", f"flock {shlex.quote(log + '.lock')} sh -c {shlex.quote(v['stop_all'])} >> {shlex.quote(log)} 2>&1"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return
        if v.get("ssh"):
            r = subprocess.run(
                [
                    "ssh",
                    "-o",
                    "BatchMode=yes",
                    "-o",
                    "ConnectTimeout=4",
                    "-o",
                    "ControlMaster=no",
                    "-o",
                    "ControlPath=none",
                    "--",
                    v["ssh"],
                    v.get("shutdown") or "sudo -n shutdown -h now",
                ],
                capture_output=True,
                timeout=20,
            )
            if r.returncode in (0, 255):
                return
        q.call("system_powerdown")

    def shutdown_vms(self, names):
        """True when Vitrine may quit."""
        for n in names:
            try:
                self.shutdown_request(n)
            except (Offline, OSError, ValueError, subprocess.SubprocessError) as e:
                self.msg(f"could not ask {n} to shut down: {e}")
        prog = QtWidgets.QProgressDialog(f"Shutting down: {', '.join(names)}...", "Quit now", 0, 0, self)
        prog.setWindowTitle("Quit Vitrine")
        prog.setMinimumDuration(0)
        prog.show()
        t0, left, tick = time.time(), list(names), 0
        while left and time.time() - t0 < self.SHUTDOWN_WAIT and not prog.wasCanceled():
            QtWidgets.QApplication.processEvents()
            time.sleep(0.25)
            tick += 1
            if tick % 4 == 0:  # look once a second
                st = self.fresh_states()
                left = [n for n in left if st.get(n) in ("running", "paused", "suspended", "guest-panicked", "io-error")]
        prog.close()
        if not left:
            return True
        what = self.ask_leftover(left)
        if what == "cancel":
            return False
        if what == "force":
            for n in left:
                try:
                    Qmp(self.vms[n]["qmp"]).call("quit")
                except (Offline, OSError, ValueError):
                    pass
        return True

    def quit_ok(self):
        if getattr(self, "_quit_confirmed", False):
            return True
        names = self.running_vms()
        if not names:
            return True
        what = self.ask_quit(names)
        if what == "cancel":
            return False
        if what == "shutdown" and not self.shutdown_vms(names):
            return False
        self._quit_confirmed = True
        return True

    def closeEvent(self, e):
        if not self.quit_ok():
            e.ignore()
            return
        self.settings.close()
        self.monitor.close()
        for p in self.findChildren(QtCore.QProcess):  # ssh/hook helpers; start/stop commands are detached
            p.kill()
        self.thread.alive = False
        self.thread.wait(3000)
        e.accept()
