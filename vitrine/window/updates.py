"""Updating Vitrine: the weekly check, the Update button, and the alert shown while a VM is running. Updating only changes Vitrine's own files;
it never stops or closes a VM."""

import time

from PySide6 import QtWidgets

from .. import updates
from ..qt import Q
from ..widgets import group, hint
from ..workers import UpdateWorker

WEEK = 7 * 24 * 3600
ACTIVE = ("running", "paused", "suspended", "guest-panicked", "io-error", "inmigrate", "prelaunch")


class UpdatesMixin:
    """The Updates page in Settings and what runs behind it."""

    def _build_updates(self):
        """The Settings page and its footer buttons."""
        self.upd_info, self.upd_worker, self.upd_ctx = None, None, (None, False, False)
        label = lambda: QtWidgets.QLabel("", objectName="val", wordWrap=True, textInteractionFlags=Q.TextSelectableByMouse)
        self.upd_version, self.upd_source = label(), label()
        self.upd_status = QtWidgets.QLabel("", wordWrap=True, textInteractionFlags=Q.TextSelectableByMouse)
        self.upd_check = QtWidgets.QCheckBox("Check for updates once a week")
        self.upd_auto = QtWidgets.QCheckBox("Install updates automatically")
        self.upd_alert = QtWidgets.QCheckBox("Alert me about updates while a VM is running")
        self.upd_check.setChecked(self.ui.get("update_check", True))
        self.upd_auto.setChecked(self.ui.get("update_auto", False))
        self.upd_auto.setEnabled(self.upd_check.isChecked())
        self.upd_alert.setChecked(self.ui.get("update_alert", True))
        self.upd_check.toggled.connect(lambda v: (self.remember("update_check", v), self.upd_auto.setEnabled(v)))
        self.upd_auto.toggled.connect(lambda v: self.remember("update_auto", v))
        self.upd_alert.toggled.connect(lambda v: self.remember("update_alert", v))
        self.check_b = QtWidgets.QPushButton("Check for updates")
        self.update_b = QtWidgets.QPushButton("Update", objectName="primary")
        self.check_b.clicked.connect(lambda: self.run_update("check", manual=True))
        self.update_b.clicked.connect(lambda: self.run_update("check", manual=True, then_apply=True))
        pg, lay = self._page(
            "Updates",
            "Vitrine updates itself from the git remote it was installed from. Updating only changes Vitrine's own files: it never stops or closes a VM. "
            "Restart Vitrine afterwards to use the new version. Installed from a package (apt, pip or pipx)? Update it with that package manager instead.",
        )
        lay.addWidget(group("This copy", ("Version", self.upd_version), ("Updates from", self.upd_source), self.upd_status))
        lay.addWidget(
            group(
                "Automatic",
                self.upd_check,
                self.upd_auto,
                self.upd_alert,
                hint(
                    "Updates run whatever the remote holds, so only use a remote you trust. Running VMs are never touched; "
                    "the alert only tells you that an update came while they were running, and can be switched off."
                ),
            )
        )
        lay.addStretch()
        self.upd_version.setText(updates.version())
        self.upd_source.setText(updates.source() or "none")
        return pg, [self.check_b, self.update_b]

    def active_vms(self):
        """VMs that are up, from the sidebar's last look (no QMP call, so it never waits)."""
        return [n for n in self.vms if self.sidebar.state_of(n) in ACTIVE]

    def update_tick(self):
        """Hourly: a check is due when the last one is a week old."""
        if self.ui.get("update_check", True) and time.time() - self.ui.get("update_last", 0) >= WEEK:
            self.run_update("check")

    def open_updates(self):
        self.open_settings("Updates")
        self.run_update("check", manual=True)

    def run_update(self, mode, manual=False, then_apply=False):
        if self.upd_worker is not None and self.upd_worker.isRunning():
            return
        self.upd_ctx = (mode, manual, then_apply)
        self.check_b.setEnabled(False)
        self.update_b.setEnabled(False)
        self.upd_status.setText("Checking..." if mode == "check" else "Updating...")
        self.upd_worker = UpdateWorker(mode, self.upd_info)
        self.upd_worker.done.connect(self.update_done)
        self.upd_worker.start()

    def update_done(self, r):
        mode, manual, then_apply = self.upd_ctx
        self.check_b.setEnabled(True)
        self.update_b.setEnabled(True)
        self.upd_status.setText(r["text"] + ("\n" + "\n".join("  - " + c for c in r["changes"]) if r.get("changes") else ""))
        if mode == "apply":
            self.upd_info = None
            self.upd_version.setText(updates.version())
            self.act_update.setText("Check for updates..." if not r["ok"] else "Updated: restart Vitrine to use it")
            self.msg(r["text"], 15000)
            if r["ok"] and not manual:
                self.update_alert("Vitrine was updated automatically.")
            return
        if r["state"] in ("current", "available", "blocked"):
            self.remember("update_last", time.time())
        self.upd_info = r if r["state"] == "available" else None
        self.act_update.setText(f"Update available ({r['behind']})..." if self.upd_info else "Check for updates...")
        if not self.upd_info:
            return
        if then_apply:
            self.install_update()
        elif not manual:
            if self.ui.get("update_auto", False):
                self.run_update("apply")
            else:
                self.msg("A Vitrine update is available (Help > Check for updates)", 15000)
                self.update_alert("A Vitrine update is available.")

    def install_update(self):
        """The Update button: with VMs running (and the alert on) it asks first, then installs."""
        if self.active_vms() and self.ui.get("update_alert", True) and not self.update_alert("Update Vitrine now?", confirm=True):
            self.upd_status.setText("Update cancelled. Nothing was changed.")
            return
        self.run_update("apply", manual=True)

    def update_alert(self, text, confirm=False):
        """Tell the user, while VMs run, that an update is involved and that no VM is touched. Returns True unless a confirmation was declined."""
        names = self.active_vms()
        if not names or not self.ui.get("update_alert", True):
            return True
        box, cb = self._alert_box(text, names, confirm)
        if not confirm:
            box.finished.connect(lambda _=0: self._alert_closed(cb))
            box.open()
            return True
        ok = box.exec() == QtWidgets.QMessageBox.Yes
        self._alert_closed(cb)
        return ok

    def _alert_box(self, text, names, confirm):
        many = len(names) > 1
        box = QtWidgets.QMessageBox(
            QtWidgets.QMessageBox.Question if confirm else QtWidgets.QMessageBox.Information, "Vitrine update", text, parent=self
        )
        box.setInformativeText(
            f"{len(names)} virtual machine{'s are' if many else ' is'} running: {', '.join(names)}.\n\n"
            "Updating Vitrine does not close or stop " + ("them" if many else "it") + ". Restart Vitrine afterwards to use the new version."
        )
        cb = QtWidgets.QCheckBox("Do not alert me about updates again")
        box.setCheckBox(cb)
        if confirm:
            box.setStandardButtons(QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.Cancel)
            box.button(QtWidgets.QMessageBox.Yes).setText("Update")
        else:
            box.setStandardButtons(QtWidgets.QMessageBox.Ok)
        return box, cb

    def _alert_closed(self, cb):
        if cb.isChecked():
            self.upd_alert.setChecked(False)
