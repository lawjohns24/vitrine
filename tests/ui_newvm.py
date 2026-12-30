"""New VM (install an OS) end to end, offscreen, real QEMU+KVM: create, boot an installer ISO, detach it, UEFI+TPM, force stop. Usage: ui_newvm.py SCRATCHDIR"""

import sys, os, time, json, shutil, subprocess

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import vitrine as m
from vitrine import config, qemuvm
from PySide6 import QtGui, QtWidgets

SP = sys.argv[1]
res = {}
VMS = SP + "/newvm-vms"
shutil.rmtree(VMS, ignore_errors=True)
os.makedirs(VMS)
open(SP + "/env-newvm", "w").write(f"MACBOX_HOME={SP}/no-macbox\n")
config.ENV_PATH = SP + "/env-newvm"
config.CFG_PATH = SP + "/newvm-config.json"
if os.path.exists(config.CFG_PATH):
    os.remove(config.CFG_PATH)
# a tiny bootable ISO: a boot sector that prints a line (stands in for an installer)
code = bytes.fromhex("BE117C" "AC" "08C0" "7406" "B40E" "CD10" "EBF5" "F4" "EBFD") + b"vitrine test OS booted\r\n\0"
iso_dir = SP + "/isodir"
shutil.rmtree(iso_dir, ignore_errors=True)
os.makedirs(iso_dir)
open(iso_dir + "/boot.img", "wb").write(code.ljust(2048, b"\0"))
ISO = SP + "/test-os.iso"
subprocess.run(
    ["xorriso", "-as", "mkisofs", "-quiet", "-o", ISO, "-b", "boot.img", "-no-emul-boot", "-boot-load-size", "4", "-c", "boot.cat", iso_dir],
    check=True,
    capture_output=True,
)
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


def bright(img):
    n = 0
    for y in range(0, img.height(), 2):
        for x in range(0, img.width(), 2):
            if QtGui.qGray(img.pixel(x, y)) > 128:
                n += 1
    return n


w = m.Panel()
w.resize(1100, 700)
w.show()
pump(1)
listing = [b.text() for b in w.message.findChildren(QtWidgets.QPushButton)]
ok("with no VM selected the main view offers New VM first", listing[0].startswith("New VM") and w.main_stack.currentIndex() == 1, listing)
res["architectures offered"] = qemuvm.arches()
res["kvm"] = qemuvm.kvm_ok("x86_64")


def make(name, osname, **over):
    def fake(self):
        self.name.setText(name)
        self.folder.setText(VMS)
        self.os.setCurrentText(osname)
        self.ram.setValue(512)
        self.cpus.setValue(1)
        self.disk_gb.setValue(1)
        for k, v in over.items():
            getattr(self, k).setText(v) if hasattr(getattr(self, k), "setText") else None
        if "fw" in over_extra:
            self.fw.setCurrentIndex(over_extra["fw"])
        self.start_after = True
        return QtWidgets.QDialog.Accepted

    return fake


over_extra = {}
# 1. Linux from an installer ISO
m.NewVmDialog.exec = make("lin", "Linux", iso=ISO)
w.new_vm()
saved = json.load(open(config.CFG_PATH))["vms"]["lin"]
d = VMS + "/lin"
ok("config.json entry", saved["qmp"] == d + "/qmp.sock" and saved["start"].endswith("run.sh") and saved["iso_link"] == d + "/installer.iso", saved)
ok(
    "VM folder has run.sh, disk, ISO link",
    all(os.path.exists(d + "/" + f) for f in ("run.sh", "disk.qcow2", "installer.iso", "vitrine-vm.json")) and os.path.islink(d + "/installer.iso"),
)
ok(
    "it is listed and its screen is open (Create and start)",
    w.vm["name"] == "lin" and w.main_stack.currentIndex() == 0 and "lin" in w.sidebar.names(),
)
t = wait(lambda: w.state == "running" and w.view.img is not None and bright(w.view.img) > 150, 40)
ok(f"Create and start: boots the ISO and shows its text ({t} s)", t is not None, (w.state, w.view.img and bright(w.view.img)))
if w.view.img:
    w.view.img.save(SP + "/newvm-iso.png")
ok("Installer ISO menu enabled", w.iso_menu.menuAction().isEnabled())
# 2. detach the installer, restart: boots the (empty) disk instead
w.detach_iso()
pump(0.5)
ok("detach removes the link", not os.path.lexists(d + "/installer.iso"))
w.confirm = lambda t: True
before = w.view.img.copy() if w.view.img else None
w.reset_vm()
pump(3)
if w.view.img:
    w.view.img.save(SP + "/newvm-after-detach.png")
ok("after detach + restart the screen is different (no ISO to boot)", w.view.img is not None and before is not None and w.view.img != before)
# 3. attach it again while running
w.attach_iso(ISO)
pump(0.5)
ok(
    "attach recreates the link",
    os.path.islink(d + "/installer.iso") and os.path.realpath(d + "/installer.iso") == os.path.realpath(ISO),
    w.statusBar().currentMessage(),
)
w.reset_vm()
t = wait(lambda: w.view.img is not None and bright(w.view.img) > 150 and w.view.img.pixel(10, 10) is not None, 15)
pump(3)
ok(
    "attached while running, restart boots the ISO again",
    w.view.img is not None and bright(w.view.img) > 150,
    bright(w.view.img) if w.view.img else None,
)
# 4. force stop
w.acts["kill"].trigger()
t = wait(lambda: w.state == "off", 10)
ok(f"Force stop ({t} s)", t is not None)
ok(
    "QEMU process is gone",
    not os.path.exists(d + "/qemu.pid") or subprocess.run(["kill", "-0", open(d + "/qemu.pid").read().strip()], capture_output=True).returncode != 0,
)
# 5. Start again from the saved VM, through the Start button
w.acts["start"].trigger()
t = wait(lambda: w.state == "running", 20)
ok(f"Start button runs the generated run.sh ({t} s)", t is not None)
w.acts["kill"].trigger()
wait(lambda: w.state == "off", 10)
# 6. Windows 11: UEFI + TPM
over_extra["fw"] = 1
m.NewVmDialog.exec = make("win", "Windows 11")
w.new_vm()
script = open(VMS + "/win/run.sh").read()
ok(
    "Windows 11 preset: UEFI pflash, TPM, SATA disk, e1000e",
    "OVMF" in script
    and "swtpm socket" in script
    and "tpm-tis" in script
    and "ide-hd" in script
    and "e1000e" in script
    and os.path.exists(VMS + "/win/OVMF_VARS.fd"),
)
t = wait(lambda: w.state == "running" and w.view.img is not None and w.view.img.width() != 640, 40)
ok(f"UEFI + TPM guest starts and the firmware draws its screen ({t} s)", t is not None, (w.state, w.view.img and w.view.img.width()))
ok("swtpm socket exists while it runs", os.path.exists(VMS + "/win/tpm/swtpm.sock"))
if w.view.img:
    w.view.img.save(SP + "/newvm-uefi.png")
w.acts["kill"].trigger()
wait(lambda: w.state == "off", 10)
pump(1.5)
time.sleep(1)
ok(
    "swtpm ends with QEMU (--terminate)",
    subprocess.run(["pgrep", "-f", VMS + "/win/tpm"], capture_output=True).stdout.strip() == b""
    and not os.path.exists(VMS + "/win/tpm/swtpm.sock")
    or subprocess.run(["pgrep", "-f", "swtpm.*win/tpm"], capture_output=True).returncode != 0,
)
over_extra.clear()
# 7. i386 guest and an existing disk
if any(a == "i386" for a, _ in qemuvm.arches()):
    shutil.rmtree(VMS + "/old", ignore_errors=True)
    subprocess.run(["qemu-img", "create", "-f", "qcow2", SP + "/existing.qcow2", "1G"], check=True, capture_output=True)

    def fake2(self):
        self.name.setText("old")
        self.folder.setText(VMS)
        self.arch.setCurrentIndex([self.arch.itemData(i) for i in range(self.arch.count())].index("i386"))
        self.os.setCurrentText("BSD / other")
        self.ram.setValue(256)
        self.disk_old.setChecked(True)
        self.disk_path.setText(SP + "/existing.qcow2")
        self.start_after = True
        return QtWidgets.QDialog.Accepted

    m.NewVmDialog.exec = fake2
    w.new_vm()
    s2 = open(VMS + "/old/run.sh").read()
    ok(
        "existing disk: used in place, format detected, not copied",
        f"file={SP}/existing.qcow2,if=none,id=hd0,format=qcow2" in s2 and not os.path.exists(VMS + "/old/disk.qcow2") and "qemu-system-i386" in s2,
    )
    t = wait(lambda: w.state == "running" and w.view.img is not None, 30)
    ok(f"i386 guest with an existing disk starts ({t} s)", t is not None, w.state)
    w.acts["kill"].trigger()
    wait(lambda: w.state == "off", 10)
# 8. problems are explained and block Create
dd = m.NewVmDialog(w, w.vms)
dd.name.setText("lin")
dd.folder.setText(VMS)
dd.refresh()
ok("existing VM name blocks Create with a reason", "already" in dd.report.text() and not dd.buttons[0].isEnabled(), dd.report.text())
dd.name.setText("fresh")
dd.iso.setText("/nonexistent.iso")
dd.refresh()
ok("missing ISO blocks Create", "ISO is not there" in dd.report.text() and not dd.buttons[1].isEnabled())
dd.iso.setText("")
dd.disk_old.setChecked(True)
dd.refresh()
ok("existing-disk mode without an image blocks Create", not dd.buttons[0].isEnabled())
dd.disk_new.setChecked(True)
dd.name.setText("fresh")
dd.refresh()
ok("a good spec enables Create", dd.buttons[0].isEnabled() and dd.buttons[1].isEnabled(), dd.report.text())
dd.grab().save(SP + "/ui-newvm.png")
# cleanup
for v in ("lin", "win", "old"):
    pf = f"{VMS}/{v}/qemu.pid"
    if os.path.exists(pf):
        try:
            os.kill(int(open(pf).read()), 9)
        except (OSError, ValueError):
            pass
w.thread.alive = False
w.thread.wait(3000)
bad = [k for k, v in res.items() if isinstance(v, str) and v.startswith("FAIL")]
print(json.dumps(res, indent=1))
print("FAILED:", bad or "none")
