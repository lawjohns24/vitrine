"""The sidebar and the main area: lights, setup and notes, screen, select-or-create message; and that switching views never stops a running VM. Real QEMU. Usage: ui_sidebar.py SCRATCHDIR"""

import sys, os, time, json, shutil, subprocess

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import vitrine as m
from vitrine import config, macboxvm, qemuvm
from PySide6 import QtWidgets

SP = sys.argv[1]
res = {}
R = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "vtsb")
shutil.rmtree(R, ignore_errors=True)
for d in ("conf", "home", "vms", "fakehome"):
    os.makedirs(f"{R}/{d}")
DEF = R + "/conf/macbox.env"
HOMEDIR = R + "/home"
open(DEF, "w").write(f"MACBOX_HOME={HOMEDIR}\nMACBOX_VM=mac\nMACBOX_CPUS=6\nMACBOX_MEMORY=10G\nMACBOX_DISK_SIZE=120G\nMACBOX_AUDIO=off\n")
os.makedirs(f"{HOMEDIR}/home/.local/share/reims-ctl/vms/mac")
open(f"{HOMEDIR}/home/.local/share/reims-ctl/vms/mac/vm.toml", "w").write("[vm]\n")
open(R + "/conf/mac2.env", "w").write(
    f"# vitrine: macos=tahoe repo={R}/inst/mac2/repo root={R}/inst/mac2\nMACBOX_HOME={R}/inst/mac2/home\nMACBOX_VM=mac2\nMACBOX_SSH_PORT=2227\nMACBOX_SCREEN_PORT=6082\n"
)
config.ENV_PATH = DEF
config.CFG_PATH = R + "/vitrine.json"
config.HOME = R + "/fakehome"
macboxvm.HOME = R + "/fakehome"
pids = {}


def start_qemu(n, paused=False):
    sock, pf = f"{R}/{n}.qmp", f"{R}/{n}.pid"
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
            pf,
        ],
        check=True,
    )
    time.sleep(0.8)
    pids[n] = int(open(pf).read())
    if paused:
        m.Qmp(sock).call("stop")
    return sock


alive = lambda n: os.path.exists(f"/proc/{pids[n]}")
cfgv = {
    "a": {"qmp": start_qemu("a"), "frame_dir": R, "start": "true"},
    "b": {"qmp": start_qemu("b"), "frame_dir": R, "start": "true"},
    "c": {"qmp": start_qemu("c", paused=True), "frame_dir": R, "start": "true"},
    "d": {"qmp": R + "/d.qmp", "frame_dir": R, "start": "true"},
}
json.dump({"ui": {}, "vms": cfgv}, open(config.CFG_PATH, "w"))
made = qemuvm.create(
    {
        "name": "made",
        "folder": R + "/vms",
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
        **{k: v for k, v in qemuvm.PRESETS["Linux"].items() if k in ("disk", "net")},
    }
)
c = json.load(open(config.CFG_PATH))
c["vms"]["made"] = made[1]
json.dump(c, open(config.CFG_PATH, "w"))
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


w = m.Panel()
w.resize(1250, 760)
w.show()
sb = w.sidebar
wait(lambda: sb.state_of("b") == "running" and sb.state_of("c") == "paused", 12)
pump(0.3)
ok(
    "startup: nothing selected, the select-or-create message shows",
    w.main_stack.currentIndex() == 1 and w.vm is None and "Select a virtual machine" in w.message.title.text(),
    (w.main_stack.currentIndex(), w.message.title.text()),
)
ok("the sidebar lists every VM", sorted(sb.names()) == sorted(["a", "b", "c", "d", "mac", "mac2", "made"]), sb.names())
col = lambda n: m.light_color(sb.state_of(n)).name()
ok(
    "lights: green running, red suspended, grey off",
    col("a") == "#4cc38a" and col("b") == "#4cc38a" and col("c") == "#e5534b" and col("d") == "#6d6e75" and col("mac") == "#6d6e75",
    {n: (sb.state_of(n), col(n)) for n in sb.names()},
)
ok("a macOS VM that is not installed yet shows as setup pending (grey ring)", sb.state_of("mac2") == "pending" and col("mac2") == "#6d6e75")
w.grab().save(SP + "/ui-sidebar-message.png")
# no empty state: with no VMs at all
msgw = m.MessagePage(w)
msgw.update_for(False)
ok("with no VMs the message says to create one", "No virtual machines yet" in msgw.title.text())
# click: setup and notes
sb.selected.emit("a")
pump(0.5)
ok(
    "clicking a VM shows its setup and notes (not its screen)",
    w.main_stack.currentIndex() == 2 and w.vm["name"] == "a" and w.detail.title.text() == "a",
    w.main_stack.currentIndex(),
)
texts = " ".join(l.text() for l in w.detail.findChildren(QtWidgets.QLabel))
ok("the setup page lists its QMP socket and start command", cfgv["a"]["qmp"] in texts and "Start command" in texts, texts[:200])
ok("the state line says Running with a green light", "Running" in w.detail.state.text() and "#4cc38a" in w.detail.state.text(), w.detail.state.text())
ok(
    "buttons follow the state: Start off, Stop and Force stop on",
    not w.detail.b_start.isEnabled() and w.detail.b_stop.isEnabled() and w.detail.b_kill.isEnabled() and w.detail.b_screen.isEnabled(),
)
w.grab().save(SP + "/ui-sidebar-detail.png")
# notes, per VM, saved
w.detail.notes.setPlainText("windows test box\nadmin password is in the vault")
pump(1.0)
ok(
    "notes are saved with the VM",
    json.load(open(config.CFG_PATH))["notes"].get("a") == "windows test box\nadmin password is in the vault",
    json.load(open(config.CFG_PATH)).get("notes"),
)
sb.selected.emit("b")
pump(0.3)
ok("another VM has its own (empty) notes", w.detail.notes.toPlainText() == "" and w.detail.title.text() == "b")
sb.selected.emit("a")
pump(0.3)
ok("back to the first VM, its notes are there", "admin password" in w.detail.notes.toPlainText())


# switching must never stop anything: go through every view and state
def all_alive():
    return alive("a") and alive("b") and alive("c")


sb.activated.emit("b")
t = wait(lambda: w.main_stack.currentIndex() == 0 and w.view.img is not None, 8)
ok(
    f"double-click opens the screen of the running VM ({t} s)",
    t is not None and w.vm["name"] == "b",
    (w.main_stack.currentIndex(), w.vm and w.vm["name"]),
)
w.grab().save(SP + "/ui-sidebar-screen.png")
ok("switching to a screen stopped nothing", all_alive() and sb.state_of("a") == "running")
sb.activated.emit("a")
wait(lambda: w.view.img is not None and w.vm["name"] == "a", 8)
pump(0.4)
ok("switching VM on the screen stopped nothing", all_alive())
sb.selected.emit("a")
pump(0.3)
ok("clicking the VM you are watching goes back to its setup", w.main_stack.currentIndex() == 2)
sb.selected.emit("c")
pump(0.5)
ok(
    "a suspended VM shows Suspended with a red light and can be stopped",
    "Suspended" in w.detail.state.text() and "#e5534b" in w.detail.state.text() and w.detail.b_stop.isEnabled() and not w.detail.b_start.isEnabled(),
    w.detail.state.text(),
)
w.show_screen()
pump(0.3)
w.show_detail()
pump(0.2)
w.deselect()
pump(0.4)
ok("deselecting shows the message again", w.main_stack.currentIndex() == 1 and w.vm is None)
ok(
    "deselecting stopped nothing, and the lights still show it",
    all_alive() and wait(lambda: sb.state_of("a") == "running" and sb.state_of("c") == "paused", 8) is not None,
)
for mode in ("rail", "hidden", "full", "rail", "full"):
    w.set_sidebar(mode)
    pump(0.3)
ok("collapsing, hiding and showing the sidebar stopped nothing", all_alive())
w.set_sidebar("rail")
pump(0.3)
ok("rail: a narrow strip of lights", sb.rail and sb.width() <= 62 and sb.isVisible() and not sb.title.isVisible(), sb.width())
w.grab().save(SP + "/ui-sidebar-rail.png")
w.set_sidebar("hidden")
pump(0.3)
ok("hidden: the sidebar is gone, the View menu says so", not sb.isVisible() and not w.act_sb_show.isChecked())
w.set_sidebar("full")
pump(0.3)
ok(
    "shown again: full width, names visible",
    sb.isVisible() and not sb.rail and sb.width() >= 200 and sb.title.isVisible() and w.act_sb_show.isChecked() and not w.act_sb_rail.isChecked(),
)
ok("the choice is remembered", json.load(open(config.CFG_PATH))["ui"].get("sidebar") == "full")
sb.activated.emit("a")
wait(lambda: w.main_stack.currentIndex() == 0, 5)
w.showFullScreen()
pump(0.5)
ok("full screen hides the sidebar and nothing else", not sb.isVisible() and all_alive())
w.showNormal()
pump(0.5)
ok("leaving full screen brings it back", sb.isVisible())
# pending macOS VM
sb.selected.emit("mac2")
pump(0.3)
ok(
    "a macOS VM not installed yet: Install is offered, the screen is not",
    w.detail.b_install.isVisible() and not w.detail.b_screen.isEnabled() and "Setup pending" in w.detail.state.text(),
    w.detail.state.text(),
)
# describe: a VM made by Vitrine and a macbox VM
sb.selected.emit("made")
pump(0.3)
t2 = " ".join(l.text() for l in w.detail.findChildren(QtWidgets.QLabel))
ok("a Vitrine-made VM shows its hardware", "256 MB" in t2 and "BIOS (SeaBIOS)" in t2 and "Installer ISO" in t2 and "run.sh" in t2, t2[:300])
sb.selected.emit("mac")
pump(0.3)
t3 = " ".join(l.text() for l in w.detail.findChildren(QtWidgets.QLabel))
ok("a macbox VM shows its install: CPUs, memory, disk, sound, config file", "10G" in t3 and "120G" in t3 and "Sound" in t3 and DEF in t3, t3[:300])
# the window can close: nothing stops
sb.selected.emit("a")
w.close()
pump(0.5)
ok("closing the Vitrine window stopped no VM", all_alive())
w2 = m.Panel()
w2.resize(1100, 700)
w2.show()
pump(1.0)
ok(
    "a new window remembers the sidebar and starts with nothing selected",
    w2.sidebar_mode == "full" and w2.main_stack.currentIndex() == 1 and all_alive(),
)
w2.act_reopen.trigger()
w2.select_vm("a", "detail")
w2.close()
w2.thread.alive = False
w2.thread.wait(3000)
w3 = m.Panel()
w3.show()
pump(1.0)
ok(
    "with 'reopen the last VM' on, it opens that VM's setup",
    w3.vm is not None and w3.vm["name"] == "a" and w3.main_stack.currentIndex() == 2 and "admin password" in w3.detail.notes.toPlainText(),
)
w3.close()
w3.thread.alive = False
w3.thread.wait(3000)
w.thread.alive = False
w.thread.wait(3000)
for n in pids:
    try:
        os.kill(pids[n], 9)
    except OSError:
        pass
shutil.rmtree(R, ignore_errors=True)
bad = [k for k, v in res.items() if isinstance(v, str) and v.startswith("FAIL")]
print(json.dumps(res, indent=1))
print("FAILED:", bad or "none")
