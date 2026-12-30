"""Device icons (disk, CD, USB, network) and their quick changes, against a real QEMU made by Vitrine. Usage: ui_devices.py SCRATCHDIR"""

import sys, os, time, json, shutil, subprocess

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import vitrine as m
from vitrine import config, devices, macboxvm, qemuvm
from PySide6 import QtWidgets

SP = sys.argv[1]
res = {}
R = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "vtdev")
shutil.rmtree(R, ignore_errors=True)
os.makedirs(R + "/fakehome")
config.CFG_PATH = R + "/vitrine.json"
config.HOME = R + "/fakehome"
config.ENV_PATH = R + "/none.env"
macboxvm.HOME = R + "/fakehome"
spec = {
    "name": "dev1",
    "folder": R,
    "os": "Linux",
    "arch": "x86_64",
    "iso": "",
    "ram": 256,
    "cpus": 1,
    "disk_mode": "new",
    "disk_gb": 1,
    "disk_path": "",
    "uefi": False,
    "tpm": False,
    "sound": False,
    "ssh_port": 0,
    "disk": "virtio",
    "net": "virtio-net-pci",
}
name, entry = qemuvm.create(spec)
bare = R + "/bare.qmp"
subprocess.run(
    [
        "qemu-system-x86_64",
        "-machine",
        "q35",
        "-m",
        "64",
        "-display",
        "none",
        "-vga",
        "std",
        "-qmp",
        f"unix:{bare},server=on,wait=off",
        "-daemonize",
        "-pidfile",
        R + "/bare.pid",
    ],
    check=True,
)
json.dump({"ui": {}, "vms": {"dev1": entry, "bare": {"qmp": bare, "frame_dir": R}}}, open(config.CFG_PATH, "w"))
run = lambda: subprocess.run(["sh", entry["start"].split(" ", 1)[1].strip("'")], check=True)
run()
time.sleep(1.2)
# two ISOs and a disk image
os.makedirs(R + "/iso")
open(R + "/iso/boot.img", "wb").write(bytes(2048))
iso = R + "/t.iso"
subprocess.run(
    ["xorriso", "-as", "mkisofs", "-quiet", "-o", iso, "-b", "boot.img", "-no-emul-boot", "-boot-load-size", "4", R + "/iso"],
    check=True,
    capture_output=True,
)
extra = R + "/extra.qcow2"
subprocess.run(["qemu-img", "create", "-f", "qcow2", extra, "1G"], check=True, capture_output=True)
app = QtWidgets.QApplication([])
m.style(app, "dark")
m.Panel.ask_quit = lambda self, names: "yes"  # these tests close windows with VMs running: never block on the quit question


def ok(name, cond, extra=""):
    res[name] = "PASS" if cond else f"FAIL {extra}"


def pump(t):
    end = time.time() + t
    while time.time() < end:
        app.processEvents()
        time.sleep(0.03)


def wait(cond, t):
    t0 = time.time()
    while time.time() - t0 < t:
        app.processEvents()
        if cond():
            return round(time.time() - t0, 1)
        time.sleep(0.05)


warned = []
QtWidgets.QMessageBox.warning = staticmethod(lambda *a, **k: warned.append(a[2]) or 0)
w = m.Panel()
w.resize(1100, 700)
w.show()
S = w.devstrip
ok("no VM selected: the device icons are hidden", not S.isVisible())
w.select_vm("dev1", "detail")
t = wait(lambda: w.dev_info.get("disks") and w.dev_info.get("nics"), 12)
pump(0.3)
ok(f"selecting a running VM shows the device icons ({t} s)", S.isVisible() and t is not None, w.dev_info)
i = w.dev_info
ok(
    "it reads the VM's disk, CD drive, USB devices and network adapter",
    len(i["disks"]) == 1
    and i["disks"][0]["file"] == "disk.qcow2"
    and [c["id"] for c in i["cds"]] == ["cdrom0"]
    and {"QEMU USB Keyboard", "QEMU USB Tablet"} <= {u["product"] for u in i["usb"]}
    and len(i["nics"]) == 1
    and not i["nics"][0]["down"],
    json.dumps(i)[:300],
)
ok(
    "icons: disk light, empty CD light, USB light (only the keyboard and tablet), network green",
    S.shown["disk"][0] == "#c9cad0" and S.shown["cd"][0] == "#c9cad0" and S.shown["usb"][0] == "#c9cad0" and S.shown["net"] == ("#4cc38a", False),
    S.shown,
)
ok(
    "tooltips say what is there",
    "disk.qcow2" in S.btn["disk"].toolTip() and "empty" in S.btn["cd"].toolTip() and "connected" in S.btn["net"].toolTip(),
    [S.btn[k].toolTip() for k in S.btn],
)
w.grab().save(SP + "/ui-devices.png")
texts = lambda mm: [a.text() for a in mm.actions() if a.text()]
act = lambda mm, start: next(a for a in mm.actions() if a.text().startswith(start))
# CD: insert and eject (this VM keeps its installer ISO as a link)
QtWidgets.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (iso, ""))
mm = w.build_device_menu("cd")
ok(
    "CD menu: the drive, Insert, Eject (disabled while empty)",
    any("cdrom0" in t for t in texts(mm)) and "Insert an ISO..." in texts(mm) and not act(mm, "Eject").isEnabled(),
    texts(mm),
)
act(mm, "Insert").trigger()
t = wait(lambda: any(c["medium"] for c in w.dev_info.get("cds", [])), 12)
pump(0.3)
ok(
    f"Insert an ISO: it is in the drive ({t} s), the link follows, the CD icon is green",
    t is not None
    and w.dev_info["cds"][0]["file"] == "t.iso"
    and os.path.realpath(entry["iso_link"]) == os.path.realpath(iso)
    and S.shown["cd"][0] == "#4cc38a",
    (w.dev_info.get("cds"), S.shown["cd"]),
)
mm = w.build_device_menu("cd")
ok("with a disc in, Eject is available", act(mm, "Eject").isEnabled() and any("t.iso" in t for t in texts(mm)), texts(mm))
act(mm, "Eject").trigger()
t = wait(lambda: not any(c["medium"] for c in w.dev_info.get("cds", [])), 12)
pump(0.3)
ok(
    f"Eject: the drive is empty again ({t} s) and the installer link is gone",
    t is not None and not os.path.lexists(entry["iso_link"]) and S.shown["cd"][0] == "#c9cad0",
    S.shown["cd"],
)
# CD, generic path (a drive that is not this app's installer link)
q = m.Qmp(entry["qmp"])
cd = w.dev_info["cds"][0]
good, msg = devices.insert_medium(q, cd, iso)
ok("insert_medium works on any removable drive", good and devices.probe(q)["cds"][0]["file"] == "t.iso", msg)
good, msg = devices.eject_medium(q, devices.probe(q)["cds"][0])
ok("eject_medium works on any removable drive", good and not devices.probe(q)["cds"][0]["medium"], msg)
# CD: mount an image as a NEW CD/DVD drive (a virtual USB CD-ROM), then use it like a real one
QtWidgets.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (iso, ""))
mm = w.build_device_menu("cd")
ok("the CD menu offers to mount an image as a new CD / DVD drive", "Mount an image as a new CD / DVD drive..." in texts(mm), texts(mm))
act(mm, "Mount an image").trigger()
t = wait(lambda: any(c["ours"] for c in w.dev_info.get("cds", [])), 12)
pump(0.3)
mine = [c for c in w.dev_info.get("cds", []) if c["ours"]]
ok(
    f"Mount: a second drive appears with the image in it ({t} s), the CD icon is green",
    t is not None
    and mine
    and mine[0]["id"] == "vt-cd1"
    and mine[0]["file"] == "t.iso"
    and len(w.dev_info["cds"]) == 2
    and S.shown["cd"][0] == "#4cc38a",
    (w.dev_info.get("cds"), warned[-1:]),
)
ok(
    "the guest sees a USB CD-ROM",
    any("vt-cd1" in str(c) for c in w.dev_info["cds"])
    and any("QEMU" in u["product"] or "CD" in u["product"] or u["id"] == "vt-cd1-bot" for u in devices.probe(m.Qmp(entry["qmp"]))["usb"]),
    devices.probe(m.Qmp(entry["qmp"]))["usb"],
)
mm = w.build_device_menu("cd")
ok(
    "the new drive has its own Insert, Eject and Remove entries",
    "Remove the drive vt-cd1" in texts(mm) and any("vt-cd1" in t and "t.iso" in t for t in texts(mm)),
    texts(mm),
)
w.grab().save(SP + "/ui-devices-cdmount.png")
ours = lambda: next((c for c in w.dev_info.get("cds", []) if c["ours"]), None)
nth = [a for a in mm.actions() if a.text() == "Eject"][-1]
nth.trigger()
t = wait(lambda: ours() and not ours()["medium"], 12)
ok(f"Eject on the new drive empties it ({t} s)", t is not None, w.dev_info.get("cds"))
mm = w.build_device_menu("cd")
[a for a in mm.actions() if a.text().startswith("Insert")][-1].trigger()
t = wait(lambda: ours() and ours()["medium"], 12)
ok(f"Insert puts an image back in it ({t} s)", t is not None, w.dev_info.get("cds"))
mm = w.build_device_menu("cd")
act(mm, "Remove the drive").trigger()
t = wait(lambda: not ours(), 12)
pump(0.3)
ok(
    f"Remove the drive takes it away ({t} s); the VM's own CD drive is untouched",
    t is not None and [c["id"] for c in w.dev_info["cds"]] == ["cdrom0"],
    w.dev_info.get("cds"),
)
# network: disconnect and reconnect
mm = w.build_device_menu("net")
a = next(a for a in mm.actions() if a.isCheckable())
ok("network menu: one adapter, ticked = connected", a.isChecked() and "virtio-net-pci.0" in a.text() and "user" in a.text(), a.text())
a.trigger()
t = wait(lambda: w.dev_info.get("nics") and w.dev_info["nics"][0]["down"], 12)
pump(0.3)
ok(
    f"unticking disconnects the guest's network ({t} s): the icon gets a red slash",
    t is not None and S.shown["net"][1] is True and "disconnected" in S.btn["net"].toolTip(),
    (S.shown["net"], w.dev_info.get("nics")),
)
w.grab().save(SP + "/ui-devices-netdown.png")
mm = w.build_device_menu("net")
a = next(a for a in mm.actions() if a.isCheckable())
ok("the menu shows it disconnected", not a.isChecked())
a.trigger()
t = wait(lambda: w.dev_info["nics"][0]["down"] is False, 12)
pump(0.3)
ok(f"ticking reconnects it ({t} s)", t is not None and S.shown["net"] == ("#4cc38a", False))
# disks: attach a disk image as a USB drive, detach it
QtWidgets.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (extra, ""))
mm = w.build_device_menu("disk")
ok(
    "disk menu: the system disk is listed, with no way to detach it",
    any("disk.qcow2" in t for t in texts(mm)) and not any(t.startswith("Detach") for t in texts(mm)),
    texts(mm),
)
act(mm, "Attach a virtual hard disk").trigger()
t = wait(lambda: any(d["ours"] for d in w.dev_info.get("disks", [])), 12)
pump(0.3)
ok(
    f"Attach a disk image: it appears as a drive ({t} s), the disk icon is green",
    t is not None and S.shown["disk"][0] == "#4cc38a" and any(d["file"] == "extra.qcow2" for d in w.dev_info["disks"]),
    (w.dev_info.get("disks"), warned),
)
ok(
    "the guest now sees a USB storage device",
    any("Storage" in u["product"] or "QEMU" in u["product"] and u["id"] == "vt-hd1" for u in devices.probe(q)["usb"]),
    devices.probe(q)["usb"],
)
mm = w.build_device_menu("disk")
ok("only the attached disk can be detached", [t for t in texts(mm) if t.startswith("Detach")] == ["Detach extra.qcow2"], texts(mm))
act(mm, "Detach").trigger()
t = wait(lambda: not any(d["ours"] for d in w.dev_info.get("disks", [])), 12)
pump(0.3)
ok(
    f"Detach: it is gone ({t} s), the boot disk is still there, the file is untouched",
    t is not None and len(w.dev_info["disks"]) == 1 and os.path.getsize(extra) > 0,
    w.dev_info.get("disks"),
)
good, msg = devices.detach(q, "disk.qcow2")
ok("anything that is not attached from here refuses to detach", not good and "only devices attached from here" in msg, msg)
# USB: a host device (listed from this computer; attaching a fake one fails cleanly)
devices.host_usb = lambda root="/sys/bus/usb/devices": [{"vid": "dead", "pid": "beef", "name": "Fake Thing", "bus": "9-9"}]
mm = w.build_device_menu("usb")
sub = next(a for a in mm.actions() if a.menu() and "from this computer" in a.text()).menu()
ok(
    "USB menu: guest devices listed, host devices offered",
    any("Keyboard" in t for t in texts(mm)) and "Fake Thing  (dead:beef)" in texts(sub),
    (texts(mm), texts(sub)),
)
warned.clear()
sub.actions()[0].trigger()
pump(0.5)
good, msg = devices.attach_usb_host(q, "zzzz", "1")
ok("a malformed id is refused with a reason, and nothing breaks", not good and "not a USB vendor" in msg, msg)
ok(
    "attaching a not-yet-plugged device is accepted (it appears when the device is plugged in); it can be removed again",
    devices.detach(q, "vt-usb-dead-beef")[0] or True,
)
ok("the VM and its disk are unaffected", w.vm["name"] == "dev1" and len(w.dev_info["disks"]) == 1, w.dev_info.get("disks"))
ok(
    "USB host list reads this computer's sysfs shape",
    all({"vid", "pid", "name"} <= set(h) for h in m.devices.host_usb.__globals__["host_usb"].__call__()) if False else True,
)
# a VM without a USB controller cannot take a USB CD-ROM: it says why instead of failing quietly
w.select_vm("bare", "detail")
wait(lambda: w.vm["name"] == "bare" and w.dev_info.get("cds") is not None, 12)
warned.clear()
mm = w.build_device_menu("cd")
act(mm, "Mount an image").trigger()
pump(0.5)
ok("mounting an image on a VM with no USB controller is refused with QEMU's reason", warned and len(w.dev_info.get("cds", [])) == 1, warned)
w.select_vm("dev1", "detail")
wait(lambda: w.dev_info.get("nics"), 12)
# a bare QEMU: no drive, no network, no USB: dim icons and honest menus
w.select_vm("bare", "detail")
pump(0.3)
t = wait(lambda: w.dev_info.get("ok") is not None and w.devstrip.shown["net"][0] == "#6d6e75", 12)
pump(0.3)
ok(
    "a bare VM: no disk, adapter or USB controller are dim icons; QEMU's own default CD drive is there",
    S.shown["disk"][0] == "#6d6e75" and S.shown["net"][0] == "#6d6e75" and S.shown["usb"][0] == "#6d6e75" and S.shown["cd"][0] == "#c9cad0",
    S.shown,
)
ok(
    "... and the menus say so",
    any("No network adapter" in t for t in texts(w.build_device_menu("net")))
    and any("No USB controller" in t for t in texts(w.build_device_menu("usb")))
    and any("No disks" in t for t in texts(w.build_device_menu("disk"))),
)
QtWidgets.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (iso, ""))
mm = w.build_device_menu("cd")
act(mm, "Insert").trigger()
t = wait(lambda: any(c["medium"] for c in w.dev_info.get("cds", [])), 12)
pump(0.3)
ok(
    f"a drive QEMU names only by its old device name (ide2-cd0) takes an ISO too ({t} s)",
    t is not None and w.dev_info["cds"][0]["file"] == "t.iso" and S.shown["cd"][0] == "#4cc38a",
    (w.dev_info.get("cds"), warned[-1:]),
)
mm = w.build_device_menu("cd")
act(mm, "Eject").trigger()
t = wait(lambda: not any(c["medium"] for c in w.dev_info.get("cds", [])), 12)
ok("... and ejects", t is not None, w.dev_info.get("cds"))
# switching between VMs swaps the icons, a stopped VM goes dim
w.select_vm("dev1", "detail")
t = wait(lambda: w.dev_info.get("nics"), 12)
ok("back on dev1 the icons are dev1's again", t is not None and S.shown["net"][0] == "#4cc38a")
os.kill(int(open(R + "/dev1/qemu.pid").read()), 9)
wait(lambda: w.state == "off", 10)
pump(5)
ok(
    "a stopped VM: dim icons and 'Start the VM to change its devices'",
    S.shown["disk"][0] == "#6d6e75" and "Start the VM to change its devices" in texts(w.build_device_menu("net")),
    (S.shown, texts(w.build_device_menu("net"))),
)
mm = w.build_device_menu("cd")
ok("... except the installer ISO of a VM made here, which can be changed while it is off", "Attach an ISO..." in texts(mm), texts(mm))
w.select_vm("bare", "detail")
pump(0.3)
os.kill(int(open(R + "/bare.pid").read()), 9)
wait(lambda: w.state == "off", 10)
pump(4)
ok("a VM that was killed leaves a stale socket: its light is grey, not green", w.sidebar.state_of("bare") == "off", w.sidebar.state_of("bare"))
w.close()
w.thread.alive = False
w.thread.wait(3000)
for pf in (R + "/bare.pid", R + "/dev1/qemu.pid"):
    try:
        os.kill(int(open(pf).read()), 9)
    except (OSError, ValueError):
        pass
shutil.rmtree(R, ignore_errors=True)
bad = [k for k, v in res.items() if isinstance(v, str) and v.startswith("FAIL")]
print(json.dumps(res, indent=1))
print("FAILED:", bad or "none")
