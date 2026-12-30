"""The list of VMs: selecting, adding, removing, scanning, and what the main area shows."""

import json
import os
import re
import shutil

from PySide6 import QtCore, QtWidgets

from .. import config, macboxvm, qemuvm
from ..config import discover, load_cfg, save_cfg
from ..dialogs import AddVmDialog, NewVmDialog, ScanDialog
from ..qmp import Offline, Qmp
from ..workers import StateWorker


class InventoryMixin:
    """The list of VMs: selecting, adding, removing, scanning, and what the main area shows."""

    def reload_vms(self):
        self.cfg["vms"] = load_cfg()["vms"]
        self.vms = discover(self.cfg)
        cur = self.vm["name"] if self.vm else None
        page = self.main_stack.currentIndex()
        self.vm = None
        self.rebuild_vm_menu()
        if cur in self.vms:  # the same VM stays open, on the same page
            self.select_vm(cur, "screen" if page == 0 else "detail")
        else:
            self.set_no_vm(True)
        self.sidebar.refresh()
        self.message.update_for(bool(self.vms))
        self.msg(f"{len(self.vms)} VM(s): {', '.join(sorted(self.vms))}")

    def set_no_vm(self, on):
        """No VM selected: the select-or-create message, and nothing that needs a VM stays enabled. Other VMs keep running: nothing is stopped."""
        for a in (
            *self.acts.values(),
            self.act_shot,
            self.grab_act,
            self.act_push,
            self.act_pull,
            self.act_envtab,
            self.rm_act,
            self.act_mbnext,
            self.iso_menu.menuAction(),
            self.act_detail,
            self.act_screen,
            self.act_detail_q,
        ):
            a.setEnabled(not on)
        self.keys_menu.setEnabled(not on)
        self.act_menu.setEnabled(not on)
        if on:
            self.main_stack.setCurrentIndex(1)
            self.vm, self.qmp, self.state, self.prev_state = None, None, "off", None
            self.view.qmp = None
            self.thread.target(None, "")
            self.view.clear()
            self.vm_btn.setText("No VM")
            self.vm_btn.setToolTip("Switch VM")
            self.setWindowTitle("Vitrine")
            self.status.setText("")
            self.message.update_for(bool(self.vms))
            self.devstrip.setVisible(False)
            self.dev_info = {}
            self.sidebar.select(None)
            self.sidebar.refresh()
            self.poll_states()

    def deselect(self):
        """Back to 'nothing selected'. Only what is shown changes: every VM keeps running."""
        self.set_no_vm(True)

    def focus_sidebar(self):
        if self.sidebar_mode == "hidden":
            self.set_sidebar("full")
        self.sidebar.list.setFocus()

    def set_sidebar(self, mode, save=True):
        mode = mode if mode in ("full", "rail", "hidden") else "full"
        self.sidebar_mode = mode
        sb = self.sidebar
        if mode != "hidden":
            sb.set_rail(mode == "rail")
            w = 58 if mode == "rail" else 270
            sb.setMinimumWidth(w if mode == "rail" else 210)
            sb.setMaximumWidth(w if mode == "rail" else 440)
            self.split.setSizes([w, max(300, self.split.width() - w)])
        sb.setVisible(mode != "hidden" and not self.isFullScreen())
        self.act_sb_show.setChecked(mode != "hidden")
        self.act_sb_rail.setChecked(mode == "rail")
        if save:
            self.remember("sidebar", mode)

    def show_detail(self):
        if self.vm:
            self.main_stack.setCurrentIndex(2)

    def show_screen(self):
        if self.vm:
            self.main_stack.setCurrentIndex(0)

    def open_vm(self, name):
        self.select_vm(name, "screen")

    def activate_vm(self, name):
        """Double-click or Enter in the sidebar: open the screen, starting the VM first when it is off and can be started."""
        vm = self.vms.get(name)
        if not vm:
            return
        if vm.get("macbox") and not vm.get("created", True):
            self.select_vm(name, "detail")
            if self.confirm(
                f"{name} is not installed yet. Run its build and macbox create now, in a terminal? macOS downloads from Apple (about 19 GB), and the licence screens are yours to accept."
            ):
                self.continue_macbox(name)
            return
        self.select_vm(name, "screen")
        if vm.get("start") and self.sidebar.states.get(name, "off") in ("off", ""):
            self.start_vm()

    def set_note(self, name, text):
        disk = load_cfg()
        disk.setdefault("notes", {})[name] = text
        save_cfg(disk)
        self.cfg.setdefault("notes", {})[name] = text

    def poll_states(self):
        if getattr(self, "_sw", None) is not None and self._sw.isRunning():
            return
        self._sw = StateWorker([(n, v["qmp"]) for n, v in self.vms.items()])
        self._sw.done.connect(self.sidebar.set_states)
        self._sw.done.connect(self._states_in)
        self._sw.start()

    def _states_in(self, states):
        if self.vm and self.vm["name"] in states and self.main_stack.currentIndex() == 2:
            self.detail.update_live(self.state if self.state != "off" else states[self.vm["name"]], self.stats)

    def unique_name(self, base):
        base = re.sub(r"[^A-Za-z0-9._-]", "-", base) or "vm"
        n, i = base, 2
        while n in self.vms:
            n, i = f"{base}-{i}", i + 1
        return n

    def known_sets(self):
        """QMP sockets and disk images the list already has, so a scan only offers what is new."""
        known_q = {v["qmp"] for v in self.vms.values() if v.get("qmp")}
        known_d = set()
        for v in self.vms.values():
            f = os.path.join(os.path.dirname(v["qmp"]), "vitrine-vm.json") if v.get("iso_link") else None
            if f and os.path.isfile(f):
                try:
                    j = json.load(open(f))
                    known_d.add(j.get("disk_path") if j.get("disk_mode") == "existing" else os.path.join(os.path.dirname(v["qmp"]), "disk.qcow2"))
                except (OSError, ValueError):
                    pass
        return known_q, known_d

    def scan_vms(self):
        d = ScanDialog(self, *self.known_sets())
        if d.exec() == QtWidgets.QDialog.Accepted:
            self.import_found(d.chosen())

    def import_found(self, chosen):
        added = []
        for c in chosen:
            if c["kind"] in ("running", "script", "vitrine"):
                disk = load_cfg()
                name = self.unique_name(c["name"])
                disk["vms"][name] = c["entry"]
                save_cfg(disk)
                self.cfg["vms"] = disk["vms"]
                self.vms = discover(self.cfg)
                added.append(name)
            elif c["kind"] in ("disk", "libvirt"):
                before = set(self.vms)
                self.new_vm(prefill=c)
                added += sorted(set(self.vms) - before)
        self.reload_vms()
        self.msg(f"Imported: {', '.join(added)}" if added else "Nothing imported")

    def ask_remove(self, name, folder):
        """'list' | 'wipe' | None"""
        box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Question, "Remove VM", f"Remove {name} from Vitrine?", parent=self)
        box.setInformativeText(
            "The VM is only taken off the list." if not folder else f"It can also delete its folder, {folder}, with the disk. That cannot be undone."
        )
        rm = box.addButton("Remove from the list", QtWidgets.QMessageBox.AcceptRole)
        wipe = box.addButton("Remove and delete its files", QtWidgets.QMessageBox.DestructiveRole) if folder else None
        box.addButton(QtWidgets.QMessageBox.Cancel)
        box.exec()
        return "list" if box.clickedButton() is rm else "wipe" if wipe is not None and box.clickedButton() is wipe else None

    @staticmethod
    def vm_up(vm):
        """False only when nothing is there: a VM whose QMP socket is busy counts as running."""
        if not (vm.get("qmp") and os.path.exists(vm["qmp"])):
            return False
        try:
            return "return" in Qmp(vm["qmp"]).call("query-status")
        except Offline as e:
            return not e.refused
        except (OSError, ValueError):
            return False

    def remove_named(self, name):
        vm = self.vms.get(name)
        disk = load_cfg()
        if not vm:
            return
        if vm.get("vitrine_made") and not vm.get("default") and vm.get("env"):  # an extra macOS VM Vitrine added
            inst = next((i for i in macboxvm.installs(config.ENV_PATH) if i["name"] == name), None)
            what = self.ask_remove(name, inst["root"] if inst and macboxvm.owns_root(inst) and os.path.isdir(inst["root"]) else None)
            if not what or not inst:
                return
            if self.vm_up(vm):
                return QtWidgets.QMessageBox.warning(self, "Remove VM", f"{name} is running. Stop it first.")
            macboxvm.remove(inst, config.SSH_CONFIG)
            if what == "wipe" and macboxvm.owns_root(inst):  # never a folder a config file merely points at
                shutil.rmtree(inst["root"], ignore_errors=True)
                macboxvm.drop_image(inst["image"])
            if self.vm and self.vm["name"] == name:
                self.vm = None
            self.reload_vms()
            return self.msg(
                f"removed {name}: its macbox config and ssh alias"
                + (", its copy of macbox, its home with the VM disk and its image" if what == "wipe" else "; its files were left where they are")
            )
        if vm.get("macbox") or name not in disk["vms"]:
            return QtWidgets.QMessageBox.information(
                self, "Remove VM", f"{name} is your first macbox VM, so Vitrine cannot remove it. It stays in the list while macbox has it."
            )
        folder = (
            os.path.dirname(vm["qmp"]) if vm.get("iso_link") and os.path.isfile(os.path.join(os.path.dirname(vm["qmp"]), "vitrine-vm.json")) else None
        )
        what = self.ask_remove(name, folder)
        if not what:
            return
        if what == "wipe":
            if self.vm_up(vm):
                return QtWidgets.QMessageBox.warning(self, "Remove VM", f"{name} is running. Stop it first.")
        del disk["vms"][name]
        save_cfg(disk)
        if what == "wipe":
            shutil.rmtree(folder, ignore_errors=True)
        if self.vm and self.vm["name"] == name:
            self.vm = None
        self.reload_vms()
        self.msg(f"removed {name}" + (" and its files" if what == "wipe" else ""))

    def new_vm(self, prefill=None):
        d = NewVmDialog(self, self.vms)
        if prefill:
            d.prefill(prefill)
        if d.exec() != QtWidgets.QDialog.Accepted:
            return
        if d.spec().get("kind") == "macbox":
            return self.create_macbox(d.spec(), d.start_after)
        try:
            name, entry = qemuvm.create(d.spec())
        except (ValueError, OSError) as e:
            return QtWidgets.QMessageBox.warning(self, "New VM", str(e))
        disk = load_cfg()
        disk["vms"][name] = entry
        save_cfg(disk)
        self.reload_vms()
        self.select_vm(name, "screen" if d.start_after else "detail")
        self.msg(f"created {name} in {os.path.dirname(entry['qmp'])}")
        if d.start_after:
            QtCore.QTimer.singleShot(300, self.start_vm)

    def add_vm(self):
        d = AddVmDialog(self, self.vms)
        if d.exec() != QtWidgets.QDialog.Accepted:
            return
        name, entry = d.values()
        disk = load_cfg()
        disk["vms"][name] = entry
        save_cfg(disk)
        self.reload_vms()
        self.select_vm(name)
        self.msg(f"added {name}")

    def remove_vm(self):
        if self.vm:
            self.remove_named(self.vm["name"])

    def _attach_tick(self):
        try:
            found = discover(self.cfg)
        except (OSError, ValueError, KeyError):
            return
        sig = lambda d: {n: bool(v.get("created", True)) for n, v in d.items()}  # a macOS VM that just finished macbox create counts as changed
        if sig(found) != sig(self.vms):
            new = sorted(set(found) - set(self.vms))
            self.reload_vms()
            if new:
                self.msg(f"Attached: {', '.join(new)}")

    def select_vm(self, name, page=None):
        """Select a VM (its screen is polled; no other VM is touched). page: 'screen' | 'detail'; None keeps the page when it is the same VM, else shows its setup."""
        if name not in self.vms:
            return
        same = bool(self.vm) and self.vm["name"] == name
        old_page = self.main_stack.currentIndex()
        self.set_no_vm(False)
        self.vm = self.vms[name]
        self.vm_btn.setText(name)
        self.vm_btn.setToolTip(f"{name}: VM list / switch VM")
        for a in self.vm_group.actions():
            a.setChecked(a.data() == name)
        self.qmp = Qmp(self.vm["qmp"]) if self.vm["qmp"] else None
        self.view.qmp = self.qmp
        self.thread.target(self.qmp, os.path.join(self.vm["frame_dir"], f"vitrine-{name}.ppm"))
        self.setWindowTitle(f"{name} - Vitrine")
        self.remember("last_vm", name)
        self.prev_state = None
        self.view.clear()
        self.guest_dir.setText(self.vm["guest_dir"])
        for k, e in self.hook_edits.items():
            e.setText(self.vm["hooks"].get(k, ""))
        self.act_table.setRowCount(0)
        for a in self.vm["actions"]:
            self.add_action_row(a.get("name", ""), a.get("kind", "qmp"), a.get("payload", ""))
        self.env_tab.setEnabled(bool(self.vm.get("macbox")))
        self.act_mbnext.setEnabled(bool(self.vm.get("macbox")))
        if self.vm.get("macbox"):
            self.load_env()
        self.act_envtab.setEnabled(bool(self.vm.get("macbox")))
        self.sidebar.select(name)
        self.devstrip.setVisible(True)
        self.dev_info = {}
        self.devstrip.update_from({})
        self.refresh_devices()
        self.detail.show_vm(self.vm)
        self.main_stack.setCurrentIndex(0 if page == "screen" else 2 if page == "detail" else (old_page if same and old_page in (0, 2) else 2))
        self.rm_act.setEnabled(self.vm["name"] in load_cfg()["vms"])
        self.iso_menu.menuAction().setEnabled(bool(self.vm.get("iso_link")))
        self.env_note.setVisible(not self.vm.get("macbox"))
        self.rebuild_actions_menu()
