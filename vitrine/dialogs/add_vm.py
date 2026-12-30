"""Add an existing QEMU VM: its QMP socket and a connection test."""

import os
import re

from PySide6 import QtCore, QtGui, QtWidgets

from .. import config
from ..qmp import Offline, Qmp, read_ppm
from ..qt import Q
from ..theme import QSS
from ..widgets import fit_dialog, group, hint, hrow, scroll_body


class AddVmDialog(QtWidgets.QDialog):
    """Basic setup of any QEMU VM: its QMP socket, where QEMU can write frames, optional ssh host and start/stop commands."""

    def __init__(self, parent, taken):
        super().__init__(parent)
        self.taken = set(taken)
        self.setWindowTitle("Add a QEMU VM")
        self.resize(700, 640)
        self.setMinimumSize(520, 320)
        self.setStyleSheet(QSS)
        E = QtWidgets.QLineEdit
        self.name, self.qmp, self.frames = E(placeholderText="my-vm"), E(placeholderText=f"{config.RUN}/my-vm.qmp"), E(config.RUN)
        self.ssh = E(placeholderText="optional: an ssh host (clipboard, files and guest volume use it)")
        self.start = E(placeholderText="optional: the command that starts the VM")
        self.stop_all = E(placeholderText="optional: the command that stops it and everything around it")
        self.shutdown = E(placeholderText="optional: guest shutdown command over ssh (default: sudo -n shutdown -h now)")
        self.flags = E(readOnly=True)
        self.qmp.textChanged.connect(self.show_flags)
        browse = QtWidgets.QPushButton("Browse...")
        browse.clicked.connect(lambda: self.qmp.setText(QtWidgets.QFileDialog.getOpenFileName(self, "QMP socket", config.RUN)[0] or self.qmp.text()))
        copy = QtWidgets.QPushButton("Copy")
        copy.clicked.connect(lambda: QtWidgets.QApplication.clipboard().setText(self.flags.text()))
        self.report = QtWidgets.QLabel("", objectName="hint", wordWrap=True)
        self.report.setTextInteractionFlags(Q.TextSelectableByMouse)
        test, cancel, add = (
            QtWidgets.QPushButton("Test connection"),
            QtWidgets.QPushButton("Cancel"),
            QtWidgets.QPushButton("Add VM", objectName="primary"),
        )
        test.clicked.connect(self.test)
        cancel.clicked.connect(self.reject)
        add.clicked.connect(self.accept_checked)
        docs = QtWidgets.QPushButton("QMP documentation")
        docs.clicked.connect(lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl(config.QMP_DOCS)))
        outer, lay, self.sa = scroll_body(self)
        lay.addWidget(QtWidgets.QLabel("Add a QEMU VM", objectName="h1"))
        lay.addWidget(
            hint(
                "Any QEMU VM with a QMP socket works: Vitrine shows its screen, sends input and controls it through standard QMP. "
                "Start QEMU with the flag below (any display, or -display none), then fill this in."
            )
        )
        lay.addWidget(group("Flag QEMU needs", hrow(self.flags, copy)))
        lay.addWidget(
            group(
                "This VM",
                ("Name", self.name),
                ("QMP socket", hrow(self.qmp, browse)),
                ("Frame folder", self.frames),
                hint(
                    "The frame folder is where QEMU writes screen captures for Vitrine: a folder the QEMU process can write and you can read. "
                    "For QEMU in a container, a folder the container sees at the same path."
                ),
            )
        )
        lay.addWidget(
            group(
                "Optional",
                ("SSH host", self.ssh),
                ("Start command", self.start),
                ("Stop command", self.stop_all),
                ("Guest shutdown", self.shutdown),
                hint("Without a start command Vitrine can still view and control a VM you start yourself."),
            )
        )
        lay.addStretch()
        self.report.setContentsMargins(28, 0, 28, 0)
        outer.addWidget(self.report)
        bar = QtWidgets.QHBoxLayout()
        bar.setContentsMargins(28, 0, 28, 0)
        bar.addWidget(test)
        bar.addWidget(docs)
        bar.addStretch()
        bar.addWidget(cancel)
        bar.addWidget(add)
        outer.addLayout(bar)
        self.show_flags()
        QtCore.QTimer.singleShot(0, lambda: fit_dialog(self, self.sa))

    def show_flags(self):
        self.flags.setText(f"-qmp unix:{self.qmp.text().strip() or config.RUN + '/my-vm.qmp'},server=on,wait=off")

    def test(self):
        path, fd = self.qmp.text().strip(), self.frames.text().strip() or config.RUN
        if not path:
            return self.report.setText("Enter the QMP socket first.")
        lines = []
        try:
            q = Qmp(path)
            lines.append(f"QMP answers: the VM is {q.call('query-status')['return']['status']}.")
            os.makedirs(fd, exist_ok=True)
            shot = os.path.join(fd, "vitrine-test.ppm")
            r = q.call("screendump", filename=shot)
            if "error" in r:
                lines.append(f"Screen capture failed: {r['error'].get('desc', r['error'])}")
            elif not os.path.exists(shot):
                lines.append(
                    "QEMU reported success but the file is not in the frame folder: QEMU is probably in a container or another user's session. Use a folder it shares with you."
                )
            else:
                img = read_ppm(open(shot, "rb").read())
                lines.append(f"Screen capture works: {img.width()}x{img.height()}.")
                os.remove(shot)
        except Offline:
            lines.append("Nothing is listening on that socket. Start QEMU with the flag above first.")
        except (OSError, ValueError, KeyError) as e:
            lines.append(f"Failed: {e}")
        self.report.setText("\n".join(lines))

    def accept_checked(self):
        n = self.name.text().strip()
        if not re.fullmatch(r"[A-Za-z0-9._-]+", n):
            return self.report.setText("The name may use letters, digits, dot, dash and underscore.")
        if n in self.taken:
            return self.report.setText(f"There is already a VM called {n}.")
        if not self.qmp.text().strip():
            return self.report.setText("Enter the QMP socket.")
        self.accept()

    def values(self):
        v = {
            "qmp": self.qmp.text().strip(),
            "frame_dir": self.frames.text().strip() or config.RUN,
            "ssh": self.ssh.text().strip(),
            "start": self.start.text().strip(),
            "stop_all": self.stop_all.text().strip(),
            "shutdown": self.shutdown.text().strip(),
        }
        return self.name.text().strip(), {k: x for k, x in v.items() if x}
