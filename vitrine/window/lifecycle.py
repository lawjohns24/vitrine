"""Starting and stopping VMs, ssh and shell helpers, hooks."""

import os
import shlex
import time

from PySide6 import QtCore, QtWidgets

from .. import config


class LifecycleMixin:
    """Starting and stopping VMs, ssh and shell helpers, hooks."""

    def sh(self, cmd, env=None, stdin=None, done=None):
        p = QtCore.QProcess(self)
        pe = QtCore.QProcessEnvironment.systemEnvironment()
        for k, v in (env or {}).items():
            pe.insert(k, v)
        p.setProcessEnvironment(pe)

        def fin(code, _s):
            try:
                out = bytes(p.readAllStandardOutput()).decode(errors="replace")
                err = bytes(p.readAllStandardError()).decode(errors="replace")
                p.deleteLater()
            except RuntimeError:  # the window closed first
                return
            if done:
                done(code, out, err)

        p.finished.connect(fin)
        p.start("/bin/sh", ["-c", cmd])
        if stdin is not None:
            p.write(stdin.encode())
        p.closeWriteChannel()

    def log_path(self):
        d = config.CACHE_DIR
        os.makedirs(d, exist_ok=True)
        return os.path.join(d, f"{self.vm['name']}.log")

    def lifecycle(self, cmd, what):
        """Start/stop commands outlive this window (a macbox up takes a while); output goes to a log."""
        log = self.log_path()
        with open(log, "a") as fh:
            fh.write(f"\n--- {time.strftime('%F %T')} {what}: {cmd}\n")
        lock = shlex.quote(log + ".lock")  # one start/stop at a time: a start queued behind a stop waits for it
        QtCore.QProcess.startDetached("/bin/sh", ["-c", f"flock {lock} sh -c {shlex.quote(cmd)} >> {shlex.quote(log)} 2>&1"])
        self.msg(f"{what}... (log: {log})", 15000)

    def show_log(self):
        self.open_monitor("Start/stop log")

    def ssh(self, remote, **kw):
        host = self.vm.get("ssh")
        if not host:
            self.msg("This VM has no ssh host (config.json: \"ssh\")")
            return False
        opts = f"-o BatchMode=yes -o ConnectTimeout=4 -o ControlMaster=auto -o ControlPath={config.RUN}/vitrine-%C -o ControlPersist=120"
        self.sh(f"ssh {opts} -- {shlex.quote(host)} {shlex.quote(remote)}", **kw)  # '--': a host name can never be read as an option
        return True

    def hook_env(self, event):
        return {"VM_NAME": self.vm["name"], "VM_EVENT": event, "VM_STATE": self.state, "VM_QMP": self.vm["qmp"]}

    def fire(self, event, then=None):
        cmd = self.vm["hooks"].get(event)
        if cmd:
            self.sh(cmd, env=self.hook_env(event), done=lambda c, o, e: (self.msg(f"hook {event}: exit {c} {e.strip()[:120]}"), then and then()))
        elif then:
            then()

    def confirm(self, text):
        return QtWidgets.QMessageBox.question(self, "Vitrine", text) == QtWidgets.QMessageBox.Yes

    def confirm_run(self, text, cmd):
        if self.confirm(text):
            self.lifecycle(cmd, "apply")

    def start_vm(self):
        cmd = self.vm.get("start")
        if not cmd:
            self.msg("No start command for this VM (config.json: \"start\")")
            return
        self.fire("before_start", then=lambda: self.lifecycle(cmd, "start"))

    def toggle_pause(self):
        self.qmp.call("cont" if self.state == "paused" else "stop")

    def reset_vm(self):
        if self.confirm("Restart the VM? It resets at once, like the reset button."):
            self.qmp.call("system_reset")
            self.fire("on_reset")

    def ask_stop(self):
        """'guest' | 'all' | None"""
        box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Question, "Vitrine", "Shut the guest down gracefully?", parent=self)
        yes = box.addButton("Shut down", QtWidgets.QMessageBox.AcceptRole)
        full = box.addButton("Shut down + stop container", QtWidgets.QMessageBox.AcceptRole) if self.vm.get("stop_all") else None
        box.addButton(QtWidgets.QMessageBox.Cancel)
        box.exec()
        return "guest" if box.clickedButton() is yes else "all" if full is not None and box.clickedButton() is full else None

    def stop_vm(self):
        what = self.ask_stop()
        if what == "guest":
            self.graceful_shutdown()
        elif what == "all":
            self.lifecycle(self.vm["stop_all"], "stop")

    def graceful_shutdown(self):
        """What macbox down does first: a shutdown over ssh (macOS answers the ACPI power button with a dialog and waits).
        Without ssh, or if it fails, the ACPI power button."""
        cmd = self.vm.get("shutdown") or "sudo -n shutdown -h now"
        qmp = self.qmp
        if self.vm.get("ssh") and self.ssh(
            cmd, done=lambda c, o, e: (self.msg("shutting down...") if c in (0, 255) else qmp.call("system_powerdown"))
        ):
            return
        qmp.call("system_powerdown")

    def kill_vm(self):
        if self.confirm("Force stop? QEMU ends at once and the guest can lose unsaved data."):
            self.qmp.call("quit")
