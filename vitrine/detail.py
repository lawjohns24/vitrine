"""The page for one VM: setup, state, buttons and notes."""

from PySide6 import QtCore, QtWidgets

from .qt import Q
from .theme import light_color, QSS
from .vminfo import describe_vm
from .widgets import group


class VmDetail(QtWidgets.QScrollArea):
    """One VM: its setup, its state, the buttons that matter, and notes that are saved with it."""

    def __init__(self, panel):
        super().__init__()
        self.panel, self.name = panel, None
        self.setWidgetResizable(True)
        self.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.setStyleSheet(QSS)
        self.setHorizontalScrollBarPolicy(Q.ScrollBarAlwaysOff)
        body = QtWidgets.QWidget()
        self.lay = QtWidgets.QVBoxLayout(body)
        self.lay.setContentsMargins(32, 26, 32, 22)
        self.lay.setSpacing(14)
        self.title = QtWidgets.QLabel("", objectName="h1")
        self.state = QtWidgets.QLabel("", objectName="hint")
        self.state.setTextFormat(Q.RichText)
        self.lay.addWidget(self.title)
        self.lay.addWidget(self.state)
        B = QtWidgets.QPushButton
        self.b_screen = B("Open screen", objectName="primary")
        self.b_install = B("Install macOS...", objectName="primary")
        self.b_start, self.b_stop, self.b_kill, self.b_settings, self.b_remove = (
            B("Start"),
            B("Stop"),
            B("Force stop"),
            B("Settings..."),
            B("Remove..."),
        )
        self.b_screen.clicked.connect(lambda: panel.open_vm(self.name))
        self.b_install.clicked.connect(lambda: panel.continue_macbox(self.name))
        for b, k in ((self.b_start, "start"), (self.b_stop, "stop"), (self.b_kill, "kill")):
            b.clicked.connect(lambda _=False, k=k: panel.acts[k].trigger())
        self.b_settings.clicked.connect(lambda: panel.open_settings())
        self.b_remove.clicked.connect(lambda: panel.remove_named(self.name))
        row = QtWidgets.QHBoxLayout()
        for b in (self.b_install, self.b_screen, self.b_start, self.b_stop, self.b_kill):
            row.addWidget(b)
        row.addStretch()
        row.addWidget(self.b_settings)
        row.addWidget(self.b_remove)
        self.lay.addLayout(row)
        self.groups = QtWidgets.QVBoxLayout()
        self.groups.setSpacing(14)
        self.lay.addLayout(self.groups)
        self.notes = QtWidgets.QPlainTextEdit(
            placeholderText="Notes about this VM: what is on it, how it was set up, passwords you do not want to forget the place of... (saved automatically)"
        )
        self.notes.setMinimumHeight(150)
        self.save_timer = QtCore.QTimer(self, singleShot=True, interval=600, timeout=self.save_note)
        self.notes.textChanged.connect(self.save_timer.start)
        self.lay.addWidget(group("Notes", self.notes))
        self.lay.addStretch()
        self.setWidget(body)

    def show_vm(self, vm):
        self.save_note()
        self.name = vm["name"]
        self.title.setText(vm["name"])
        while self.groups.count():
            it = self.groups.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for title, rows in describe_vm(vm):
            g = QtWidgets.QGroupBox(title)
            f = QtWidgets.QFormLayout(g)
            f.setHorizontalSpacing(20)
            f.setVerticalSpacing(8)
            f.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
            for k, v in rows:
                lab = QtWidgets.QLabel(str(v), objectName="val", wordWrap=True)
                lab.setTextInteractionFlags(Q.TextSelectableByMouse)
                f.addRow(k, lab)
            self.groups.addWidget(g)
        self.notes.blockSignals(True)
        self.notes.setPlainText(self.panel.cfg.get("notes", {}).get(vm["name"], ""))
        self.notes.blockSignals(False)
        pending = vm.get("macbox") and not vm.get("created", True)
        self.b_install.setVisible(bool(pending))
        self.b_remove.setVisible(True)
        known = self.panel.sidebar.states.get(vm["name"])
        self.update_live(
            {"busy": "running"}.get(known, known) or (self.panel.state if self.panel.vm is vm else "off"),
            self.panel.stats if self.panel.vm is vm else {},
        )

    def update_live(self, state, stats):
        pretty = {"running": "Running", "paused": "Suspended", "suspended": "Suspended", "off": "Off"}.get(state, state)
        vm = self.panel.vms.get(self.name, {})
        if vm.get("macbox") and not vm.get("created", True):
            pretty, state = "Setup pending", "pending"
        extra = ""
        if state in ("running", "paused", "suspended") and stats:
            extra = f" &nbsp;·&nbsp; {self.panel.size_txt or '?'}, {stats.get('vcpus', '?')} vCPUs, {stats.get('ram_mb', '?')} MB"
        self.state.setText(f'<span style="color:{light_color(state).name()}; font-size:16px">●</span> &nbsp;{pretty}{extra}')
        pending = state == "pending"
        self.b_start.setEnabled(state == "off" and bool(vm.get("start")) and not pending)
        self.b_stop.setEnabled(state in ("running", "paused", "suspended"))
        self.b_kill.setEnabled(state in ("running", "paused", "suspended"))
        self.b_screen.setEnabled(not pending)

    def save_note(self):
        self.save_timer.stop()
        if self.name is not None and self.notes.toPlainText() != self.panel.cfg.get("notes", {}).get(self.name, ""):
            self.panel.set_note(self.name, self.notes.toPlainText())
