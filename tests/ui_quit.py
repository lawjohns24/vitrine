"""Quitting with VMs running: ask, and honour Yes (keep running) / Cancel / Shut down. Real QEMU. Usage: ui_quit.py SCRATCHDIR"""

import sys, os, time, json, shutil, subprocess

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import vitrine as m
from vitrine import config, macboxvm
from PySide6 import QtCore, QtWidgets

SP = sys.argv[1]
res = {}
R = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "vtq")
for p in os.listdir("/proc"):  # QEMUs left by an earlier crashed run of this test
    try:
        if p.isdigit() and R in open(f"/proc/{p}/cmdline").read():
            os.kill(int(p), 9)
    except OSError:
        pass
time.sleep(0.5)
shutil.rmtree(R, ignore_errors=True)
os.makedirs(R + "/fakehome")
config.CFG_PATH = R + "/vitrine.json"
config.HOME = R + "/fakehome"
config.ENV_PATH = R + "/none.env"
macboxvm.HOME = R + "/fakehome"
app = QtWidgets.QApplication([])
m.style(app, "dark")


def ok(name, cond, extra=""):
    res[name] = "PASS" if cond else f"FAIL {extra}"


def pump(t):
    end = time.time() + t
    while time.time() < end:
        app.processEvents()
        time.sleep(0.03)


pids = {}


def start(n, paused=False):
    sock = f"{R}/{n}.qmp"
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
            f"{R}/{n}.pid",
        ],
        check=True,
    )
    time.sleep(0.8)
    pids[n] = int(open(f"{R}/{n}.pid").read())
    if paused:
        m.Qmp(sock).call("stop")
    return sock


alive = lambda n: os.path.exists(f"/proc/{pids[n]}") and open(f"/proc/{pids[n]}/stat").read().split()[2] != "Z"


def cfg():
    vms = {n: {"qmp": f"{R}/{n}.qmp", "frame_dir": R} for n in "abc"}
    vms["d"] = {"qmp": f"{R}/d.qmp", "frame_dir": R, "stop_all": f"kill $(cat {R}/d.pid)"}  # a VM with its own stop command, as macbox VMs have
    json.dump({"ui": {}, "vms": vms}, open(config.CFG_PATH, "w"))


def press(text, delay=400):
    def go():
        box = app.activeModalWidget()
        if box is not None:
            seen.append([b.text() for b in box.buttons()])
            next(b for b in box.buttons() if b.text() == text).click()

    QtCore.QTimer.singleShot(delay, go)


seen = []
# 1. nothing running: no question
cfg()
w0 = m.Panel()
w0.show()
pump(0.5)
asked = []
orig_ask = m.Panel.ask_quit
m.Panel.ask_quit = lambda self, names: asked.append(names) or "yes"
w0.close()
pump(0.2)
ok("nothing running: quitting does not ask", not asked and not w0.isVisible())
m.Panel.ask_quit = orig_ask
for n in "abd":
    start(n)
start("c", paused=True)
w = m.Panel()
w.resize(900, 600)
w.show()
pump(0.5)
ok("running_vms lists every VM that is up, a suspended one included", w.running_vms() == ["a", "b", "c", "d"], w.running_vms())
# 2. Cancel: Vitrine stays, nothing changes
press("Cancel")
w.close()
pump(0.3)
ok(
    "the question names the VMs and offers Yes, Shut down, Cancel",
    seen and sorted(seen[-1]) == sorted(["Yes, keep running", "Shut down", "Cancel"]),
    seen,
)
ok(
    "Cancel: Vitrine stays open and every VM is still running",
    w.isVisible() and all(alive(n) for n in "abcd") and w.running_vms() == ["a", "b", "c", "d"],
)
# 3. Yes: Vitrine closes, the VMs keep running (c still suspended)
press("Yes, keep running")
w.close()
pump(0.5)
ok(
    "Yes: Vitrine closes and leaves every VM running, the suspended one still suspended",
    not w.isVisible() and all(alive(n) for n in "abcd") and m.Qmp(f"{R}/c.qmp").call("query-status")["return"]["status"] == "paused",
)
# 4. Shut down: asked politely; a VM with a stop command stops; the ones that ignore the power button are reported
m.Panel.SHUTDOWN_WAIT = 4
w = m.Panel()
w.resize(900, 600)
w.show()
pump(0.5)
press("Shut down")
QtCore.QTimer.singleShot(2500, lambda: None)
press_leftover = lambda t: QtCore.QTimer.singleShot(
    5200, lambda: next(b for b in app.activeModalWidget().buttons() if b.text() == t).click() if app.activeModalWidget() else None
)
press_leftover("Cancel")
w.close()
pump(0.5)
ok("Shut down: the VM with its own stop command (macbox style) is stopped, in the way its tooling does it", not alive("d"))
ok("a suspended VM was resumed so it could answer the power button", m.Qmp(f"{R}/c.qmp").call("query-status")["return"]["status"] == "running")
ok("the ones that ignore the power button are listed, and Cancel keeps Vitrine open", w.isVisible() and all(alive(n) for n in "abc"))
w._quit_confirmed = False
press("Shut down")
press_leftover("Quit and leave them running")
w.close()
pump(0.5)
ok("'Quit and leave them running': Vitrine closes, they keep running", not w.isVisible() and all(alive(n) for n in "abc"))
w = m.Panel()
w.resize(900, 600)
w.show()
pump(0.5)
press("Shut down")
press_leftover("Force stop them")
w.close()
pump(0.8)
ok("'Force stop them': Vitrine closes and they are stopped", not w.isVisible() and not any(alive(n) for n in "abc"))
for n in pids:
    try:
        os.kill(pids[n], 9)
    except OSError:
        pass
shutil.rmtree(R, ignore_errors=True)
bad = [k for k, v in res.items() if isinstance(v, str) and v.startswith("FAIL")]
print(json.dumps(res, indent=1))
print("FAILED:", bad or "none")
