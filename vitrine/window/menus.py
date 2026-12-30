"""Menus, drawn icons and the quick bar."""

from PySide6 import QtCore, QtGui, QtWidgets

from .. import config
from ..dialogs import SoundPatchDialog
from ..keys import combo_events, COMBOS
from ..qt import Q
from ..quickbar import AREA_KEYS, QuickBar
from ..theme import glyph


class MenusMixin:
    """Menus, drawn icons and the quick bar."""

    def _act(self, text, fn=None, icon="", tip="", checkable=False):
        a = QtGui.QAction(self._icon(icon), text, self)
        a.setProperty("ikey", icon)  # redrawn when the look changes
        a.setCheckable(checkable)
        if tip:
            a.setToolTip(f"{text}: {tip}")  # the bar has icons only: the tooltip is its label
            a.setStatusTip(tip)
        else:
            a.setToolTip(text)
        if fn:
            a.triggered.connect(fn)
        return a

    def _icon(self, key):
        out, pal = QtGui.QIcon(), self.palette()
        out.addPixmap(glyph(key, pal.color(QtGui.QPalette.Active, QtGui.QPalette.WindowText)), QtGui.QIcon.Normal)
        out.addPixmap(glyph(key, pal.color(QtGui.QPalette.Disabled, QtGui.QPalette.WindowText)), QtGui.QIcon.Disabled)
        return out

    @staticmethod
    def _link(action, box):
        """A menu check item and the Settings checkbox stay in step; the user's click goes through the checkbox's own handlers."""
        action.setCheckable(True)
        action.triggered.connect(lambda v: box.setChecked(v))
        box.toggled.connect(action.setChecked)
        action.setChecked(box.isChecked())

    def _build_menus(self):
        A, mb, u = self._act, self.menuBar(), self.ui
        u.setdefault("quick_visible", True)
        u.setdefault("quick_pinned", True)
        u.setdefault("quick_area", "top")
        u.setdefault("quick_offset", 0.5)
        self.acts = {}
        for key, label, icon, tip, fn in [
            ("start", "Start", "play", "Start the VM (this VM's 'start' command)", self.start_vm),
            ("pause", "Pause", "pause", "QMP stop / cont", self.toggle_pause),
            ("reset", "Restart", "restart", "QMP system_reset: like the reset button", self.reset_vm),
            ("stop", "Stop", "stop", "Shut the guest down gracefully", self.stop_vm),
            ("kill", "Force stop", "kill", "QMP quit: ends QEMU at once", self.kill_vm),
        ]:
            self.acts[key] = A(label, fn, icon, tip)
        self.act_shot = A("Screenshot", self.screenshot, "shot", "Save the view as a PNG in ~/Pictures")
        self.act_full = A("Full screen", lambda _=False: self.toggle_fullscreen(), "full", "Ctrl+Alt+F", True)
        self.grab_act = A(
            "Capture keys", lambda on: self.view.set_grab(on), "keys", "Send every key (Super, Alt+Tab...) to the guest. Ctrl+Alt+G releases.", True
        )
        self.view.grab_changed.connect(self.grab_act.setChecked)
        self.act_settings = A(
            "Settings", lambda: self.open_settings(), "settings", "Display, input, audio, clipboard, files, hooks and the macbox settings"
        )
        self.act_push = A("Send clipboard", lambda: self.push_clip(), "clip", "Host clipboard text into the guest")
        self.act_pull = A("Get guest clipboard", lambda: self.pull_clip(), "clip", "Guest clipboard text onto the host")

        self.keys_menu = QtWidgets.QMenu("Keys", self)
        for label, spec in COMBOS:
            self.keys_menu.addAction(label, lambda s=spec: self.send_steps(combo_events(s)))
        self.act_menu = QtWidgets.QMenu("Actions", self)
        self.vm_group = QtGui.QActionGroup(self)
        self.vm_menu = QtWidgets.QMenu("Switch VM", self)
        self.vm_menu.aboutToShow.connect(self.refresh_vm_menu)
        self.rebuild_vm_menu()

        m = mb.addMenu("&VM")
        for k in ("start", "pause", "reset", "stop", "kill"):
            m.addAction(self.acts[k])
        m.addSeparator()
        m.addMenu(self.vm_menu)
        m.addAction("New VM (install an OS)...", self.new_vm)
        m.addAction("Add an existing QEMU VM...", self.add_vm)
        self.iso_menu = m.addMenu("Installer ISO")
        self.iso_menu.addAction("Attach an ISO...", self.attach_iso)
        self.iso_menu.addAction("Detach", self.detach_iso)
        self.rm_act = m.addAction("Remove this VM from Vitrine", self.remove_vm)
        self.act_mbnext = m.addAction("macbox: next step in a terminal...", self.macbox_next)
        m.addAction("Start/stop log", self.show_log)
        m.addSeparator()
        m.addAction("Quit", self.close)

        m = mb.addMenu("&View")
        m.addAction(self.act_full)
        sm = m.addMenu("Scaling")
        self.scale_group = QtGui.QActionGroup(self)
        for t, label in (("fit", "Fit"), ("1:1", "Actual size (1:1)"), ("stretch", "Stretch")):
            a = sm.addAction(label)
            a.setCheckable(True)
            a.setData(t)
            self.scale_group.addAction(a)
            a.triggered.connect(lambda _=False, t=t: self.sc.setCurrentText(t))
        self.sc.currentTextChanged.connect(lambda t: [a.setChecked(a.data() == t) for a in self.scale_group.actions()])
        for text, box in (("Smooth scaling", self.smooth), ("Stats overlay", self.show_stats), ("Hide the host cursor over the view", self.hidecur)):
            self._link(m.addAction(text), box)
        m.addSeparator()
        self.act_detail = m.addAction("Setup and notes", lambda: self.show_detail())
        self.act_screen = m.addAction("Screen", lambda: self.show_screen())
        self.act_sb_show = m.addAction("VM sidebar")
        self.act_sb_show.setCheckable(True)
        self.act_sb_show.triggered.connect(lambda on: self.set_sidebar("full" if on else "hidden"))
        self.act_sb_rail = m.addAction("Collapse the sidebar to its lights")
        self.act_sb_rail.setCheckable(True)
        self.act_sb_rail.triggered.connect(lambda on: self.set_sidebar("rail" if on else "full"))
        self.act_reopen = m.addAction("Reopen the last VM when Vitrine starts")
        self.act_reopen.setCheckable(True)
        self.act_reopen.setChecked(bool(u.get("reopen_last")))
        self.act_reopen.triggered.connect(lambda on: self.remember("reopen_last", on))
        m.addSeparator()
        m.addAction(self.act_settings)
        qm = m.addMenu("Quick actions bar")
        self.q_show = A("Show", lambda on: self.set_quick(visible=on), checkable=True)
        self.q_pin = A(
            "Pinned (always shown)",
            lambda on: self.set_quick(pinned=on),
            tip="Unpinned: the bar folds into a small handle and opens while the pointer is on it",
            checkable=True,
        )
        qm.addAction(self.q_show)
        qm.addAction(self.q_pin)
        pm = qm.addMenu("Position")
        self.pos_group = QtGui.QActionGroup(self)
        for key in AREA_KEYS:
            a = pm.addAction(key.capitalize())
            a.setCheckable(True)
            a.setData(key)
            self.pos_group.addAction(a)
            a.triggered.connect(lambda _=False, k=key: self.dock_quick(k))
        pm.addSeparator()
        pm.addAction("(or drag the bar by its handle to any edge)").setEnabled(False)

        m = mb.addMenu("&Input")
        m.addAction(self.grab_act)
        self._link(m.addAction("Ctrl acts as Cmd"), self.ctrl_cmd)
        m.addMenu(self.keys_menu)
        m.addAction("Type text...", self.type_text)

        m = mb.addMenu("&Tools")
        m.addAction(self.act_shot)
        m.addSeparator()
        m.addAction(self.act_push)
        m.addAction(self.act_pull)
        self._link(m.addAction("Sync the clipboard when focus changes"), self.clip_auto)
        m.addSeparator()
        m.addAction("Send files to guest...", lambda: self.upload_files(QtWidgets.QFileDialog.getOpenFileNames(self, "Send to guest")[0]))
        m.addAction("Fetch a file from guest...", self.download_file)
        m.addSeparator()
        self.act_mute = m.addAction("Mute the guest")
        self.act_mute.setCheckable(True)
        self.act_mute.triggered.connect(lambda v: (self.mute.setChecked(v), self.set_guest_volume()))
        self.mute.toggled.connect(self.act_mute.setChecked)
        self.act_hmute = m.addAction("Mute this VM on the host")
        self.act_hmute.setCheckable(True)
        self.act_hmute.triggered.connect(lambda v: (self.hostmute.setChecked(v), self.set_host_mute(v)))
        self.hostmute.toggled.connect(self.act_hmute.setChecked)
        m.addSeparator()
        m.addAction("Monitor...", lambda: self.open_monitor("Console"))
        m.addAction("Statistics...", lambda: self.open_monitor("Statistics"))
        m.addAction("Hooks and actions...", lambda: self.open_settings("Hooks & actions"))
        self.act_envtab = m.addAction("VM settings (macbox.env)...", lambda: self.open_settings("VM (macbox)"))

        mb.addMenu(self.act_menu)
        m = mb.addMenu("&Help")
        m.addAction(
            "Keyboard shortcuts",
            lambda: QtWidgets.QMessageBox.information(
                self,
                "Vitrine",
                "Ctrl+Alt+G  capture / release the keyboard\nCtrl+Alt+F  full screen\n\nWith the keyboard captured, Super, Alt+Tab and the rest go to the guest.",
            ),
        )
        m.addSeparator()
        m.addAction("Set up macbox (the full project)...", self.setup_macbox)
        m.addAction("macbox on GitHub", self.open_github)
        m.addAction("Sound for macbox VMs (optional, unsupported)...", lambda: SoundPatchDialog(self).exec())
        m.addAction("QEMU QMP documentation", lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl(config.QMP_DOCS)))
        m.addSeparator()
        self.act_update = m.addAction("Check for updates...", self.open_updates)
        m.addAction("Edit config.json (VMs, hooks, actions)...", self.edit_config)
        m.addAction("Open the Vitrine source folder", lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(config.REPO_DIR)))
        m.addAction("Reload the VM list", self.reload_vms)

        self.quick = QuickBar(self, self.view, u["quick_area"], u["quick_offset"])
        pop = QtWidgets.QToolButton.InstantPopup

        def qbtn(action=None, icon=None, tip="", menu=None):
            b = QtWidgets.QToolButton()
            b.setToolButtonStyle(Q.ToolButtonIconOnly)
            b.setIconSize(QtCore.QSize(20, 20))
            b.setFixedSize(34, 34)
            b.setFocusPolicy(Q.NoFocus)
            if action is not None:
                b.setDefaultAction(action)
            else:
                b.setIcon(self._icon(icon))
                b.setProperty("ikey", icon)
                b.setToolTip(tip)
            if menu is not None:
                b.setMenu(menu)
                b.setPopupMode(pop)
            return b

        self.vm_btn = qbtn(icon="vm", tip="Switch VM", menu=self.vm_menu)
        self.act_detail_q = A("Setup and notes", lambda: self.show_detail(), "doc", "Show this VM's setup and notes")
        self.pin_act = A(
            "Pin",
            lambda on: self.set_quick(pinned=on),
            "pin",
            "Pinned: the bar stays open. Unpinned: it folds into a small handle and opens when the pointer is on it.",
            True,
        )
        hide_act = A("Hide", lambda: self.set_quick(visible=False), "hide", "Hide the bar (View > Quick actions bar > Show)")
        self.quick.set_items(
            [
                self.vm_btn,
                qbtn(self.act_detail_q),
                None,
                *[qbtn(self.acts[k]) for k in ("start", "pause", "reset", "stop", "kill")],
                None,
                *[qbtn(a) for a in (self.act_shot, self.act_full, self.grab_act, self.act_push)],
                None,
                qbtn(icon="cmd", tip="Key combinations (Cmd+Tab, Cmd+Space...)", menu=self.keys_menu),
                qbtn(icon="bolt", tip="Actions for this VM", menu=self.act_menu),
                None,
                qbtn(self.act_settings),
                qbtn(self.pin_act),
                qbtn(hide_act),
            ]
        )
        self.apply_quick()

    def rebuild_vm_menu(self):
        for a in self.vm_group.actions():
            self.vm_group.removeAction(a)
        self.vm_menu.clear()
        self.vm_menu.addAction("Select a VM in the sidebar...", self.focus_sidebar)
        self.vm_menu.addAction("Deselect (back to the overview)", self.deselect)
        self.vm_menu.addSeparator()
        for n in sorted(self.vms):
            a = self.vm_menu.addAction(n)
            a.setCheckable(True)
            a.setData(n)
            a.setChecked(bool(self.vm) and self.vm["name"] == n)
            a.triggered.connect(lambda _=False, n=n: self.select_vm(n, "screen" if self.main_stack.currentIndex() == 0 else None))
            self.vm_group.addAction(a)
        self.vm_menu.addSeparator()
        self.vm_menu.addAction("Reload the VM list", self.reload_vms)
        self.vm_menu.addAction("Edit config.json (add VMs)...", self.edit_config)

    def refresh_vm_menu(self):
        for a in self.vm_group.actions():
            cur = bool(self.vm) and a.data() == self.vm["name"]
            a.setText(a.data() + ({"running": "   (running)", "paused": "   (paused)", "off": "   (not running)"}.get(self.state, "") if cur else ""))

    def set_quick(self, visible=None, pinned=None):
        if visible is not None:
            self.ui["quick_visible"] = visible
        if pinned is not None:
            self.ui["quick_pinned"] = pinned
        self.remember("quick_visible", self.ui["quick_visible"])
        self.remember("quick_pinned", self.ui["quick_pinned"])
        self.apply_quick()

    def apply_quick(self):
        u = self.ui
        self.q_show.setChecked(u["quick_visible"])
        self.q_pin.setChecked(u["quick_pinned"])
        self.pin_act.setChecked(u["quick_pinned"])
        self.quick.apply(u["quick_visible"], u["quick_pinned"])
        self.menuBar().setVisible(not (self.isFullScreen() and u["quick_visible"]))
        for a in self.pos_group.actions():
            a.setChecked(a.data() == self.quick.area)

    def dock_quick(self, key):
        self.quick.set_area(key, self.ui.get("quick_offset", 0.5))
        self.remember("quick_area", key)
        self.apply_quick()

    def quick_moved(self, area, offset):
        """The bar was dragged to an edge."""
        self.remember("quick_area", area)
        self.remember("quick_offset", offset)
        self.quick.set_area(area, offset)
        self.apply_quick()
