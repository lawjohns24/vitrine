"""Background threads: VM states, the scan for installed VMs, a VM's devices, and the update check."""

import os
import subprocess

from PySide6 import QtCore

from . import devices, scan, updates
from .qmp import Offline, Qmp


class StateWorker(QtCore.QThread):
    """Asks each VM's QMP socket for its state, off the GUI thread, for the VM list."""

    done = QtCore.Signal(dict)

    def __init__(self, items):
        super().__init__()
        self.items = items

    def run(self):
        out = {}
        for name, path in self.items:
            st = "off"
            if path and os.path.exists(path):
                try:
                    st = Qmp(path).call("query-status").get("return", {}).get("status", "off")
                except Offline as e:
                    st = "off" if e.refused else "busy"
                except (OSError, ValueError):
                    st = "busy"
            out[name] = st
        self.done.emit(out)


class ScanWorker(QtCore.QThread):
    done = QtCore.Signal(list)

    def __init__(self, known_qmp, known_disks):
        super().__init__()
        self.known = (known_qmp, known_disks)

    def run(self):
        try:
            self.done.emit(scan.scan(*self.known))
        except Exception as e:  # a scan must never take the app down
            self.done.emit([{"kind": "error", "name": "scan failed", "detail": str(e)}])


class DeviceWorker(QtCore.QThread):
    """Asks the selected VM what devices it has, off the GUI thread."""

    done = QtCore.Signal(str, dict)

    def __init__(self, name, path):
        super().__init__()
        self.name, self.path = name, path

    def run(self):
        try:
            info = devices.probe(Qmp(self.path))
        except (Offline, OSError, ValueError, KeyError):
            info = {"ok": False, "disks": [], "cds": [], "usb": [], "nics": []}
        self.done.emit(self.name, info)


class UpdateWorker(QtCore.QThread):
    """Checks for a Vitrine update, or installs the one that was found, off the GUI thread."""

    done = QtCore.Signal(dict)

    def __init__(self, mode, info=None):
        super().__init__()
        self.mode, self.info = mode, info

    def run(self):
        try:
            self.done.emit(updates.check() if self.mode == "check" else updates.apply(self.info))
        except (OSError, subprocess.SubprocessError) as e:
            self.done.emit({"state": "error", "ok": False, "text": str(e)})
