"""What a scan of this computer found, to import."""

from PySide6 import QtWidgets

from ..qt import Q
from ..theme import QSS
from ..widgets import hint
from ..workers import ScanWorker


class ScanDialog(QtWidgets.QDialog):
    """What a scan of this computer found: tick what to import."""

    def __init__(self, parent, known_qmp, known_disks):
        super().__init__(parent)
        self.setWindowTitle("Scan for installed VMs")
        self.resize(780, 520)
        self.setStyleSheet(QSS)
        self.found = []
        self.status = QtWidgets.QLabel(
            "Looking for running QEMU VMs, run scripts, VMs Vitrine made, disk images and libvirt domains...", objectName="hint", wordWrap=True
        )
        self.list = QtWidgets.QListWidget()
        self.import_b, cancel, self.again = (
            QtWidgets.QPushButton("Import selected", objectName="primary"),
            QtWidgets.QPushButton("Close"),
            QtWidgets.QPushButton("Scan again"),
        )
        self.import_b.setEnabled(False)
        self.import_b.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        self.again.clicked.connect(self.start)
        self.all_b = QtWidgets.QPushButton("Select all")
        self.all_b.clicked.connect(lambda: [self.list.item(i).setCheckState(Q.Checked) for i in range(self.list.count())])
        self.known = (known_qmp, known_disks)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 16)
        lay.setSpacing(12)
        lay.addWidget(QtWidgets.QLabel("Scan for installed VMs", objectName="h1"))
        lay.addWidget(self.status)
        lay.addWidget(self.list, 1)
        lay.addWidget(
            hint(
                "Running VMs, run scripts and VMs Vitrine made are added as they are. A disk image or a libvirt domain's disk opens New VM with that disk filled in, "
                "so Vitrine makes its own run.sh and leaves the original alone. Do not run one disk in two places at once."
            )
        )
        bar = QtWidgets.QHBoxLayout()
        bar.addWidget(self.again)
        bar.addWidget(self.all_b)
        bar.addStretch()
        bar.addWidget(cancel)
        bar.addWidget(self.import_b)
        lay.addLayout(bar)
        self.start()

    def start(self):
        self.list.clear()
        self.import_b.setEnabled(False)
        self.again.setEnabled(False)
        self.status.setText("Scanning...")
        self.worker = ScanWorker(*self.known)
        self.worker.done.connect(self.show_found)
        self.worker.start()

    def show_found(self, found):
        self.found = found
        self.again.setEnabled(True)
        labels = {
            "running": "Running QEMU",
            "script": "Run script",
            "vitrine": "Made by Vitrine",
            "disk": "Disk image",
            "libvirt": "libvirt domain",
            "error": "Error",
        }
        for c in found:
            it = QtWidgets.QListWidgetItem(f"{c['name']}   [{labels.get(c['kind'], c['kind'])}]\n{c['detail']}")
            it.setFlags(it.flags() | Q.ItemIsUserCheckable)
            it.setCheckState(Q.Unchecked)
            it.setData(Q.UserRole, c)
            self.list.addItem(it)
        self.status.setText(
            f"{len(found)} found that are not in the list yet." if found else "Nothing new found. Anything already in the VM list is left out."
        )
        self.import_b.setEnabled(bool(found))

    def chosen(self):
        return [self.list.item(i).data(Q.UserRole) for i in range(self.list.count()) if self.list.item(i).checkState() == Q.Checked]
