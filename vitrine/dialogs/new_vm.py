"""New VM: install any OS QEMU supports, or add a macOS VM through macbox."""

import os
import re
import subprocess

from PySide6 import QtCore, QtWidgets

from .. import config, macboxvm, qemuvm
from ..qt import Q
from ..theme import QSS
from ..widgets import fit_dialog, group, hint, hrow, scroll_body

MACOS_TYPE = "macOS (macbox)"


class NewVmDialog(QtWidgets.QDialog):
    """Install any OS QEMU supports: pick the OS, an installer ISO and the hardware; Vitrine makes the disk, firmware and run.sh."""

    def __init__(self, parent, taken):
        super().__init__(parent)
        self.taken = set(taken)
        self.setWindowTitle("New VM")
        self.resize(720, 760)
        self.setMinimumSize(520, 320)
        self.setStyleSheet(QSS)
        E = QtWidgets.QLineEdit
        self.name = E(placeholderText="my-linux")
        self.os = QtWidgets.QComboBox()
        self.os.addItems(list(qemuvm.PRESETS) + [MACOS_TYPE])
        self.arch = QtWidgets.QComboBox()
        for a, exp in qemuvm.arches():
            self.arch.addItem(a + ("  (experimental)" if exp else ""), a)
        self.iso = E(placeholderText="optional: the installer or live ISO")
        self.ram = QtWidgets.QSpinBox(minimum=256, maximum=262144, singleStep=512, suffix=" MB")
        self.cpus = QtWidgets.QSpinBox(minimum=1, maximum=256)
        self.disk_new = QtWidgets.QRadioButton("New disk")
        self.disk_gb = QtWidgets.QSpinBox(minimum=1, maximum=4096, suffix=" GB")
        self.disk_old = QtWidgets.QRadioButton("Existing disk image")
        self.disk_path = E(placeholderText="qcow2, raw, vmdk, vdi...")
        self.disk_none = QtWidgets.QRadioButton("No disk (run the live ISO only)")
        self.disk_new.setChecked(True)
        self.fw = QtWidgets.QComboBox()
        self.fw.addItems(["BIOS (SeaBIOS)", "UEFI (OVMF)"])
        self.tpm = QtWidgets.QCheckBox("TPM 2.0 (swtpm)")
        self.sound = QtWidgets.QCheckBox("Sound")
        self.ssh = QtWidgets.QCheckBox("Forward a local port to the guest's SSH")
        self.folder = E(os.path.join(config.HOME, "VMs"))
        d0 = macboxvm.parse(config.ENV_PATH)
        num = lambda v, dflt: int(re.sub(r"\D", "", v) or dflt) if v else dflt
        self.mb_ver = QtWidgets.QComboBox(editable=True)
        self.mb_ver.addItems(["tahoe", "latest"])
        self.mb_cpus = QtWidgets.QSpinBox(minimum=1, maximum=64)
        self.mb_cpus.setValue(num(d0.get("MACBOX_CPUS"), 8))
        self.mb_mem = QtWidgets.QSpinBox(minimum=2, maximum=512, suffix=" GB")
        self.mb_mem.setValue(num(d0.get("MACBOX_MEMORY"), 12))
        self.mb_disk = QtWidgets.QSpinBox(minimum=32, maximum=4096, suffix=" GB")
        self.mb_disk.setValue(num(d0.get("MACBOX_DISK_SIZE"), 160))
        self.mb_res = E(d0.get("MACBOX_RESOLUTION", "1920x1080"))
        self.mb_copy = QtWidgets.QCheckBox("Start from my first macbox's settings (GPU tuning, coherent...), as a copy")
        self.mb_copy.setChecked(True)
        self.mb_ssh = QtWidgets.QCheckBox("Add an ssh alias for it to ~/.ssh/config")
        self.mb_ssh.setChecked(True)
        self.mb_sound = QtWidgets.QCheckBox("Sound for this VM")
        self.report = QtWidgets.QLabel("", objectName="hint", wordWrap=True)
        self.report.setTextInteractionFlags(Q.TextSelectableByMouse)
        self.start_after = False
        b_iso, b_disk, b_dir = (QtWidgets.QPushButton("Browse...") for _ in range(3))
        b_iso.clicked.connect(
            lambda: self.iso.setText(
                QtWidgets.QFileDialog.getOpenFileName(self, "Installer ISO", config.HOME, "Disc images (*.iso *.img);;All files (*)")[0]
                or self.iso.text()
            )
        )
        b_disk.clicked.connect(
            lambda: self.disk_path.setText(QtWidgets.QFileDialog.getOpenFileName(self, "Disk image", config.HOME)[0] or self.disk_path.text())
        )
        b_dir.clicked.connect(
            lambda: self.folder.setText(
                QtWidgets.QFileDialog.getExistingDirectory(self, "Where the VM folder goes", self.folder.text()) or self.folder.text()
            )
        )
        self.iso_row = hrow(self.iso, b_iso)
        cancel, make, go = (
            QtWidgets.QPushButton("Cancel"),
            QtWidgets.QPushButton("Create"),
            QtWidgets.QPushButton("Create and start", objectName="primary"),
        )
        self.buttons = (make, go)
        cancel.clicked.connect(self.reject)
        make.clicked.connect(lambda: self.finish(False))
        go.clicked.connect(lambda: self.finish(True))
        outer, lay, self.sa = scroll_body(self)
        lay.addWidget(QtWidgets.QLabel("New VM", objectName="h1"))
        lay.addWidget(
            hint(
                "Install and run any OS QEMU supports. Vitrine creates the disk, firmware and a run.sh in the VM's folder, lists the VM, and shows it here: "
                "install from the ISO, then Installer ISO > Detach."
            )
        )
        G = group
        self.g_os = G("Operating system", ("Name", self.name), ("Type", self.os), ("Architecture", self.arch), ("Installer ISO", self.iso_row))
        self.g_hw = G(
            "Hardware",
            ("Memory", self.ram),
            ("CPUs", self.cpus),
            self.disk_new,
            ("Size", self.disk_gb),
            self.disk_old,
            ("Image", hrow(self.disk_path, b_disk)),
            self.disk_none,
            ("Firmware", self.fw),
            self.tpm,
            self.sound,
            self.ssh,
        )
        self.g_mb = G(
            "macOS (macbox)",
            ("macOS version", self.mb_ver),
            ("CPUs", self.mb_cpus),
            ("Memory", self.mb_mem),
            ("Disk", self.mb_disk),
            ("Resolution", self.mb_res),
            self.mb_copy,
            self.mb_ssh,
            hint(
                "Each macOS VM is a completely separate macbox install: its own copy of macbox, its own folder for the tools, macOS installer and disk, its own Docker image, container, ports and ssh alias. "
                "Nothing is shared with your other macOS VMs, so it builds its own tools first (macbox build, 20 to 60 minutes) and downloads macOS from Apple (about 19 GB); the Apple licence screens are yours to accept. "
                "Needs room for all of that plus the disk."
            ),
        )
        self.sound_note = hint("")
        self.g_sound = G("Optional extra", self.mb_sound, self.sound_note)
        self.g_where = G("Where", ("Folder", hrow(self.folder, b_dir)))
        for g in (self.g_os, self.g_hw, self.g_mb, self.g_sound, self.g_where):
            lay.addWidget(g)
        lay.addStretch()
        self.report.setContentsMargins(28, 0, 28, 0)
        outer.addWidget(self.report)
        bar = QtWidgets.QHBoxLayout()
        bar.setContentsMargins(28, 0, 28, 0)
        bar.addStretch()
        for b in (cancel, make, go):
            bar.addWidget(b)
        outer.addLayout(bar)
        self.os.currentTextChanged.connect(self.apply_preset)
        for sig in (
            self.name.textChanged,
            self.iso.textChanged,
            self.disk_path.textChanged,
            self.folder.textChanged,
            self.arch.currentIndexChanged,
            self.fw.currentIndexChanged,
            self.tpm.toggled,
            self.disk_new.toggled,
            self.disk_old.toggled,
            self.disk_none.toggled,
            self.mb_ver.currentTextChanged,
            self.mb_cpus.valueChanged,
            self.mb_mem.valueChanged,
            self.mb_disk.valueChanged,
            self.mb_res.textChanged,
            self.mb_copy.toggled,
            self.mb_ssh.toggled,
            self.mb_sound.toggled,
        ):
            sig.connect(self.refresh)
        self.apply_preset(self.os.currentText())

    def prefill(self, c):
        """From a scan result: a disk image or a libvirt domain's disk."""
        if c.get("os") and self.os.findText(c["os"]) >= 0:
            self.os.setCurrentText(c["os"])
        self.name.setText(c["name"])
        if c.get("disk"):
            self.disk_old.setChecked(True)
            self.disk_path.setText(c["disk"])
        if c.get("ram"):
            self.ram.setValue(c["ram"])
        if c.get("cpus"):
            self.cpus.setValue(c["cpus"])
        if c.get("arch") and self.arch.findData(c["arch"]) >= 0:
            self.arch.setCurrentIndex(self.arch.findData(c["arch"]))
        if c.get("uefi"):
            self.fw.setCurrentIndex(1)

    def update_sound(self):
        """The sound patch is a separate, optional choice, goes into this VM's own copy of macbox, and says it is not part of macbox."""
        src = macboxvm.checkout()
        can = (
            bool(src)
            and subprocess.run(["git", "-C", src, "apply", "--cached", "--check", macboxvm.AUDIO_PATCH], capture_output=True).returncode == 0
        )
        base = (
            "Not part of the original macbox project, and macbox does not support it. It goes into this VM's own copy of macbox only (a patch to one file, macbox) and adds a virtio-sound device; "
            "other VMs and your own macbox checkout are not touched."
        )
        self.mb_sound.setEnabled(can)
        if can:
            self.mb_sound.setText("Sound for this VM: install the optional patch (not part of macbox)")
            self.sound_note.setText(base)
        else:
            self.mb_sound.setChecked(False)
            self.mb_sound.setText("Sound: not available")
            self.sound_note.setText(("The sound patch does not apply to this macbox version. " if src else "Install macbox first. ") + base)

    def is_macbox(self):
        return self.os.currentText() == MACOS_TYPE

    def set_mode(self):
        mb = self.is_macbox()
        form = self.g_os.layout()
        form.setRowVisible(self.arch, not mb)
        form.setRowVisible(self.iso_row, not mb)
        self.g_hw.setVisible(not mb)
        self.g_where.setVisible(not mb)
        self.g_mb.setVisible(mb)
        self.g_sound.setVisible(mb)
        QtCore.QTimer.singleShot(0, lambda: fit_dialog(self, self.sa))
        self.buttons[0].setText("Create" if not mb else "Add, install later")
        self.buttons[1].setText("Create and start" if not mb else "Build and install macOS")

    def apply_preset(self, name):
        self.set_mode()
        if name == MACOS_TYPE:
            return self.refresh()
        p = qemuvm.PRESETS[name]
        self.ram.setValue(p["ram"])
        self.cpus.setValue(p["cpus"])
        self.disk_gb.setValue(p["disk_gb"])
        self.fw.setCurrentIndex(1 if p["uefi"] else 0)
        self.tpm.setChecked(p["tpm"])
        self.refresh()

    def spec(self):
        if self.is_macbox():
            return {
                "kind": "macbox",
                "name": self.name.text().strip(),
                "macos": self.mb_ver.currentText().strip() or "tahoe",
                "cpus": self.mb_cpus.value(),
                "mem_gb": self.mb_mem.value(),
                "disk_gb": self.mb_disk.value(),
                "resolution": self.mb_res.text().strip(),
                "copy_settings": self.mb_copy.isChecked(),
                "ssh_alias": self.mb_ssh.isChecked(),
                "sound": self.mb_sound.isChecked(),
            }
        p = qemuvm.PRESETS[self.os.currentText()]
        return {
            "name": self.name.text().strip(),
            "folder": self.folder.text().strip() or os.path.join(config.HOME, "VMs"),
            "os": self.os.currentText(),
            "arch": self.arch.currentData() or "x86_64",
            "iso": self.iso.text().strip(),
            "ram": self.ram.value(),
            "cpus": self.cpus.value(),
            "disk_mode": "new" if self.disk_new.isChecked() else "existing" if self.disk_old.isChecked() else "none",
            "disk_gb": self.disk_gb.value(),
            "disk_path": self.disk_path.text().strip(),
            "uefi": self.fw.currentIndex() == 1,
            "tpm": self.tpm.isChecked(),
            "sound": self.sound.isChecked(),
            "ssh_port": qemuvm.free_port() if self.ssh.isChecked() else 0,
            "disk": p["disk"],
            "net": p["net"],
        }

    def refresh(self, *_):
        s = self.spec()
        if s.get("kind") == "macbox":
            block = macboxvm.problems(s, macboxvm.installs(config.ENV_PATH), macboxvm.checkout(), config.ENV_PATH)
            if s["name"] in self.taken and not any("already a macbox VM" in b for b in block):
                block.append(f"There is already a VM called {s['name']}.")
            if not s["name"]:
                block = ["Give the VM a name."]
            self.update_sound()
            ex = macboxvm.installs(config.ENV_PATH)
            note = [
                f"Own folder ~/.local/share/vitrine/macbox/{s['name'] or '...'}, image macbox-{s['name'] or '...'}:run, container macbox-{s['name'] or '...'}, ssh alias macbox-{s['name'] or '...'}, ports {macboxvm.free_port(2227, {i['ssh_port'] for i in ex})} (ssh) and {macboxvm.free_port(6082, {i['screen_port'] for i in ex})} (screen)."
            ]
            self.report.setText("\n".join(["Fix first: " + b for b in block] + note))
            for b in self.buttons:
                b.setEnabled(not block)
            return
        block, warn = qemuvm.problems(s)
        if s["name"] in self.taken:
            block.append(f"There is already a VM called {s['name']}.")
        if not s["name"]:
            block = ["Give the VM a name."] + [b for b in block if "name may use" not in b]
        self.report.setText("\n".join(["Fix first: " + b for b in block] + warn))
        for b in self.buttons:
            b.setEnabled(not block)

    def finish(self, start):
        self.start_after = start
        self.accept()
