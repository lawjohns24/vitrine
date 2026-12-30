"""Sound for macbox VMs that are set up, one VM at a time."""

from PySide6 import QtWidgets

from .. import config, macboxvm
from ..qt import Q
from ..widgets import hint


class SoundDialog(QtWidgets.QDialog):
    """Sound, one macOS VM at a time, once macOS is set up. Not supported by macbox."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Sound for macbox VMs")
        self.resize(640, 420)
        self.table = QtWidgets.QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["VM", "Sound"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 420)
        close = QtWidgets.QPushButton("Close", objectName="primary")
        close.clicked.connect(self.accept)
        self.table.itemChanged.connect(self.changed)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 16)
        lay.setSpacing(12)
        lay.addWidget(QtWidgets.QLabel("Sound for macbox VMs", objectName="h1"))
        lay.addWidget(
            hint(
                "Sound is a per-VM choice, offered once macOS is set up. macOS 26 has a built-in virtio-sound driver and macbox does not turn it on; "
                "macbox does not support this. Ticking a VM adds a few lines of Vitrine's to that VM's macbox script and turns its sound setting on. "
                "It applies after the VM is stopped and started again. Untick before updating macbox."
            )
        )
        lay.addWidget(self.table, 1)
        bar = QtWidgets.QHBoxLayout()
        bar.addStretch()
        bar.addWidget(close)
        lay.addLayout(bar)
        self.load()

    def load(self):
        self.table.blockSignals(True)
        self.insts = macboxvm.installs(config.ENV_PATH)
        self.table.setRowCount(len(self.insts))
        for r, i in enumerate(self.insts):
            on = config.sound_on(i)
            c = QtWidgets.QTableWidgetItem("" if i["created"] else "after setup")
            c.setFlags(Q.ItemIsUserCheckable | Q.ItemIsEnabled if i["created"] or on else Q.NoItemFlags)
            c.setCheckState(Q.Checked if on else Q.Unchecked)
            self.table.setItem(r, 0, QtWidgets.QTableWidgetItem(i["name"] + ("  (first install)" if i["default"] else "")))
            self.table.setItem(r, 1, c)
        self.table.blockSignals(False)

    def changed(self, item):
        if item.column() != 1:
            return
        try:
            config.set_sound(self.insts[item.row()], item.checkState() == Q.Checked)
        except (ValueError, OSError) as e:
            QtWidgets.QMessageBox.warning(self, "Sound for macbox VMs", str(e))
        self.load()
