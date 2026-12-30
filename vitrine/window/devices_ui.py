"""Disk, CD, USB and network of the selected VM: the icons and their quick changes."""

import os

from PySide6 import QtCore, QtWidgets

from .. import config, devices
from ..qmp import Qmp
from ..workers import DeviceWorker


class DevicesMixin:
    """Disk, CD, USB and network of the selected VM: the icons and their quick changes."""

    def is_up(self):
        return bool(self.vm) and (
            self.state in ("running", "paused", "suspended") or self.sidebar.state_of(self.vm["name"]) in ("running", "paused", "suspended", "busy")
        )

    def refresh_devices(self):
        if not self.vm or not self.vm.get("qmp"):
            return
        if not self.is_up():
            if self.dev_info:
                self.dev_info = {}
                self.devstrip.update_from({})
            return
        if getattr(self, "_dw", None) is not None and self._dw.isRunning():
            self._dev_again = True  # a change was just made: look again as soon as this look is done
            return
        self._dw = DeviceWorker(self.vm["name"], self.vm["qmp"])
        self._dw.done.connect(self._dev_in)
        self._dw.start()

    def _dev_in(self, name, info):
        if self.vm and self.vm["name"] == name and info.get("ok", True):
            for n in info.get("nics", []):
                n["down"] = n["netdev"] in self.link_down.get(name, set())
            self.dev_info = info
            self.devstrip.update_from(info)
        elif not info.get("ok", True):
            QtCore.QTimer.singleShot(600, self.refresh_devices)  # QMP was busy with someone else: try again
        if getattr(self, "_dev_again", False):
            self._dev_again = False
            QtCore.QTimer.singleShot(50, self.refresh_devices)

    def run_dev(self, fn, *args):
        good, text = fn(Qmp(self.vm["qmp"]), *args)
        self.msg(text if good else f"not done: {text}", 8000)
        if not good:
            QtWidgets.QMessageBox.warning(self, "Devices", text)
        self.refresh_devices()
        return good

    def device_menu(self, key, button):
        m = self.build_device_menu(key)
        if m:
            m.exec(button.mapToGlobal(QtCore.QPoint(0, -m.sizeHint().height())))

    def build_device_menu(self, key):
        """The quick changes for one kind of device. Nothing here touches a disk the VM boots from."""
        if not self.vm:
            return None
        vm, info, up = self.vm, self.dev_info, self.is_up()
        m = QtWidgets.QMenu(self)
        note = lambda t: m.addAction(t).setEnabled(False)
        ids = [d["id"] for d in info.get("disks", [])]
        if key == "cd" and vm.get("iso_link") and not up:  # a VM made here keeps its installer ISO as a link, so it can be changed while it is off
            tgt = os.path.realpath(vm["iso_link"]) if os.path.islink(vm["iso_link"]) else None
            note(f"Installer ISO: {tgt or 'none'}")
            m.addAction("Attach an ISO...", lambda: self.attach_iso())
            m.addAction("Detach", lambda: self.detach_iso()).setEnabled(bool(tgt))
        elif not up:
            note("Start the VM to change its devices")
        elif key == "disk":
            for d in info.get("disks", []):
                note(
                    f"{d['file'] or d['device']}   {d['size'] // 2**30 or d['size'] // 2**20} {'GB' if d['size'] >= 2**30 else 'MB'}, {d['format']}{', read-only' if d['ro'] else ''}"
                )
            if not info.get("disks"):
                note("No disks")
            m.addSeparator()
            m.addAction("Attach a virtual hard disk (qcow2, raw, vmdk...) as a USB drive...", lambda: self.dev_attach_disk(ids))
            for d in info.get("disks", []):
                if d["ours"]:
                    m.addAction(f"Detach {d['file']}", lambda i=d["id"]: self.run_dev(devices.detach, i))
        elif key == "cd":
            if not info.get("cds"):
                note("No CD / DVD drive yet: mount an image to add one")
            for c in info.get("cds", []):
                note(f"{c['id'] or c['device']}:  {c['file'] or 'empty'}")
                m.addAction("Insert an ISO...", lambda c=c: self.dev_insert(c))
                m.addAction("Eject", lambda c=c: self.dev_eject(c)).setEnabled(c["medium"])
                if c["ours"]:
                    m.addAction(f"Remove the drive {c['id']}", lambda i=c["id"]: self.run_dev(devices.detach, i))
            m.addSeparator()
            m.addAction("Mount an image as a new CD / DVD drive...", lambda: self.dev_mount_cd([c["id"] for c in info.get("cds", [])]))
        elif key == "usb":
            for x in info.get("usb", []):
                note(f"{x['product']}   {x['speed']}")
                if x["id"].startswith("vt-"):
                    m.addAction(f"Detach {x['product']}", lambda i=x["id"]: self.run_dev(devices.detach, i))
            if not info.get("usb"):
                note("No USB controller or devices")
            m.addSeparator()
            have = {x["id"] for x in info.get("usb", [])}
            sub = m.addMenu("Attach a USB device from this computer")
            host = [h for h in devices.host_usb() if f"vt-usb-{h['vid']}-{h['pid']}" not in have]
            for h in host:
                sub.addAction(f"{h['name']}  ({h['vid']}:{h['pid']})", lambda h=h: self.run_dev(devices.attach_usb_host, h["vid"], h["pid"]))
            if not host:
                sub.addAction("No other USB devices found").setEnabled(False)
            m.addAction("Attach a virtual hard disk as a USB drive...", lambda: self.dev_attach_disk(ids))
        elif key == "net":
            for n in info.get("nics", []):
                a = m.addAction(f"{n['nic']}   {n['kind'] or 'network'}   {n['mac']}")
                a.setCheckable(True)
                a.setChecked(not n["down"])
                a.setToolTip("Tick to connect, untick to disconnect (the guest sees the cable come out)")
                a.triggered.connect(lambda on, nd=n["netdev"]: self.dev_link(nd, on))
            if not info.get("nics"):
                note("No network adapter" + (" (macbox runs its own networking)" if vm.get("macbox") else ""))
            else:
                m.addSeparator()
                m.addAction(
                    "Details...", lambda: QtWidgets.QMessageBox.information(self, "Network", devices.hmp(Qmp(vm["qmp"]), "info network") or "nothing")
                )
        return m

    def dev_link(self, netdev, up):
        if self.run_dev(devices.set_link, netdev, up):
            s = self.link_down.setdefault(self.vm["name"], set())
            s.discard(netdev) if up else s.add(netdev)
            self._dev_in(self.vm["name"], dict(self.dev_info))

    def dev_attach_disk(self, ids):
        path = QtWidgets.QFileDialog.getOpenFileName(
            self, "Disk image to attach", config.HOME, "Disk images (*.qcow2 *.img *.raw *.vmdk *.vdi *.vhd *.vhdx *.iso);;All files (*)"
        )[0]
        if path:
            self.run_dev(devices.attach_disk, path, ids)

    def dev_mount_cd(self, ids):
        path = QtWidgets.QFileDialog.getOpenFileName(
            self, "Image to mount as a CD / DVD", config.HOME, "Disc and disk images (*.iso *.img *.ima *.raw *.qcow2 *.vmdk);;All files (*)"
        )[0]
        if path:
            self.run_dev(devices.attach_cd, path, ids)

    def dev_insert(self, c):
        path = QtWidgets.QFileDialog.getOpenFileName(self, "ISO to insert", config.HOME, "Disc images (*.iso *.img);;All files (*)")[0]
        if not path:
            return
        if self.vm.get("iso_link") and c["id"] == "cdrom0":
            self.attach_iso(path)
            self.refresh_devices()
        else:
            self.run_dev(devices.insert_medium, c, path)

    def dev_eject(self, c):
        if self.vm.get("iso_link") and c["id"] == "cdrom0":
            self.detach_iso()
            self.refresh_devices()
        else:
            self.run_dev(devices.eject_medium, c)
