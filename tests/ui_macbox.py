"""macOS (macbox) in New VM: every extra macOS VM is a completely separate macbox install (own copy of macbox, home, image, container, ports, ssh alias, config).
Stubbed macbox commands, real QEMU, real git. Usage: ui_macbox.py SCRATCHDIR"""

import sys, os, time, json, shutil, subprocess, hashlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import vitrine as m
from vitrine import config, macboxvm
from PySide6 import QtCore, QtWidgets

SP = sys.argv[1]
res = {}
R = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "vtmbx")
shutil.rmtree(R, ignore_errors=True)  # short: a unix socket path is limited to 107 bytes
for d in ("conf", "bin", "home", "fakehome/.ssh", "inst"):
    os.makedirs(f"{R}/{d}")
HOMEDIR = R + "/home"
DEF = R + "/conf/macbox.env"
SSHC = R + "/ssh_config"
LOG = R + "/stub.log"
SRC = R + "/source"
open(DEF, "w").write(f"""# macbox settings
MACBOX_HOME={HOMEDIR}
MACBOX_IMAGE=macbox:run
MACBOX_VM=mac
MACBOX_CONTAINER=macbox
MACBOX_SSH_HOST=macbox
MACBOX_SSH_PORT=2226
MACBOX_SCREEN_PORT=6081
MACBOX_GUEST_USER=dev
MACBOX_CPUS=6
MACBOX_MEMORY=10G
MACBOX_DISK_SIZE=120G
MACBOX_RESOLUTION=1920x1080
MACBOX_GPU_TUNING=auto
MACBOX_COHERENT=auto
MACBOX_AUDIO=on
""")
open(SSHC, "w").write("Host otherhost\n  HostName example.org\n\n# >>> macbox\nHost macbox\n  Port 2226\n# <<< macbox\n")
vmdir = lambda home, n: f"{home}/home/.local/share/reims-ctl/vms/{n}"
os.makedirs(vmdir(HOMEDIR, "mac"))
open(vmdir(HOMEDIR, "mac") + "/vm.toml", "w").write("[vm]\n")
STUB = """#!/bin/sh
CONF="$MACBOX_CONFIG"; [ -n "$CONF" ] || CONF=@DEF@
. "$CONF"
echo "$MACBOX_VM|$MACBOX_CONFIG|$0|$*" >> @LOG@
d="$MACBOX_HOME/home/.local/share/reims-ctl/vms/$MACBOX_VM"
case "$1" in
  build) mkdir -p "$MACBOX_HOME/home/.local/share/reims-ctl/qemu"; echo built ;;
  create) mkdir -p "$d"; echo "[vm]" > "$d/vm.toml"; echo created ;;
  up) mkdir -p "$d"; rm -f "$d/qmp.sock"; qemu-system-x86_64 -machine q35 -m 64 -display none -vga std -qmp unix:$d/qmp.sock,server=on,wait=off -daemonize -pidfile $d/pid 3>&- 4>&- 5>&- 6>&- 7>&- 8>&- 9>&-; echo up ;;
  down) [ -f "$d/pid" ] && kill "$(cat "$d/pid")" 2>/dev/null; rm -f "$d/qmp.sock" "$d/pid"; echo down ;;
  next) echo "next step (stub)" ;;
esac
""".replace("@DEF@", DEF).replace("@LOG@", LOG)
open(R + "/bin/macbox", "w").write(STUB)
os.chmod(R + "/bin/macbox", 0o755)


def git_source(path, content):
    os.makedirs(path)
    subprocess.run(["git", "init", "-q", path], check=True)
    open(path + "/macbox", "w").write(content)
    os.chmod(path + "/macbox", 0o755)
    subprocess.run(["git", "-C", path, "-c", "user.name=t", "-c", "user.email=t@t", "add", "."], check=True)
    subprocess.run(["git", "-C", path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x"], check=True)


git_source(SRC, STUB)
os.environ["PATH"] = R + "/bin:" + os.environ["PATH"]
os.environ["MACBOX_DIR"] = SRC
config.ENV_PATH = DEF
config.CFG_PATH = R + "/vitrine.json"
config.SSH_CONFIG = SSHC
config.HOME = R + "/fakehome"
macboxvm.HOME = R + "/fakehome"
macboxvm.ROOT = R + "/inst"
dropped = []
macboxvm.drop_image = lambda tag: dropped.append(tag)
json.dump({"ui": {"startup_list": True}, "vms": {}}, open(config.CFG_PATH, "w"))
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


sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
captured = []


def fake_start(prog, args=[]):
    captured.append([prog, *args])
    if prog in ("gnome-terminal", "x-terminal-emulator", "xterm"):
        subprocess.run(["bash", "-lc", args[-1]], stdin=subprocess.DEVNULL, capture_output=True)  # what the terminal would run
    else:
        subprocess.Popen([prog, *args], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


QtCore.QProcess.startDetached = staticmethod(fake_start)
msgs = []
QtWidgets.QMessageBox.information = staticmethod(lambda *a, **k: msgs.append(a[2]) or 0)
QtWidgets.QMessageBox.warning = staticmethod(lambda *a, **k: msgs.append(a[2]) or 0)
w = m.Panel()
w.resize(1100, 700)
w.show()
pump(1.2)
SB = w.sidebar
def_hash = sha(DEF)
src_status = lambda p: subprocess.run(["git", "-C", p, "status", "--short"], capture_output=True, text=True).stdout.strip()
state = lambda n: SB.state_of(n)
ok(
    "startup: the first macOS VM is listed, created (not pending), as macOS (macbox)",
    "mac" in SB.names() and state("mac") != "pending" and m.vm_kind(w.vms["mac"]) == "macOS (macbox)",
    (SB.names(), state("mac")),
)
# the dialog
d = m.NewVmDialog(w, w.vms)
d.os.setCurrentText(m.MACOS_TYPE)
pump(0.1)
ok("Type 'macOS (macbox)' is offered", d.os.findText(m.MACOS_TYPE) >= 0)
ok("macOS mode: macbox settings shown, QEMU hardware hidden", not d.g_mb.isHidden() and d.g_hw.isHidden() and d.g_where.isHidden())
ok("macOS mode: the buttons say what they do", d.buttons[0].text() == "Add, install later" and d.buttons[1].text() == "Build and install macOS")
ok(
    "the dialog says each macOS VM is completely separate, with its build and download cost",
    "completely separate" in d.g_mb.findChildren(QtWidgets.QLabel)[-1].text()
    and "build its own tools" in d.g_mb.findChildren(QtWidgets.QLabel)[-1].text()
    or "builds its own tools" in " ".join(l.text() for l in d.g_mb.findChildren(QtWidgets.QLabel)),
)
d.name.setText("")
d.refresh()
ok("a name is required", not d.buttons[0].isEnabled() and "name" in d.report.text().lower())
d.name.setText("mac")
d.refresh()
ok("an existing macbox VM name is refused", not d.buttons[1].isEnabled() and "already" in d.report.text(), d.report.text())
d.name.setText("bad name!")
d.refresh()
ok("a bad name is refused", not d.buttons[1].isEnabled())
d.name.setText("mac2")
d.refresh()
ok(
    "a good name shows its own folder, image, container and ports",
    d.buttons[0].isEnabled()
    and "vitrine/macbox/mac2" in d.report.text()
    and "macbox-mac2:run" in d.report.text()
    and "2227" in d.report.text()
    and "6082" in d.report.text(),
    d.report.text(),
)
d.grab().save(SP + "/ui-newvm-macbox.png")
ok(
    "the sound patch is its own group, shown for macOS only, off by default",
    not d.g_sound.isHidden() and d.g_sound.title() == "Optional extra" and d.mb_sound.isCheckable() and not d.mb_sound.isChecked(),
)
ok(
    "it says it is not part of the original project and goes into this VM's own copy",
    "Not part of the original macbox project" in d.sound_note.text() and "own copy of macbox" in d.sound_note.text(),
    d.sound_note.text(),
)
ok(
    "on a macbox the patch does not apply to, sound is unavailable and says why",
    not d.mb_sound.isEnabled() and "not available" in d.mb_sound.text() and "does not apply" in d.sound_note.text(),
    (d.mb_sound.text(), d.sound_note.text()),
)
d.os.setCurrentText("Linux")
ok("the sound group is hidden for other OS types", d.g_sound.isHidden())
d.os.setCurrentText(m.MACOS_TYPE)
os.environ["MACBOX_DIR"] = ""
d.refresh()
ok(
    "without a macbox checkout Create is blocked and says how to install it",
    not d.buttons[0].isEnabled() and "not installed" in d.report.text(),
    d.report.text(),
)
os.environ["MACBOX_DIR"] = SRC


def fake_dialog(name, ver, cpus, mem, disk, res_, start, sound=False):
    def ex(self):
        self.os.setCurrentText(m.MACOS_TYPE)
        self.name.setText(name)
        self.mb_ver.setCurrentText(ver)
        self.mb_cpus.setValue(cpus)
        self.mb_mem.setValue(mem)
        self.mb_disk.setValue(disk)
        self.mb_res.setText(res_)
        self.mb_sound.setChecked(sound)
        self.start_after = start
        return QtWidgets.QDialog.Accepted

    m.NewVmDialog.exec = ex


fake_dialog("mac2", "tahoe", 4, 8, 100, "1600x900", False)
w.new_vm()
pump(0.5)
I2 = R + "/inst/mac2"
E2 = R + "/conf/mac2.env"
e2 = macboxvm.parse(E2)
ok(
    "mac2 is its own install: own home, image, container, ssh alias, ports",
    e2.get("MACBOX_HOME") == I2 + "/home"
    and e2.get("MACBOX_IMAGE") == "macbox-mac2:run"
    and e2.get("MACBOX_CONTAINER") == "macbox-mac2"
    and e2.get("MACBOX_SSH_HOST") == "macbox-mac2"
    and e2.get("MACBOX_SSH_PORT") == "2227"
    and e2.get("MACBOX_SCREEN_PORT") == "6082"
    and e2.get("MACBOX_HOME") != HOMEDIR,
    e2,
)
ok(
    "mac2: the size you chose",
    e2.get("MACBOX_CPUS") == "4"
    and e2.get("MACBOX_MEMORY") == "8G"
    and e2.get("MACBOX_DISK_SIZE") == "100G"
    and e2.get("MACBOX_RESOLUTION") == "1600x900",
    e2,
)
ok(
    "mac2 started from a copy of the first install's other settings",
    e2.get("MACBOX_GPU_TUNING") == "auto" and e2.get("MACBOX_GUEST_USER") == "dev",
    e2,
)
ok("mac2: sound is off (its own choice; not copied)", e2.get("MACBOX_AUDIO") == "off", e2.get("MACBOX_AUDIO"))
ok(
    "mac2 has its own copy of macbox: a real, independent git clone",
    os.path.isfile(I2 + "/repo/macbox")
    and os.path.isdir(I2 + "/repo/.git")
    and I2 + "/repo" == subprocess.run(["git", "-C", I2 + "/repo", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip(),
)
objs = [os.path.join(dp, f) for dp, _, fs in os.walk(I2 + "/repo/.git/objects") for f in fs]
ok("... sharing no files with the source (no hard links)", objs and all(os.stat(o).st_nlink == 1 for o in objs))
ok("the first install and its macbox checkout are untouched", sha(DEF) == def_hash and src_status(SRC) == "" and os.path.isdir(vmdir(HOMEDIR, "mac")))
ssh = open(SSHC).read()
ok(
    "ssh alias added, the user's other hosts kept",
    "Host macbox-mac2" in ssh and "Port 2227" in ssh and "Host otherhost" in ssh and "Host macbox\n" in ssh and ssh.count("Host macbox-mac2") == 1,
    ssh,
)
ok(
    "it is in the sidebar as a macOS VM, setup pending, with its own config",
    state("mac2") == "pending" and m.vm_kind(w.vms["mac2"]) == "macOS (macbox)" and w.vms["mac2"]["env"].endswith("mac2.env"),
    (state("mac2"), w.vms["mac2"].get("env")),
)
ok(
    "its setup page is showing, with Install offered and Start disabled",
    w.main_stack.currentIndex() == 2
    and w.vm["name"] == "mac2"
    and w.detail.b_install.isVisible()
    and not w.detail.b_start.isEnabled()
    and "Setup pending" in w.detail.state.text(),
    w.detail.state.text(),
)
v2 = w.vms["mac2"]
ok(
    "its commands run its own copy of macbox with its own config",
    v2["macbox"] == I2 + "/repo/macbox"
    and I2 + "/repo/macbox" in v2["start"]
    and f"MACBOX_CONFIG={E2}" in v2["start"]
    and f"MACBOX_CONFIG={E2}" in v2["stop_all"],
    v2["start"],
)
ok(
    "the first install keeps using the shared macbox command, no config override",
    "MACBOX_CONFIG" not in w.vms["mac"]["start"] and not w.vms["mac"].get("repo"),
    w.vms["mac"]["start"],
)
fake_dialog("mac3", "latest", 4, 8, 64, "1920x1080", True)
captured.clear()
w.new_vm()
pump(0.5)
I3 = R + "/inst/mac3"
e3 = macboxvm.parse(R + "/conf/mac3.env")
ok(
    "a third one is separate again: other folder, image, ports",
    e3.get("MACBOX_HOME") == I3 + "/home"
    and e3.get("MACBOX_IMAGE") == "macbox-mac3:run"
    and e3.get("MACBOX_SSH_PORT") == "2228"
    and e3.get("MACBOX_SCREEN_PORT") == "6083"
    and os.path.isdir(I3 + "/repo/.git"),
    e3,
)
ok("Build and install macOS opens a terminal", any(c[0] in ("gnome-terminal", "x-terminal-emulator", "xterm") for c in captured), captured)
lines = open(LOG).read().splitlines()
mine = [l for l in lines if l.startswith("mac3|")]
ok(
    "it ran its own copy: doctor, then build, then create, in that order, with its config",
    [l.split("|")[3].split()[0] for l in mine] == ["doctor", "build", "create"]
    and all(l.split("|")[1] == R + "/conf/mac3.env" and l.split("|")[2] == I3 + "/repo/macbox" for l in mine),
    mine,
)
ok(
    "adding macOS VMs never touched the first one: none of its commands ran",
    not any(l.startswith("mac|") for l in lines) and w.vms["mac"].get("repo") is None,
    [l for l in lines if l.startswith("mac|")],
)
ok(
    "create made the VM: the list drops 'Setup pending' by itself",
    wait(lambda: (w._attach_tick(), state("mac3") != "pending")[1], 12) is not None,
    state("mac3"),
)
ok(
    "its tools and VM are in its own home, not the first one's",
    os.path.isdir(I3 + "/home/home/.local/share/reims-ctl/qemu")
    and os.path.isfile(vmdir(I3 + "/home", "mac3") + "/vm.toml")
    and not os.path.exists(vmdir(HOMEDIR, "mac3")),
)
# double-click a pending one: asks, then builds and creates
w.confirm = lambda t: True
captured.clear()
SB.activated.emit("mac2")
pump(0.5)
mine2 = [l for l in open(LOG).read().splitlines() if l.startswith("mac2|")]
ok(
    "double-click on a pending macOS VM offers to install it: its own build, then create",
    [l.split("|")[3].split()[0] for l in mine2] == ["doctor", "build", "create"]
    and "create --macos tahoe" in mine2[-1]
    and all(l.split("|")[2] == I2 + "/repo/macbox" for l in mine2),
    mine2,
)
w._attach_tick()
pump(0.3)
ok("mac2 is created now", state("mac2") != "pending", state("mac2"))
SB.activated.emit("mac2")
t = wait(lambda: w.vm and w.vm["name"] == "mac2" and w.state == "running" and w.view.img is not None, 30)
ok(f"Start and open runs mac2's own macbox up ({t} s)", t is not None, w.state)
ok(
    "up ran mac2's copy with mac2's config",
    any(
        l.startswith("mac2|") and l.split("|")[3] == "up" and l.split("|")[2] == I2 + "/repo/macbox" and l.split("|")[1] == E2
        for l in open(LOG).read().splitlines()
    ),
)
ok(
    "VM (macbox) settings show mac2's config, not the first one's",
    w.env_widgets["MACBOX_RESOLUTION"].text() == "1600x900" and w.env_widgets["MACBOX_AUDIO"].currentText() == "off",
    w.env_widgets["MACBOX_RESOLUTION"].text(),
)
w.env_widgets["MACBOX_REFRESH"].setText("75")
w.confirm = lambda t: False
w.save_env()
ok("saving writes mac2.env and leaves the first config alone", "MACBOX_REFRESH=75" in open(E2).read() and sha(DEF) == def_hash)
ok(
    "resolution/restart commands use mac2's copy and config",
    w.mbcmd("resolution 800x600").startswith(f"env MACBOX_CONFIG={E2} {I2}/repo/macbox ") and not w.mbcmd("down", w.vms["mac"]).startswith("env "),
    w.mbcmd("resolution 800x600"),
)
ok("macbox: next step is available for a macOS VM", w.act_mbnext.isEnabled())
w.act_mbnext.trigger()
pump(0.3)
ok("next step runs mac2's macbox next in a terminal", any(l.startswith("mac2|") and l.split("|")[3] == "next" for l in open(LOG).read().splitlines()))
w.ask_stop = lambda: "all"
w.acts["stop"].trigger()
t = wait(lambda: w.state == "off", 15)
ok(
    f"Stop runs mac2's macbox down ({t} s)",
    t is not None and any(l.startswith("mac2|") and l.split("|")[3] == "down" for l in open(LOG).read().splitlines()),
    w.state,
)
# the sound patch: per VM, in that VM's own copy only (a real pristine clone of macbox as the source)
subprocess.run(["git", "clone", "-q", os.path.expanduser("~/macbox"), R + "/realsrc"], check=True)
os.environ["MACBOX_DIR"] = R + "/realsrc"
d = m.NewVmDialog(w, w.vms)
d.os.setCurrentText(m.MACOS_TYPE)
d.name.setText("mac4")
d.refresh()
ok(
    "with a macbox the patch applies to, the check box is enabled, unticked, and says it goes into this VM's own copy",
    d.mb_sound.isEnabled()
    and not d.mb_sound.isChecked()
    and "Sound for this VM" in d.mb_sound.text()
    and "own copy of macbox" in d.sound_note.text(),
    (d.mb_sound.text(), d.sound_note.text()),
)
d.grab().save(SP + "/ui-newvm-macbox-sound.png")
fake_dialog("mac4", "tahoe", 4, 8, 64, "1920x1080", False, sound=False)
w.new_vm()
pump(0.3)
fake_dialog("mac5", "tahoe", 4, 8, 64, "1920x1080", False, sound=True)
w.new_vm()
pump(0.3)
fake_dialog("mac6", "tahoe", 4, 8, 64, "1920x1080", False, sound=True)
w.new_vm()
pump(0.3)
rp = lambda n: open(R + f"/inst/{n}/repo/macbox").read()
au = lambda n: macboxvm.parse(R + f"/conf/{n}.env").get("MACBOX_AUDIO")
ok("sound unticked: that VM's copy has no patch and its sound is off", "virtio-sound" not in rp("mac4") and au("mac4") == "off")
ok(
    "sound ticked: only that VM's copy has the patch, and its sound is on",
    "virtio-sound" in rp("mac5")
    and au("mac5") == "on"
    and "virtio-sound" in rp("mac6")
    and au("mac6") == "on"
    and rp("mac5").count("virtio-sound-pci") == 1,
)
ok(
    "nothing else was touched: the source checkout, mac2's and mac3's copies and the first install",
    src_status(R + "/realsrc") == "" and src_status(R + "/inst/mac2/repo") == "" and src_status(R + "/inst/mac3/repo") == "" and sha(DEF) == def_hash,
)
# the Sound dialog works on one VM at a time
sd = m.SoundPatchDialog(w)
Qt = QtCore.Qt
names = {sd.table.item(r, 0).text().split()[0]: r for r in range(sd.table.rowCount())}
ok(
    "the Sound dialog lists every macOS VM with its own macbox copy and patch state",
    {"mac", "mac2", "mac4", "mac5", "mac6"} <= set(names)
    and sd.table.item(names["mac5"], 2).text() == "installed"
    and sd.table.item(names["mac4"], 2).text() == "not installed"
    and sd.table.item(names["mac4"], 3).text() == R + "/inst/mac4/repo",
    [sd.table.item(r, 2).text() for r in range(sd.table.rowCount())],
)
QtWidgets.QMessageBox.question = staticmethod(lambda *a, **k: QtWidgets.QMessageBox.Yes)
sd.table.item(names["mac4"], 1).setCheckState(Qt.Checked)
ok(
    "turning sound on for mac4 patches mac4's copy only",
    "virtio-sound" in rp("mac4") and au("mac4") == "on" and "virtio-sound" not in open(R + "/inst/mac2/repo/macbox").read() and au("mac2") == "off",
)
names = {sd.table.item(r, 0).text().split()[0]: r for r in range(sd.table.rowCount())}
sd.table.item(names["mac4"], 1).setCheckState(Qt.Unchecked)
names = {sd.table.item(r, 0).text().split()[0]: r for r in range(sd.table.rowCount())}
ok(
    "turning it off leaves the patch, and Remove is then offered for that VM",
    au("mac4") == "off" and "virtio-sound" in rp("mac4") and (sd.table.selectRow(names["mac4"]), sd.remove_b.isEnabled())[1],
)
sd.remove_b.click()
ok(
    "Remove takes the patch out of that VM's copy only",
    "virtio-sound" not in rp("mac4") and "virtio-sound" in rp("mac5") and src_status(R + "/inst/mac4/repo") == "",
)
os.environ["MACBOX_DIR"] = SRC
# restart: every install is found again
w.deselect()
w2 = m.Panel()
w2.show()
pump(1.2)
ok(
    "a new window lists all the macOS VMs",
    {"mac", "mac2", "mac3", "mac4", "mac5", "mac6"} <= set(w2.vms) and all(w2.vms[n]["macbox"] for n in ("mac", "mac2", "mac3")),
    sorted(w2.vms),
)
w2.close()
w2.thread.alive = False
w2.thread.wait(3000)
# removal
msgs.clear()
w.remove_named("mac")
ok("the first install cannot be removed from here", msgs and "first macbox VM" in msgs[-1] and "mac" in w.vms and sha(DEF) == def_hash, msgs)
w.ask_remove = lambda n, f: "list"
w.remove_named("mac3")
pump(0.3)
ok(
    "remove from the list: config and ssh alias go, its files stay",
    not os.path.exists(R + "/conf/mac3.env")
    and "macbox-mac3" not in open(SSHC).read()
    and os.path.isdir(I3 + "/repo")
    and os.path.isdir(I3 + "/home")
    and not w.vms.get("mac3", {}).get("macbox")
    and "Host macbox-mac2" in open(SSHC).read(),
)
asked = []
w.ask_remove = lambda n, f: asked.append(f) or "wipe"
w.remove_named("mac2")
pump(0.3)
ok(
    "remove and delete: config, alias, its copy of macbox, its home with the VM, and its image all go",
    asked == [I2]
    and not os.path.exists(R + "/conf/mac2.env")
    and not os.path.exists(I2)
    and "Host macbox-mac2" not in open(SSHC).read()
    and "mac2" not in w.vms
    and dropped == ["macbox-mac2:run"],
    (asked, dropped, list(w.vms)),
)
ok(
    "the first install, its checkout and the user's ssh hosts are untouched",
    sha(DEF) == def_hash
    and src_status(SRC) == ""
    and "Host otherhost" in open(SSHC).read()
    and "Host macbox\n" in open(SSHC).read()
    and os.path.isdir(vmdir(HOMEDIR, "mac")),
)
for n in ("mac2", "mac3"):
    pf = vmdir(R + f"/inst/{n}/home", n) + "/pid"
    if os.path.exists(pf):
        try:
            os.kill(int(open(pf).read()), 9)
        except (OSError, ValueError):
            pass
w.thread.alive = False
w.thread.wait(3000)
shutil.rmtree(R, ignore_errors=True)
bad = [k for k, v in res.items() if isinstance(v, str) and v.startswith("FAIL")]
print(json.dumps(res, indent=1))
print("FAILED:", bad or "none")
