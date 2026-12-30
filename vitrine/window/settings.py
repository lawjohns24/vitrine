"""The Settings and Monitor windows, hooks and actions, and the macbox settings page."""

import json
import os
import shlex

from PySide6 import QtCore, QtGui, QtWidgets

from .. import config
from ..config import EVENTS, read_env, save_cfg, write_env
from ..keys import combo_events, text_events
from ..qmp import Offline
from ..qt import Q
from ..widgets import group, hint, hrow


class SettingsMixin:
    """The Settings and Monitor windows, hooks and actions, and the macbox settings page."""

    ENV_KEYS = [
        ("MACBOX_RESOLUTION", "Resolution (WxH)", []),
        ("MACBOX_REFRESH", "Refresh (Hz)", []),
        ("MACBOX_AUDIO", "Audio (virtio-sound)", ["on", "off"]),
        ("MACBOX_COHERENT", "Coherent", ["auto", "on", "off"]),
        ("MACBOX_VIDEO", "Hardware video", ["on", "off"]),
        ("MACBOX_GPU_TUNING", "GPU tuning", ["auto", "on", "off"]),
        ("MACBOX_DISK_CACHE", "Disk cache", ["none", "writeback", "unsafe"]),
        ("MACBOX_CPUSET", "Pin host CPUs (taskset list)", []),
        ("MACBOX_VIEW_SWITCH", "View switch", ["on", "off"]),
    ]

    def edit_config(self):
        save_cfg(self.cfg)
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(config.CFG_PATH))
        self.msg(f"opened {config.CFG_PATH}; then VM > Switch VM > Reload the VM list")

    def _page(self, title, blurb=""):
        sa = QtWidgets.QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QtWidgets.QFrame.NoFrame)
        sa.setHorizontalScrollBarPolicy(Q.ScrollBarAlwaysOff)
        body = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(body)
        lay.setContentsMargins(32, 26, 32, 22)
        lay.setSpacing(16)
        lay.addWidget(QtWidgets.QLabel(title, objectName="h1"))
        if blurb:
            lay.addWidget(hint(blurb))
        sa.setWidget(body)
        return sa, lay

    def _build_settings(self):
        d = self.settings = QtWidgets.QDialog(self)
        d.setWindowTitle("Vitrine Settings")
        d.resize(900, 640)
        d.setMinimumSize(740, 500)
        self.nav = QtWidgets.QListWidget(objectName="nav")
        self.nav.setFixedWidth(220)
        self.nav.setIconSize(QtCore.QSize(18, 18))
        self.stack = QtWidgets.QStackedWidget()
        self.pages, foot = {}, {}

        def add(name, icon, widget):
            it = QtWidgets.QListWidgetItem(self._icon(icon), name)
            it.setData(Q.UserRole, icon)  # redrawn when the look changes
            self.nav.addItem(it)
            self.pages[name] = self.stack.addWidget(widget)

        G, H = group, hint

        # Display
        self.sc = QtWidgets.QComboBox()
        self.sc.addItems(["fit", "1:1", "stretch"])
        self.fps_sl = QtWidgets.QSlider(Q.Horizontal, minimum=5, maximum=60)
        self.idle_sl = QtWidgets.QSlider(Q.Horizontal, minimum=1, maximum=30)
        self.fps_lb, self.idle_lb = QtWidgets.QLabel(), QtWidgets.QLabel()
        self.smooth = QtWidgets.QCheckBox("Smooth scaling")
        self.show_stats = QtWidgets.QCheckBox("Show the stats overlay")
        self.hidecur = QtWidgets.QCheckBox("Hide the host cursor over the view")
        pg, lay = self._page("Display", "How the VM's screen is drawn. Changes apply at once.")
        lay.addWidget(G("Picture", ("Scaling", self.sc), self.smooth, self.show_stats, self.hidecur))
        lay.addWidget(
            G(
                "Frame rate",
                ("While you use it", hrow(self.fps_sl, self.fps_lb)),
                ("While in the background", hrow(self.idle_sl, self.idle_lb)),
                H("Frames come from QMP screendump. A screen that has not changed costs no decoding, and a minimised window polls once a second."),
            )
        )
        lay.addStretch()
        add("Display", "vm", pg)
        self.sc.currentTextChanged.connect(lambda t: (setattr(self.view, "scale_mode", t), self.view.update(), self.remember("scale", t)))
        self.fps_sl.valueChanged.connect(lambda v: (setattr(self.thread, "fps", v), self.fps_lb.setText(f"{v} fps"), self.remember("fps", v)))
        self.idle_sl.valueChanged.connect(
            lambda v: (setattr(self.thread, "idle_fps", v), self.idle_lb.setText(f"{v} fps"), self.remember("idle_fps", v))
        )
        self.smooth.toggled.connect(lambda v: (setattr(self.view, "smooth", v), self.view.update(), self.remember("smooth", v)))
        self.show_stats.toggled.connect(lambda v: (setattr(self.view, "show_stats", v), self.view.update(), self.remember("stats", v)))
        self.hidecur.toggled.connect(lambda v: (self.view.set_cursor_hidden(v), self.remember("hide_cursor", v)))

        add("Appearance", "theme", self._build_appearance())

        # Input
        self.ctrl_cmd = QtWidgets.QCheckBox("Ctrl acts as Cmd (Ctrl+C copies, like on a Mac)")
        self.ctrl_cmd.toggled.connect(lambda v: (setattr(self.view, "ctrl_as_cmd", v), self.remember("ctrl_cmd", v)))
        self.type_edit = QtWidgets.QLineEdit(placeholderText="text to type into the guest")
        type_btn = QtWidgets.QPushButton("Type")
        type_btn.clicked.connect(lambda: self.send_steps(text_events(self.type_edit.text())))
        self.type_edit.returnPressed.connect(type_btn.click)
        pg, lay = self._page("Input", "Keyboard and mouse go to the guest through QMP. Click the view to give it the keyboard.")
        lay.addWidget(
            G(
                "Keyboard",
                self.ctrl_cmd,
                H("Capture keys (toolbar) sends everything, Super and Alt+Tab included. Ctrl+Alt+G releases it; Ctrl+Alt+F is full screen."),
            )
        )
        lay.addWidget(G("Type text", hrow(self.type_edit, type_btn), H("ASCII only. Use the clipboard for anything else.")))
        lay.addStretch()
        add("Input", "keys", pg)

        # Audio
        self.vol = QtWidgets.QSlider(Q.Horizontal, minimum=0, maximum=100)
        self.vol_lb = QtWidgets.QLabel("")
        self.vol.sliderReleased.connect(self.set_guest_volume)
        self.mute = QtWidgets.QCheckBox("Mute the guest")
        self.mute.clicked.connect(self.set_guest_volume)
        self.hostmute = QtWidgets.QCheckBox("Mute this VM's sound on the host")
        self.hostmute.clicked.connect(self.set_host_mute)
        rd = QtWidgets.QPushButton("Read from guest")
        rd.clicked.connect(self.read_guest_volume)
        pg, lay = self._page("Audio", "Sound comes from the VM's virtio-sound device. Guest volume is read and set over ssh.")
        lay.addWidget(G("Guest", ("Output volume", hrow(self.vol, self.vol_lb)), self.mute, rd))
        lay.addWidget(G("This computer", self.hostmute, H("Works while the guest is playing sound: the stream only exists then.")))
        lay.addStretch()
        add("Audio", "audio", pg)

        # Clipboard and files
        self.clip_auto = QtWidgets.QCheckBox("Sync when focus changes")
        self.clip_auto.toggled.connect(lambda v: self.remember("clip_auto", v))
        a, b = QtWidgets.QPushButton("Send host clipboard to guest"), QtWidgets.QPushButton("Get guest clipboard")
        a.clicked.connect(lambda: self.push_clip())
        b.clicked.connect(lambda: self.pull_clip())
        self.guest_dir = QtWidgets.QLineEdit()
        up, down = QtWidgets.QPushButton("Send files..."), QtWidgets.QPushButton("Fetch a file...")
        up.clicked.connect(lambda: self.upload_files(QtWidgets.QFileDialog.getOpenFileNames(self, "Send to guest")[0]))
        down.clicked.connect(self.download_file)
        pg, lay = self._page("Clipboard & files", "Both use the VM's ssh host (pbcopy and pbpaste, scp).")
        lay.addWidget(
            G("Clipboard", self.clip_auto, H("Host to guest when this window gains focus, guest to host when it loses it. Text only."), hrow(a, b))
        )
        lay.addWidget(G("Files", ("Guest folder", self.guest_dir), hrow(up, down), H("You can also drop files on the view.")))
        lay.addStretch()
        add("Clipboard & files", "clip", pg)

        # Hooks and actions
        self.hook_edits = {k: QtWidgets.QLineEdit() for k, _ in EVENTS}
        self.act_table = QtWidgets.QTableWidget(0, 3)
        self.act_table.setHorizontalHeaderLabels(["Name", "Kind", "Payload"])
        self.act_table.horizontalHeader().setStretchLastSection(True)
        self.act_table.verticalHeader().hide()
        self.act_table.setAlternatingRowColors(True)
        self.act_table.setMinimumHeight(170)
        add_b, del_b, save_b = QtWidgets.QPushButton("Add"), QtWidgets.QPushButton("Remove"), QtWidgets.QPushButton("Save", objectName="primary")
        add_b.clicked.connect(lambda: self.add_action_row("", "qmp", ""))
        del_b.clicked.connect(lambda: self.act_table.removeRow(self.act_table.currentRow()))
        save_b.clicked.connect(self.save_hooks)
        pg, lay = self._page(
            "Hooks & actions", "Per VM, saved in config.json. Hooks run when the VM changes state; actions are menu entries you can run on demand."
        )
        lay.addWidget(
            G(
                "Event hooks",
                *[(label, self.hook_edits[k]) for k, label in EVENTS],
                H("Run with sh -c. Environment: VM_NAME, VM_EVENT, VM_STATE, VM_QMP."),
            )
        )
        lay.addWidget(
            G(
                "Custom actions",
                self.act_table,
                hrow(add_b, del_b),
                H(
                    'Kind: qmp = {"execute": ..., "arguments": {...}}, hmp = a monitor line, shell = a command, keys = meta_l+spc. They show in the Actions menu and the quick bar.'
                ),
            )
        )
        lay.addStretch()
        add("Hooks & actions", "bolt", pg)
        foot[self.pages["Hooks & actions"]] = [save_b]

        # VM (macbox.env)
        self.env_widgets = {}
        env = read_env()
        labels = {k: (lab, opts) for k, lab, opts in self.ENV_KEYS}

        def env_row(key):
            label, opts = labels[key]
            if opts:
                w = QtWidgets.QComboBox(editable=True)
                w.addItems(opts)
                w.setCurrentText(env.get(key, ""))
            else:
                w = QtWidgets.QLineEdit(env.get(key, ""))
            self.env_widgets[key] = w
            return (label, w)

        res, save, restart = (
            QtWidgets.QPushButton("Apply resolution now"),
            QtWidgets.QPushButton("Save"),
            QtWidgets.QPushButton("Save and restart", objectName="primary"),
        )
        res.setToolTip("macbox resolution: restarts a running VM")
        res.clicked.connect(
            lambda: self.confirm_run(
                "Change the resolution? macbox restarts a running VM.", self.mbcmd(f"resolution {shlex.quote(self.env_val('MACBOX_RESOLUTION'))}")
            )
        )
        save.clicked.connect(lambda: self.save_env())
        restart.clicked.connect(lambda: self.save_env(restart=True))
        pg, lay = self._page(
            "VM (macbox)",
            f"These are macbox's own settings ({config.ENV_PATH}). They apply when the VM next starts. CPUs and memory are set when the VM is created.",
        )
        self.env_blurb = pg.widget().layout().itemAt(1).widget()
        self.env_note = H("This VM is not managed by macbox, so it has no macbox settings.")
        lay.addWidget(self.env_note)
        lay.addWidget(G("Display", *[env_row(k) for k in ("MACBOX_RESOLUTION", "MACBOX_REFRESH", "MACBOX_COHERENT", "MACBOX_VIEW_SWITCH")]))
        lay.addWidget(G("Performance", *[env_row(k) for k in ("MACBOX_GPU_TUNING", "MACBOX_VIDEO", "MACBOX_DISK_CACHE", "MACBOX_CPUSET")]))
        lay.addWidget(
            G(
                "Audio",
                env_row("MACBOX_AUDIO"),
                H(
                    "Sound for this VM only. It needs the optional sound patch, which is not part of macbox: turn it on from Help > Sound for macbox VMs so the patch is installed."
                ),
            )
        )
        lay.addStretch()
        self.env_tab = pg
        add("VM (macbox)", "settings", pg)
        foot[self.pages["VM (macbox)"]] = [res, None, save, restart]

        # Updates
        pg, buttons = self._build_updates()
        add("Updates", "restart", pg)
        foot[self.pages["Updates"]] = buttons

        footer = QtWidgets.QStackedWidget()  # the page's own buttons (Save...) stay in view while the page scrolls
        for i in range(self.stack.count()):
            fw = QtWidgets.QWidget()
            fl = QtWidgets.QHBoxLayout(fw)
            fl.setContentsMargins(0, 0, 0, 0)
            for b in foot.get(i, []):
                fl.addStretch() if b is None else fl.addWidget(b)
            if i in foot and None not in foot[i]:
                fl.insertStretch(0)
            footer.addWidget(fw)
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav.currentRowChanged.connect(footer.setCurrentIndex)
        self.nav.setCurrentRow(0)
        close = QtWidgets.QPushButton("Close")
        close.clicked.connect(d.close)
        sep = QtWidgets.QFrame(objectName="sep")
        bar = QtWidgets.QHBoxLayout()
        bar.setContentsMargins(20, 10, 20, 12)
        bar.addWidget(footer, 1)
        bar.addSpacing(8)
        bar.addWidget(close)
        right = QtWidgets.QVBoxLayout()
        right.setSpacing(0)
        right.addWidget(self.stack, 1)
        right.addWidget(sep)
        right.addLayout(bar)
        root = QtWidgets.QHBoxLayout(d)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self.nav)
        root.addLayout(right, 1)

    def open_settings(self, page=None):
        if page in self.pages:
            self.nav.setCurrentRow(self.pages[page])
        self.settings.show()
        self.settings.raise_()
        self.settings.activateWindow()

    def _build_monitor(self):
        m = self.monitor = QtWidgets.QDialog(self)
        m.setWindowTitle("VM Monitor")
        m.resize(780, 540)
        fixed = QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.FixedFont)
        self.mon_tabs = QtWidgets.QTabWidget()
        # Console
        self.mon_out = QtWidgets.QPlainTextEdit(readOnly=True)
        self.mon_out.setFont(fixed)
        self.mon_in = QtWidgets.QLineEdit(placeholderText='info status   |   system_reset   |   {"execute":"query-version"}')
        self.mon_in.returnPressed.connect(self.monitor_run)
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(16, 16, 16, 16)
        v.addWidget(self.mon_out, 1)
        v.addWidget(self.mon_in)
        v.addWidget(hint("HMP commands, or a raw QMP JSON object. Everything QEMU exposes passes through."))
        self.mon_tabs.addTab(w, "Console")
        # Statistics
        self.stat_vals = {
            k: QtWidgets.QLabel("", objectName="val", textInteractionFlags=Q.TextSelectableByMouse)
            for k in ("State", "Guest screen", "vCPUs", "Memory", "QMP round trip", "Polling", "This window", "QMP socket")
        }
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(16, 16, 16, 16)
        v.addWidget(group("Virtual machine", *self.stat_vals.items()))
        v.addStretch()
        self.mon_tabs.addTab(w, "Statistics")
        # Start/stop log
        self.log_out = QtWidgets.QPlainTextEdit(readOnly=True)
        self.log_out.setFont(fixed)
        self._log_sig = None
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(16, 16, 16, 16)
        v.addWidget(self.log_out, 1)
        v.addWidget(hint("Output of the start and stop commands (macbox up / down), newest last."))
        self.mon_tabs.addTab(w, "Start/stop log")
        lay = QtWidgets.QVBoxLayout(m)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.mon_tabs)
        QtCore.QTimer(m, interval=1000, timeout=self._refresh_log).start()

    def open_monitor(self, page="Console"):
        self.mon_tabs.setCurrentIndex({"Console": 0, "Statistics": 1, "Start/stop log": 2}[page])
        self.monitor.show()
        self.monitor.raise_()
        self.monitor.activateWindow()
        self._refresh_log()

    def _refresh_log(self):
        if not (self.monitor.isVisible() and self.mon_tabs.currentIndex() == 2 and self.vm):
            return
        try:
            st = os.stat(self.log_path())
            sig = (self.log_path(), st.st_size, st.st_mtime)
            if sig != self._log_sig:
                self._log_sig = sig
                self.log_out.setPlainText(open(self.log_path()).read()[-30000:])
                self.log_out.verticalScrollBar().setValue(self.log_out.verticalScrollBar().maximum())
        except OSError:
            self.log_out.setPlainText("(no start/stop log yet for this VM)")
            self._log_sig = None

    def env_val(self, k):
        w = self.env_widgets[k]
        return (w.currentText() if isinstance(w, QtWidgets.QComboBox) else w.text()).strip()

    def add_action_row(self, name, kind, payload):
        r = self.act_table.rowCount()
        self.act_table.insertRow(r)
        self.act_table.setItem(r, 0, QtWidgets.QTableWidgetItem(name))
        box = QtWidgets.QComboBox()
        box.addItems(["qmp", "hmp", "shell", "keys"])
        box.setCurrentText(kind)
        self.act_table.setCellWidget(r, 1, box)
        self.act_table.setItem(r, 2, QtWidgets.QTableWidgetItem(payload))

    def save_hooks(self):
        v = self.cfg["vms"].setdefault(self.vm["name"], {})
        v["hooks"] = {k: e.text().strip() for k, e in self.hook_edits.items() if e.text().strip()}
        v["actions"] = []
        for r in range(self.act_table.rowCount()):
            n, p = self.act_table.item(r, 0), self.act_table.item(r, 2)
            if n and n.text().strip():
                v["actions"].append(
                    {"name": n.text().strip(), "kind": self.act_table.cellWidget(r, 1).currentText(), "payload": p.text() if p else ""}
                )
        v["guest_dir"] = self.guest_dir.text().strip() or "Downloads"
        save_cfg(self.cfg)
        self.vm["hooks"], self.vm["actions"], self.vm["guest_dir"] = v["hooks"], v["actions"], v["guest_dir"]
        self.rebuild_actions_menu()
        self.msg("saved")

    def rebuild_actions_menu(self):
        self.act_menu.clear()
        for a in self.vm["actions"]:
            self.act_menu.addAction(a["name"], lambda a=a: self.run_action(a))
        if not self.vm["actions"]:
            self.act_menu.addAction("(none: add them in Settings > Hooks)").setEnabled(False)

    def run_action(self, a):
        kind, payload = a["kind"], a["payload"]
        try:
            if kind == "keys":
                self.send_steps(combo_events(payload))
                self.msg(f"{a['name']}: sent {payload}")
            elif kind == "shell":
                self.sh(payload, env=self.hook_env("action"), done=lambda c, o, e: self.msg(f"{a['name']}: exit {c} {(o or e).strip()[-120:]}"))
            elif kind == "hmp":
                self.msg(self.qmp.call("human-monitor-command", **{"command-line": payload}).get("return", "").strip()[:200])
            else:
                j = json.loads(payload)
                self.msg(json.dumps(self.qmp.call(j["execute"], **j.get("arguments", {})))[:200])
        except (Offline, ValueError, KeyError, AttributeError) as e:
            self.msg(f"{a['name']}: {e}")

    def save_env(self, restart=False):
        path = self.vm.get("env") or config.ENV_PATH
        write_env({k: self.env_val(k) for k, _, _ in self.ENV_KEYS}, path)
        self.msg(f"saved {path}")
        if restart and self.confirm("Restart the VM now (macbox down, then up)?"):
            self.lifecycle(f"{self.mbcmd('down')} && {self.mbcmd('up')}", "restart")

    def load_env(self):
        """The VM (macbox) page shows the config of the macOS VM that is open."""
        env = read_env(self.vm.get("env") or config.ENV_PATH)
        for k, w in self.env_widgets.items():
            if isinstance(w, QtWidgets.QComboBox):
                w.setCurrentText(env.get(k, ""))
            else:
                w.setText(env.get(k, ""))
        self.env_blurb.setText(
            f"These are macbox's own settings for this macOS VM ({self.vm.get('env') or config.ENV_PATH}). They apply when the VM next starts. CPUs and memory are set when the VM is created."
        )
