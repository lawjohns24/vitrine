"""The VM list: startup, search, open, start, remove (list / delete files), scan and import. Real QEMU+KVM. Usage: ui_library.py SCRATCHDIR"""

import sys, os, time, json, shutil, subprocess

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import vitrine as m
from vitrine import config, qemuvm, scan
from PySide6 import QtCore, QtWidgets

SP = sys.argv[1]
res = {}
ROOT = SP + "/lib"
shutil.rmtree(ROOT, ignore_errors=True)
os.makedirs(ROOT + "/vms")
os.makedirs(ROOT + "/scan")
os.makedirs(ROOT + "/bin")
FAKEMB = ROOT + "/macbox-home"
os.makedirs(FAKEMB + "/home/.local/share/reims-ctl/vms/mac")
open(ROOT + "/env", "w").write(f"MACBOX_HOME={FAKEMB}\n")
config.ENV_PATH = ROOT + "/env"
config.CFG_PATH = ROOT + "/config.json"


def ok(name, cond, extra=""):
    res[name] = "PASS" if cond else f"FAIL {extra}"


app = QtWidgets.QApplication([])
m.style(app, "dark")
m.Panel.ask_quit = lambda self, names: "yes"  # these tests close windows with VMs running: never block on the quit question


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


def base_spec(name, **kw):
    p = qemuvm.PRESETS["Linux"]
    return {
        "name": name,
        "folder": ROOT + "/vms",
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
        "disk": p["disk"],
        "net": p["net"],
        **kw,
    }


# VMs the list starts with: a plain config VM, one Vitrine made, and the macbox one
name_b, entry_b = qemuvm.create(base_spec("made"))
json.dump({"vms": {"plain": {"qmp": ROOT + "/plain.qmp", "frame_dir": ROOT, "start": "true"}, name_b: entry_b}}, open(config.CFG_PATH, "w"))
w = m.Panel()
w.resize(1100, 700)
w.show()
pump(1.5)
SB = w.sidebar
rows = lambda: SB.names()
ok(
    "startup: nothing selected, the sidebar lists all three",
    w.main_stack.currentIndex() == 1 and w.vm is None and sorted(rows()) == ["mac", "made", "plain"],
    (w.main_stack.currentIndex(), rows()),
)
ok("each VM shows its type", {n: m.vm_kind(w.vms[n]) for n in rows()} == {"made": "Vitrine", "mac": "macOS (macbox)", "plain": "QEMU"})
ok("viewer actions are disabled until a VM is selected", not w.acts["start"].isEnabled() and not w.act_shot.isEnabled())
w.grab().save(SP + "/ui-sidebar-library.png")
# search
SB.filter.setText("mac")
ok("search 'mac' matches by name and by type (macbox)", rows() == ["mac"], rows())
SB.filter.setText("vitrine")
ok("search by the Vitrine type", rows() == ["made"], rows())
SB.filter.setText("QEMU")
ok("search by type", rows() == ["plain"], rows())
SB.filter.setText("zzz")
ok("search with no match", rows() == [])
SB.filter.setText("")
ok("search cleared shows all", len(rows()) == 3)
t = wait(lambda: SB.states.get("plain") == "off" and SB.states.get("made") == "off", 8)
ok("states are polled in the background: all off", t is not None, SB.states)
select = lambda n: SB.selected.emit(n)
# double-click on an off VM with a start command: starts it and opens its screen
select("made")
ok(
    "clicking an off VM shows its setup, with Start enabled",
    w.main_stack.currentIndex() == 2 and w.detail.b_start.isEnabled() and w.detail.b_remove.isEnabled(),
)
SB.activated.emit("made")
t = wait(lambda: w.vm and w.vm["name"] == "made" and w.state == "running" and w.view.img is not None, 30)
ok(f"double-click: the VM starts and its screen opens ({t} s)", t is not None, (w.vm and w.vm["name"], w.state))
ok("screen page is showing", w.main_stack.currentIndex() == 0)
w.deselect()
pump(0.3)
ok("deselecting returns to the select-or-create message, the VM keeps running", w.main_stack.currentIndex() == 1 and w.vm is None)
t = wait(lambda: SB.state_of("made") == "running", 10)
ok(f"the running VM has a green light ({t} s)", t is not None and m.light_color("running").name() == "#4cc38a", SB.states)
select("made")
ok("Start is disabled while it runs", not w.detail.b_start.isEnabled())
# a running VM: double-click only opens it
started = []
_orig_start = m.Panel.start_vm
m.Panel.start_vm = lambda self: started.append(self.vm["name"])
SB.activated.emit("made")
pump(0.3)
ok("double-click on a running VM only opens its screen", not started and w.main_stack.currentIndex() == 0)
w.deselect()
pump(0.3)
SB.activated.emit("plain")
pump(0.3)
ok(
    "double-click on an off VM with a start command starts it and opens it",
    started == ["plain"] and w.vm["name"] == "plain" and w.main_stack.currentIndex() == 0,
    (started, w.vm and w.vm["name"]),
)
m.Panel.start_vm = _orig_start
w.deselect()
pump(0.3)
# remove
msgs = []
QtWidgets.QMessageBox.information = staticmethod(lambda *a, **k: msgs.append(a[2]) or 0)
QtWidgets.QMessageBox.warning = staticmethod(lambda *a, **k: msgs.append(a[2]) or 0)
w.remove_named("mac")
ok("macbox VM cannot be removed, and says why", "mac" in w.vms and msgs and "first macbox VM" in msgs[-1], msgs)
w.ask_remove = lambda n, f: "list"
w.remove_named("plain")
pump(0.3)
ok(
    "Remove from the list: gone from config.json and the sidebar",
    "plain" not in json.load(open(config.CFG_PATH))["vms"] and "plain" not in w.vms and "plain" not in rows(),
)
asked = []
w.ask_remove = lambda n, f: asked.append(f) or "wipe"
w.remove_named("made")
pump(0.3)
ok(
    "delete files is offered for a Vitrine VM, refused while it runs",
    asked == [ROOT + "/vms/made"] and "running" in msgs[-1] and os.path.isdir(ROOT + "/vms/made") and "made" in w.vms,
    (asked, msgs[-1]),
)
w.select_vm("made")
w.confirm = lambda t: True
w.acts["kill"].trigger()
wait(lambda: w.state == "off", 10)
w.deselect()
pump(0.5)
w.remove_named("made")
pump(0.3)
ok(
    "Remove and delete its files: folder and entry gone",
    not os.path.exists(ROOT + "/vms/made")
    and "made" not in json.load(open(config.CFG_PATH))["vms"]
    and "made" not in rows()
    and w.main_stack.currentIndex() == 1,
)
# scan: build something of every kind
subprocess.run(["qemu-img", "create", "-f", "qcow2", ROOT + "/scan/old-debian.qcow2", "1G"], check=True, capture_output=True)
n2, e2 = qemuvm.create(base_spec("lost"))
json_cfg = json.load(open(config.CFG_PATH))
assert "lost" not in json_cfg["vms"]  # a Vitrine folder that is not in the list
open(ROOT + "/scan/start-it.sh", "w").write(
    "#!/bin/sh\ncd \"$(dirname \"$0\")\"\nexec qemu-system-x86_64 -name scripted -m 64 -display none -qmp unix:scripted.qmp,server=on,wait=off\n"
)
sock = ROOT + "/running.qmp"
pidf = ROOT + "/running.pid"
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
        "-name",
        "live-one",
        "-qmp",
        f"unix:{sock},server=on,wait=off",
        "-daemonize",
        "-pidfile",
        pidf,
    ],
    check=True,
)
open(ROOT + "/bin/virsh", "w").write("""#!/bin/sh
case "$*" in
  *"list --all --name"*) case "$*" in *session*) echo "fedora-test"; echo;; esac;;
  *"dumpxml fedora-test"*) cat <<EOF
<domain type='kvm'><name>fedora-test</name><memory unit='KiB'>1048576</memory><vcpu>3</vcpu>
<os firmware='efi'><type arch='x86_64' machine='q35'>hvm</type></os>
<devices><disk type='file' device='disk'><source file='$VIRSH_DISK'/></disk></devices></domain>
EOF
;;
esac
""")
os.chmod(ROOT + "/bin/virsh", 0o755)
subprocess.run(["qemu-img", "create", "-f", "qcow2", ROOT + "/scan/fedora.qcow2", "1G"], check=True, capture_output=True)
os.environ["PATH"] = ROOT + "/bin:" + os.environ["PATH"]
os.environ["VIRSH_DISK"] = ROOT + "/scan/fedora.qcow2"
time.sleep(1)
orig_mf = scan.vitrine_folders
scan.vitrine_folders = lambda dirs=None: orig_mf([ROOT + "/vms"])
scan.VM_DIRS[:] = [ROOT + "/scan"]
kq, kd = w.known_sets()
kq.add(os.path.expanduser("~/.local/share/macbox/home/.local/share/reims-ctl/vms/mac/qmp.sock"))  # the real macbox VM is running on this machine
sd = m.ScanDialog(w, kq, kd)
t = wait(lambda: sd.list.count() >= 5, 30)
kinds = sorted(sd.list.item(i).data(QtCore.Qt.UserRole)["kind"] for i in range(sd.list.count()))
res["scan found"] = [
    (sd.list.item(i).data(QtCore.Qt.UserRole)["kind"], sd.list.item(i).data(QtCore.Qt.UserRole)["name"]) for i in range(sd.list.count())
]
ok(
    "scan finds a running QEMU, a run script, a Vitrine folder, a disk image and a libvirt domain",
    kinds == ["disk", "libvirt", "running", "script", "vitrine"],
    kinds,
)
ok(
    "it does not offer the macbox VM again",
    not any(sd.list.item(i).data(QtCore.Qt.UserRole).get("entry", {}).get("qmp", "").startswith(FAKEMB) for i in range(sd.list.count())),
)
sd.grab().save(SP + "/ui-scan.png")
for i in range(sd.list.count()):
    sd.list.item(i).setCheckState(QtCore.Qt.Checked)
chosen = sd.chosen()
# disk / libvirt open New VM prefilled: accept as is
seen = []


def fake_new(self):
    seen.append((self.name.text(), self.disk_old.isChecked(), self.disk_path.text(), self.ram.value(), self.cpus.value(), self.fw.currentIndex()))
    self.folder.setText(ROOT + "/vms")
    self.ram.setValue(128)
    self.start_after = False
    return QtWidgets.QDialog.Accepted


m.NewVmDialog.exec = fake_new
sd.close()
w.import_found(chosen)
pump(0.5)
names = sorted(w.vms)
res["after import"] = names
ok(
    "running, script and Vitrine entries were added to the list",
    any(n.startswith("live-one") for n in names) and "scripted" in names and "lost" in names,
    names,
)
ok("the running VM's entry points at its QMP socket", json.load(open(config.CFG_PATH))["vms"].get("live-one", {}).get("qmp") == sock)
ok(
    "the script entry starts the script",
    json.load(open(config.CFG_PATH))["vms"]["scripted"]["start"].endswith("start-it.sh'")
    or json.load(open(config.CFG_PATH))["vms"]["scripted"]["start"].endswith("start-it.sh"),
)
disk_seen = [s for s in seen if s[2].endswith("old-debian.qcow2")]
lv_seen = [s for s in seen if s[0] == "fedora-test"]
ok("a disk image opens New VM with that disk filled in", disk_seen and disk_seen[0][1] is True, seen)
ok(
    "a libvirt domain opens New VM with its disk, memory, CPUs and UEFI",
    lv_seen and lv_seen[0][2].endswith("fedora.qcow2") and lv_seen[0][3] == 1024 and lv_seen[0][4] == 3 and lv_seen[0][5] == 1,
    lv_seen,
)
ok(
    "the imported disks became Vitrine VMs that use the original disk in place",
    "old-debian" in names
    and "fedora-test" in names
    and "disk.qcow2" not in " ".join(os.listdir(ROOT + "/vms/old-debian"))
    and ("old-debian.qcow2" in open(ROOT + "/vms/old-debian/run.sh").read())
    and ("fedora.qcow2" in open(ROOT + "/vms/fedora-test/run.sh").read())
    and "format=qcow2" in open(ROOT + "/vms/fedora-test/run.sh").read(),
    names,
)
ok("imports show in the sidebar", {"old-debian", "fedora-test", "scripted", "lost"} <= set(rows()), rows())
kq, kd = w.known_sets()
kq.add(os.path.expanduser("~/.local/share/macbox/home/.local/share/reims-ctl/vms/mac/qmp.sock"))
k = scan.scan(kq, kd)
ok(
    "a second scan offers nothing that was already imported",
    not any(c["kind"] in ("running", "script", "vitrine") for c in k) and not any(c["name"] in ("old-debian", "fedora-test") for c in k),
    [(c["kind"], c["name"]) for c in k],
)
# the imported running VM is live
w.select_vm("live-one")
t = wait(lambda: w.state == "running" and w.view.img is not None, 15)
ok(f"the imported running VM can be opened and viewed ({t} s)", t is not None, w.state)
w.confirm = lambda t: True
w.acts["kill"].trigger()
wait(lambda: w.state == "off", 10)
for pf in (pidf,):
    try:
        os.kill(int(open(pf).read()), 9)
    except (OSError, ValueError):
        pass
w.thread.alive = False
w.thread.wait(3000)
bad = [k for k, v in res.items() if isinstance(v, str) and v.startswith("FAIL")]
print(json.dumps(res, indent=1))
print("FAILED:", bad or "none")
