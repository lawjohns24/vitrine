"""Sound for macbox VMs: the optional patch, one VM at a time."""

import subprocess

from PySide6 import QtGui, QtWidgets

from .. import config, macboxvm
from ..config import write_env
from ..qt import Q
from ..theme import QSS
from ..widgets import hint


class SoundPatchDialog(QtWidgets.QDialog):
    """Sound, one macOS VM at a time. Every Vitrine-made macOS VM has its own copy of macbox, so the optional patch goes into that copy only;
    the first install's patch lives in your own macbox checkout. Not part of macbox, not supported by it."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Sound for macbox VMs")
        self.resize(900, 640)
        self.setStyleSheet(QSS)
        self.table = QtWidgets.QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["VM", "Sound", "Patch in its macbox", "Its copy of macbox"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 190)
        self.table.setColumnWidth(1, 70)
        self.table.setColumnWidth(2, 170)
        self.state = QtWidgets.QLabel("", objectName="hint", wordWrap=True)
        self.patch = QtWidgets.QPlainTextEdit(readOnly=True)
        self.patch.setFont(QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.FixedFont))
        try:
            self.patch.setPlainText(open(macboxvm.AUDIO_PATCH).read())
        except OSError:
            self.patch.setPlainText("(the patch file is missing)")
        self.remove_b, close = QtWidgets.QPushButton("Remove the patch from the selected VM's macbox"), QtWidgets.QPushButton(
            "Close", objectName="primary"
        )
        self.remove_b.clicked.connect(self.remove)
        close.clicked.connect(self.accept)
        self.table.itemChanged.connect(self.changed)
        self.table.itemSelectionChanged.connect(self.refresh)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 16)
        lay.setSpacing(12)
        lay.addWidget(QtWidgets.QLabel("Sound for macbox VMs", objectName="h1"))
        lay.addWidget(
            hint(
                "Sound is a per-VM choice. macOS 26 has a built-in virtio-sound driver and macbox does not turn it on; the patch that does is NOT part of the original macbox project "
                "and macbox does not support it. Ticking a VM installs the patch into that VM's own copy of macbox (one file, macbox) and turns sound on for it; "
                "other VMs are not touched. It applies the next time the VM starts."
            )
        )
        lay.addWidget(self.table)
        lay.addWidget(self.state)
        lay.addWidget(self.patch, 1)
        bar = QtWidgets.QHBoxLayout()
        bar.addWidget(self.remove_b)
        bar.addStretch()
        bar.addWidget(close)
        lay.addLayout(bar)
        self.load()

    @staticmethod
    def repo_of(inst):
        return inst.get("repo") or macboxvm.checkout()

    def load(self):
        self.table.blockSignals(True)
        self.insts = macboxvm.installs(config.ENV_PATH)
        self.table.setRowCount(len(self.insts))
        for r, i in enumerate(self.insts):
            repo = self.repo_of(i)
            st = macboxvm.sound_state(repo)
            c = QtWidgets.QTableWidgetItem("")
            c.setFlags(Q.ItemIsUserCheckable | Q.ItemIsEnabled | Q.ItemIsSelectable)
            c.setCheckState(Q.Checked if i["env"].get("MACBOX_AUDIO") == "on" else Q.Unchecked)
            self.table.setItem(r, 0, QtWidgets.QTableWidgetItem(i["name"] + ("  (first install)" if i["default"] else "")))
            self.table.setItem(r, 1, c)
            self.table.setItem(
                r,
                2,
                QtWidgets.QTableWidgetItem(
                    {"applied": "installed", "available": "not installed", "incompatible": "does not apply", "none": "no macbox found"}[st]
                ),
            )
            self.table.setItem(r, 3, QtWidgets.QTableWidgetItem(repo or ""))
        self.table.blockSignals(False)
        self.refresh()

    def row(self):
        r = self.table.currentRow()
        return self.insts[r] if 0 <= r < len(self.insts) else None

    def refresh(self):
        i = self.row()
        on = i is not None and macboxvm.parse(i["path"]).get("MACBOX_AUDIO") == "on"
        st = macboxvm.sound_state(self.repo_of(i)) if i else "none"
        self.remove_b.setEnabled(bool(i) and st == "applied" and not on)
        self.remove_b.setToolTip("" if not on else "Turn sound off for this VM first")
        self.state.setText(
            "Select a VM to see its macbox copy."
            if not i
            else f"{i['name']}: patch {'installed' if st == 'applied' else 'not installed'} in {self.repo_of(i)}; sound {'on' if on else 'off'}."
        )

    def changed(self, item):
        if item.column() != 1:
            return
        inst = self.insts[item.row()]
        repo = self.repo_of(inst)
        on = item.checkState() == Q.Checked
        if on:
            st = macboxvm.sound_state(repo)
            if st == "available":
                if (
                    QtWidgets.QMessageBox.question(
                        self,
                        "Sound for macbox VMs",
                        f"Install the sound patch into {inst['name']}'s own copy of macbox ({repo})? "
                        "It edits one file, and it is not part of the macbox project or supported by it.",
                    )
                    != QtWidgets.QMessageBox.Yes
                ):
                    return self.undo(item)
                good, err = macboxvm.apply_sound(repo)
                if not good:
                    QtWidgets.QMessageBox.warning(self, "Sound for macbox VMs", err or "git apply failed")
                    return self.undo(item)
            elif st != "applied":
                QtWidgets.QMessageBox.warning(self, "Sound for macbox VMs", "The sound patch cannot be installed on this macbox.")
                return self.undo(item)
        write_env({"MACBOX_AUDIO": "on" if on else "off"}, inst["path"])
        self.load()

    def undo(self, item):
        self.table.blockSignals(True)
        item.setCheckState(Q.Unchecked)
        self.table.blockSignals(False)
        self.refresh()

    def remove(self):
        i = self.row()
        if not i:
            return
        r = subprocess.run(["git", "-C", self.repo_of(i), "apply", "-R", macboxvm.AUDIO_PATCH], capture_output=True, text=True)
        if r.returncode != 0:
            QtWidgets.QMessageBox.warning(self, "Sound for macbox VMs", r.stderr.strip() or "git apply -R failed")
        self.load()
