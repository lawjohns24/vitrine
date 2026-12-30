"""Setup features, offscreen: welcome page, auto-attach, Add VM (any QEMU), setup prompt, GitHub links. Usage: ui_setup.py SCRATCHDIR"""

import sys, os, time, json, shutil, subprocess

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import vitrine as m
from vitrine import config, macboxvm
from PySide6 import QtCore, QtGui, QtWidgets

SP = sys.argv[1]
res = {}
FAKE = SP + "/fake-macbox-home"
shutil.rmtree(FAKE, ignore_errors=True)
open(SP + "/env-setup", "w").write(f"MACBOX_HOME={FAKE}\n")
config.ENV_PATH = SP + "/env-setup-missing"
macboxvm.HOME = SP + "/nohome"  # no macbox at all, at first
config.CFG_PATH = SP + "/setup-config.json"
if os.path.exists(config.CFG_PATH):
    os.remove(config.CFG_PATH)
urls = []
QtGui.QDesktopServices.openUrl = staticmethod(lambda u: urls.append(u.toString()) or True)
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


w = m.Panel()
w.resize(1100, 700)
w.show()
pump(1)
# no VM: welcome page
ok(
    "no VM: the sidebar is empty and the main view says to create one",
    w.main_stack.currentIndex() == 1
    and w.sidebar.names() == []
    and "No virtual machines yet" in w.message.title.text()
    and w.vm_btn.text() == "No VM",
)
ok(
    "no VM: start/stop/screenshot/keys disabled",
    not any(a.isEnabled() for a in w.acts.values()) and not w.act_shot.isEnabled() and not w.keys_menu.isEnabled(),
)
w.grab().save(SP + "/ui-sidebar-empty.png")
btns = [b.text() for b in w.message.findChildren(QtWidgets.QPushButton)]
ok("the message offers New, Add existing, Scan", btns == ["New VM...", "Add existing...", "Scan for VMs..."], btns)
ok(
    "the sidebar offers the same three",
    [b.text().strip("+ ").strip() for b in (w.sidebar.b_new, w.sidebar.b_add, w.sidebar.b_scan)]
    == ["New VM...", "Add existing...", "Scan for VMs..."],
)
help_menu = w.menuBar().actions()[-1].menu()
find = lambda text: [a for a in help_menu.actions() if a.text().startswith(text)][0]
find("macbox on GitHub").trigger()
ok("Help > macbox on GitHub", urls[-1] == "https://github.com/0xdaniell/macbox")
find("QEMU QMP").trigger()
ok("Help > QMP documentation", "qmp-intro" in urls[-1])
find("Open the Vitrine source").trigger()
ok("Help > source folder", urls[-1].startswith("file://") and urls[-1].endswith("/apps/vitrine"), urls[-1])
# a macbox VM appears (setup finished): attached by itself
config.ENV_PATH = SP + "/env-setup"
w._attach_tick()
pump(0.5)
ok(
    "macbox gets configured: its VM shows up as setup pending",
    "mac" in w.vms and w.sidebar.names() == ["mac"] and w.sidebar.state_of("mac") == "pending",
    (w.sidebar.names(), w.sidebar.state_of("mac")),
)
os.makedirs(FAKE + "/home/.local/share/reims-ctl/vms/fakevm")
w._attach_tick()
pump(0.5)
ok(
    "a new VM in macbox's folder appears in the sidebar by itself",
    "fakevm" in w.vms
    and w.main_stack.currentIndex() == 1
    and w.sidebar.names() == ["fakevm", "mac"]
    and "Attached: fakevm" in w.statusBar().currentMessage(),
    (w.main_stack.currentIndex(), w.sidebar.names(), w.statusBar().currentMessage()),
)
w.sidebar.selected.emit("fakevm")
pump(0.3)
ok("clicking it shows its setup", w.vm and w.vm["name"] == "fakevm" and w.main_stack.currentIndex() == 2)
w.sidebar.activated.emit("fakevm")
pump(0.3)
ok("double-clicking it shows its screen", w.main_stack.currentIndex() == 0)
ok("macbox-only entries enabled once a VM is open", w.acts["start"].isEnabled() or w.state == "off")
# a throwaway QEMU, added through the dialog
sock = SP + "/setup-vm.qmp"
pid = SP + "/setup-vm.pid"
try:
    os.kill(int(open(pid).read()), 9)
    time.sleep(0.5)  # a QEMU left by an earlier, crashed run
except (OSError, ValueError):
    pass
if os.path.exists(sock):
    os.remove(sock)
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
        f"unix:{sock},server=on,wait=off",
        "-daemonize",
        "-pidfile",
        pid,
    ],
    check=True,
)
time.sleep(1.5)
d = m.AddVmDialog(w, w.vms)
d.name.setText("plainqemu")
d.qmp.setText(sock)
d.frames.setText(SP)
ok("dialog shows the QEMU flag for the socket", d.flags.text() == f"-qmp unix:{sock},server=on,wait=off", d.flags.text())
d.test()
res["test connection (good)"] = d.report.text()
ok(
    "test connection: QMP and screen capture",
    "QMP answers" in d.report.text() and "Screen capture works: 720x400" in d.report.text(),
    d.report.text(),
)
ok("test cleaned up its capture file", not os.path.exists(SP + "/vitrine-test.ppm"))
d.qmp.setText(SP + "/nothing.qmp")
d.test()
ok("test connection: dead socket is explained", "Nothing is listening" in d.report.text(), d.report.text())
d.qmp.setText(sock)
for bad, why in (("bad name!", "letters"), ("fakevm", "already a VM"), ("", "letters")):
    d.name.setText(bad)
    d.accept_checked()
    ok(f"name '{bad}' refused", why in d.report.text(), d.report.text())
d.name.setText("plainqemu")
d.accept_checked()
ok("good name accepted", d.result() == QtWidgets.QDialog.Accepted)
d.grab().save(SP + "/ui-addvm.png")


def fake_exec(self):
    self.name.setText("plainqemu")
    self.qmp.setText(sock)
    self.frames.setText(SP)
    self.start.setText("true")
    self.ssh.setText("")
    return QtWidgets.QDialog.Accepted


m.AddVmDialog.exec = fake_exec
w.add_vm()
t0 = time.time()
while time.time() - t0 < 8 and not (w.state == "running" and w.view.img is not None):
    pump(0.3)
saved = json.load(open(config.CFG_PATH))["vms"]
ok("Add VM writes config.json", saved.get("plainqemu") == {"qmp": sock, "frame_dir": SP, "start": "true"}, saved)
ok("the new VM is selected and live", w.vm["name"] == "plainqemu" and w.state == "running" and w.view.img is not None, (w.state, w.view.img))
ok("it is in the Switch VM menu", "plainqemu" in [a.data() for a in w.vm_group.actions()] and "fakevm" in [a.data() for a in w.vm_group.actions()])
ok("Remove is offered for a config VM", w.rm_act.isEnabled())
w.ask_remove = lambda n, f: "list"
w.select_vm("plainqemu")
w.remove_vm()
pump(0.5)
w.select_vm("fakevm")
ok(
    "Remove takes it out of config.json and the list",
    "plainqemu" not in json.load(open(config.CFG_PATH))["vms"] and "plainqemu" not in w.vms and "fakevm" in w.vms,
)
w.select_vm("fakevm")
ok("Remove is disabled for a macbox VM", not w.rm_act.isEnabled())
# setup prompt
sd = m.SetupDialog(w)
p0 = sd.prompt.toPlainText()
ok(
    "prompt: macbox URL, AGENTS.md, asks before host changes",
    "https://github.com/0xdaniell/macbox" in p0
    and "AGENTS.md" in p0
    and "ask me before changing the host" in p0.lower()
    and "Do not add anything beyond what the documentation describes" in p0,
)
ok("prompt without the sound option never mentions it", "sound patch" not in p0 and "macbox-audio.patch" not in p0)
sd.sound.setChecked(True)
p1 = sd.prompt.toPlainText()
ok(
    "prompt with the sound option: patch path, marked NOT supported, nothing else",
    "macbox-audio.patch" in p1
    and "NOT supported by the macbox project" in p1
    and "Offer nothing else beyond the documentation" in p1
    and os.path.exists(macboxvm.AUDIO_PATCH),
)
sd.sound.setChecked(False)
ok("sound option toggles back", sd.prompt.toPlainText() == p0)
sd.findChildren(QtWidgets.QPushButton)[0].click()
ok("Copy prompt", QtWidgets.QApplication.clipboard().text() == p0)
sd.grab().save(SP + "/ui-setup.png")
launched = []
QtCore.QProcess.startDetached = staticmethod(lambda prog, args=[]: launched.append([prog, *args]) or True)
sd.run_agent()
f = os.path.expanduser("~/.cache/vitrine/setup-prompt.txt")
ok(
    "Run with Claude Code: opens a terminal with claude and the prompt file",
    launched and "claude" in launched[0][-1] and f in launched[0][-1] and open(f).read() == p0,
    launched,
)
ok("terminal_argv picks a terminal", (m.terminal_argv("true") or [""])[0] in ("gnome-terminal", "x-terminal-emulator", "xterm"))
# the optional sound patch (the per-VM behaviour is covered by ui_macbox.py): here the dialog itself, and no macbox at all
snd = SP + "/snd"
shutil.rmtree(snd, ignore_errors=True)
os.makedirs(snd)
open(snd + "/macbox.env", "w").write(f"MACBOX_HOME={snd}/home\nMACBOX_VM=mac\nMACBOX_AUDIO=off\n")
config.ENV_PATH = snd + "/macbox.env"
config.HOME = SP + "/nohome"
macboxvm.HOME = SP + "/nohome"
os.environ["MACBOX_DIR"] = ""
_w = shutil.which
shutil.which = lambda x, *a, **k: None if x == "macbox" else _w(x, *a, **k)
warned = []
QtWidgets.QMessageBox.warning = staticmethod(lambda *a, **k: warned.append(a[2]) or 0)
sp = m.SoundPatchDialog(w)
Qt = QtCore.Qt
ok(
    "sound dialog: one row per macOS VM, off, with 'no macbox found' when there is none",
    sp.table.rowCount() == 1 and sp.table.item(0, 1).checkState() == Qt.Unchecked and sp.table.item(0, 2).text() == "no macbox found",
    [sp.table.item(0, c).text() for c in range(4)],
)
txt = " ".join(l.text() for l in sp.findChildren(QtWidgets.QLabel))
ok(
    "sound dialog: says it is not part of macbox, not supported, and per VM",
    "NOT part of the original macbox project" in txt and "does not support it" in txt and "per-VM" in txt,
    txt[:200],
)
sp.table.item(0, 1).setCheckState(Qt.Checked)
ok(
    "sound dialog: without a macbox it cannot be turned on, and says so",
    warned
    and "cannot be installed" in warned[-1]
    and sp.table.item(0, 1).checkState() == Qt.Unchecked
    and "MACBOX_AUDIO=on" not in open(snd + "/macbox.env").read(),
    warned,
)
shutil.which = _w
ok(
    "the real ~/macbox checkout was not touched by the test",
    subprocess.run(["git", "-C", os.path.expanduser("~/macbox"), "diff", "--stat"], capture_output=True, text=True).stdout.count("macbox |") == 1,
)
for p in (pid,):
    try:
        os.kill(int(open(p).read()), 15)
    except OSError:
        pass
w.thread.alive = False
w.thread.wait(3000)
bad = [k for k, v in res.items() if isinstance(v, str) and v.startswith("FAIL")]
print(json.dumps(res, indent=1))
print("FAILED:", bad or "none")
