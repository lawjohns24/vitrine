"""The main window."""

from PySide6 import QtCore, QtWidgets

from ..config import discover, load_cfg, save_cfg
from ..detail import VmDetail
from ..devicestrip import DeviceStrip
from ..frames import FrameThread
from ..qt import Q
from ..sidebar import MessagePage, Sidebar
from ..viewer import Viewer
from .appearance import AppearanceMixin
from .devices_ui import DevicesMixin
from .guest import GuestMixin
from .inventory import InventoryMixin
from .lifecycle import LifecycleMixin
from .macbox_ui import MacboxMixin
from .menus import MenusMixin
from .quit import QuitMixin
from .settings import SettingsMixin
from .updates import UpdatesMixin


class Panel(
    MenusMixin,
    SettingsMixin,
    InventoryMixin,
    DevicesMixin,
    MacboxMixin,
    GuestMixin,
    LifecycleMixin,
    QuitMixin,
    UpdatesMixin,
    AppearanceMixin,
    QtWidgets.QMainWindow,
):
    """The main window: a sidebar of VMs, and a main area that shows a VM's setup, its screen, or a message."""

    def __init__(self):
        super().__init__()
        self.cfg = load_cfg()
        self.ui = self.cfg["ui"]
        self.vms = discover(self.cfg)
        self.vm, self.qmp, self.state, self.prev_state = None, None, "off", None
        self.last_host_clip = self.last_guest_clip = None
        self.stats, self.size_txt = {}, ""
        self.view = Viewer()
        self.thread = FrameThread()
        self.view.files_dropped.connect(self.upload_files)
        self.view.toggle_fullscreen.connect(self.toggle_fullscreen)
        self.thread.frame.connect(self.view.set_frame)
        self.thread.stats.connect(self.on_stats)

        self._build_settings()
        self._build_monitor()
        self._build_menus()
        self.sidebar, self.message, self.detail = Sidebar(self), MessagePage(self), VmDetail(self)
        self.main_stack = QtWidgets.QStackedWidget()  # 0: the VM's screen, 1: select or create a VM, 2: the VM's setup and notes
        for pg in (self.view, self.message, self.detail):
            self.main_stack.addWidget(pg)
        self.split = QtWidgets.QSplitter(Q.Horizontal)
        self.split.setHandleWidth(1)
        self.split.addWidget(self.sidebar)
        self.split.addWidget(self.main_stack)
        self.split.setCollapsible(0, False)
        self.split.setStretchFactor(0, 0)
        self.split.setStretchFactor(1, 1)
        self.setCentralWidget(self.split)
        self.sidebar.selected.connect(lambda n: self.select_vm(n, "detail"))
        self.sidebar.activated.connect(self.activate_vm)
        self.status = QtWidgets.QLabel("")
        self.dev_info, self.link_down = {}, {}  # link_down: VM name -> netdevs disconnected from here (QEMU does not report link state)
        self.devstrip = DeviceStrip(self)
        self.devstrip.setVisible(False)
        self.statusBar().addPermanentWidget(self.devstrip)
        self.statusBar().addPermanentWidget(self.status)
        QtWidgets.QApplication.instance().applicationStateChanged.connect(self.on_app_state)
        self.apply_ui()
        self.follow_desktop()
        self.set_sidebar(self.ui.get("sidebar", "full"), save=False)
        if self.ui.get("reopen_last") and self.ui.get("last_vm") in self.vms:
            self.select_vm(self.ui["last_vm"], "detail")
        else:
            self.set_no_vm(True)
        QtCore.QTimer(self, interval=3000, timeout=self.poll_states).start()
        QtCore.QTimer(self, interval=4000, timeout=self.refresh_devices).start()
        QtCore.QTimer(self, interval=5000, timeout=self._attach_tick).start()  # a VM that appears (macbox finished setting up) is attached by itself
        QtCore.QTimer(self, interval=3600000, timeout=self.update_tick).start()
        QtCore.QTimer.singleShot(10000, self.update_tick)  # a check that came due while Vitrine was closed
        self.thread.start()
        self.resize(1360, 800)

    def remember(self, k, v):
        self.ui[k] = v
        disk = load_cfg()  # config.json may have been edited by hand: write only the ui part back
        disk["ui"] = self.ui
        save_cfg(disk)

    def apply_ui(self):
        u = self.ui
        self.sc.setCurrentText(u.get("scale", "fit"))
        self.fps_sl.setValue(u.get("fps", 30))
        self.fps_lb.setText(f"{self.fps_sl.value()} fps")
        self.idle_sl.setValue(u.get("idle_fps", 10))
        self.idle_lb.setText(f"{self.idle_sl.value()} fps")
        self.smooth.setChecked(u.get("smooth", True))
        self.show_stats.setChecked(u.get("stats", False))
        self.hidecur.setChecked(u.get("hide_cursor", False))
        self.ctrl_cmd.setChecked(u.get("ctrl_cmd", False))
        self.clip_auto.setChecked(u.get("clip_auto", True))

    def msg(self, text, ms=6000):
        self.statusBar().showMessage(text, ms)

    def on_stats(self, st):
        if not self.vm:
            return
        self.stats = st
        if "size" in st:
            self.size_txt = st["size"]
        s = st["state"]
        if s != self.state or self.prev_state is None:
            first = self.prev_state is None
            self.state = s
            self.prev_state = s
            self.status.setText({"running": "Running", "paused": "Paused", "off": "Not running"}.get(s, s))
            self.acts["start"].setEnabled(s == "off")
            for k in ("pause", "reset", "stop", "kill"):
                self.acts[k].setEnabled(s != "off")
            self.acts["pause"].setText("Resume" if s == "paused" else "Pause")
            self.acts["pause"].setToolTip("Resume: continue the VM (QMP cont)" if s == "paused" else "Pause: freeze the VM (QMP stop)")
            if s == "off":
                self.view.clear()
            self.sidebar.set_states({self.vm["name"]: s})
            self.detail.update_live(s, self.stats)
            if s == "off":
                self.link_down.pop(self.vm["name"], None)  # a VM starts with its network connected
            QtCore.QTimer.singleShot(400, self.refresh_devices)
            ev = {"running": "on_running", "paused": "on_paused", "off": "on_stopped"}.get(s)
            if ev and not first:
                self.fire(ev)
        if self.main_stack.currentIndex() == 2:
            self.detail.update_live(self.state, self.stats)
        self.view.stats_text = f"{self.status.text()}  {self.size_txt}  poll {st.get('poll_ms', 0)} ms"
        if self.view.show_stats:
            self.view.update()
        if self.monitor.isVisible() and self.mon_tabs.currentIndex() == 1:
            rss = next((int(l.split()[1]) // 1024 for l in open("/proc/self/status") if l.startswith("VmRSS")), 0)
            for k, v in (
                ("State", self.status.text()),
                ("Guest screen", self.size_txt or "?"),
                ("vCPUs", st.get("vcpus", "?")),
                ("Memory", f"{st.get('ram_mb', '?')} MB"),
                ("QMP round trip", f"{st.get('poll_ms')} ms (state + frame)"),
                ("Polling", self.thread.mode),
                ("This window", f"{rss} MB RSS"),
                ("QMP socket", self.vm["qmp"]),
            ):
                self.stat_vals[k].setText(str(v))

    def on_app_state(self, s):
        active = s == Q.ApplicationActive
        self.thread.mode = "active" if active else "idle"
        if self.ui.get("clip_auto", True) and self.vm and self.state == "running":
            self.push_clip(auto=True) if active else self.pull_clip(auto=True)

    def changeEvent(self, e):
        if e.type() == QtCore.QEvent.WindowStateChange:
            if self.isMinimized():
                self.thread.mode = "hidden"
            self.act_full.setChecked(self.isFullScreen())
            self.sidebar.setVisible(getattr(self, "sidebar_mode", "full") != "hidden" and not self.isFullScreen())
            self.menuBar().setVisible(not (self.isFullScreen() and self.ui["quick_visible"]))
        super().changeEvent(e)
