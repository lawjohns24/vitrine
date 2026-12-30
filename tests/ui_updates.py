"""Updates, offscreen, with a real git remote: check, Update, the weekly check, auto-update, and the alert while a VM is running.
Updating must never stop or close a VM. Usage: ui_updates.py SCRATCHDIR"""

import sys, os, time, json, shutil, subprocess

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
import vitrine as m
from vitrine import config, macboxvm, updates, __version__
from PySide6 import QtWidgets

SP = sys.argv[1]
res = {}
W = SP + "/upd"
shutil.rmtree(W, ignore_errors=True)
os.makedirs(W)


def git(d, *a):
    return subprocess.run(["git", "-C", d, *a], capture_output=True, text=True, check=True).stdout.strip()


def commit(d, files, msg):
    for n, t in files.items():
        open(os.path.join(d, n), "w").write(t)
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", msg)
    git(d, "push", "-q", "origin", "HEAD")


subprocess.run(["git", "init", "-q", "--bare", "-b", "main", W + "/origin.git"], check=True)
subprocess.run(["git", "clone", "-q", W + "/origin.git", W + "/seed"], check=True, capture_output=True)
commit(W + "/seed", {"app.txt": "v1\n", "requirements.txt": "PySide6-Essentials\n"}, "first")
subprocess.run(["git", "clone", "-q", W + "/origin.git", W + "/inst"], check=True)
INST = W + "/inst"
config.REPO_DIR = INST
config.CFG_PATH = W + "/config.json"
config.ENV_PATH = W + "/none.env"
config.HOME = W + "/home"
macboxvm.HOME = W + "/home"
import tempfile

RUN = tempfile.mkdtemp(prefix="vtupd")  # short path: unix sockets are limited to 107 bytes
json.dump(
    {
        "ui": {"startup_list": False, "update_last": 0, "update_check": False},
        "vms": {"dev": {"qmp": RUN + "/dev.qmp", "frame_dir": RUN, "start": "true"}},
    },
    open(config.CFG_PATH, "w"),
)
app = QtWidgets.QApplication([])
m.style(app, "dark")
m.Panel.ask_quit = lambda self, names: "yes"
touched = []
for name in ("stop_vm", "kill_vm", "graceful_shutdown", "start_vm", "reset_vm", "toggle_pause", "shutdown_vms"):  # an update must not reach a VM
    setattr(m.Panel, name, lambda self, *a, _n=name: touched.append(_n))
alerts = []  # what the user would be shown; nothing blocks
QB = QtWidgets.QMessageBox
QB.open = lambda self, *a: alerts.append(("open", self.text(), self.informativeText()))
answer = {"v": QB.Yes, "check": False}


def fake_exec(self):
    alerts.append(("exec", self.text(), self.informativeText()))
    self.checkBox().setChecked(answer["check"])
    return answer["v"]


QB.exec = fake_exec
w = m.Panel()
w.resize(1100, 700)
w.show()


def pump(t):
    end = time.time() + t
    while time.time() < end:
        app.processEvents()
        time.sleep(0.03)


def settle():
    t0 = time.time()
    while time.time() - t0 < 60:
        app.processEvents()
        if w.upd_worker is None or not w.upd_worker.isRunning():
            break
        time.sleep(0.03)
    pump(0.2)


def ok(name, cond, extra=""):
    res[name] = bool(cond) or f"FAIL {extra}"


def cfg():
    return json.load(open(config.CFG_PATH))["ui"]


def head():
    return git(INST, "rev-parse", "HEAD")


pump(1)

# 1. the page and the first check
w.open_settings("Updates")
ok("Updates page is in Settings", w.nav.currentItem().text() == "Updates")
ok(
    "shows version and source",
    w.upd_version.text().count("(") == 1 and "origin.git" in w.upd_source.text(),
    (w.upd_version.text(), w.upd_source.text()),
)
ok(
    "auto-install is off by default, weekly check follows the config",
    not w.upd_auto.isChecked() and not w.upd_check.isChecked() and not w.upd_auto.isEnabled(),
)
w.check_b.click()
settle()
ok("up to date", "up to date" in w.upd_status.text() and w.upd_info is None, w.upd_status.text())
ok("a finished check is remembered", cfg()["update_last"] > time.time() - 30)
ok(
    "Update with nothing new changes nothing",
    (w.update_b.click(), settle(), head() == git(INST, "rev-parse", "origin/main") and "up to date" in w.upd_status.text())[-1],
)

# 2. something new on the remote, with no VM running
before = head()
commit(W + "/seed", {"app.txt": "v2\n"}, "second change")
commit(W + "/seed", {"new.txt": "n\n"}, "third change")
w.check_b.click()
settle()
ok(
    "check finds it and lists the changes",
    w.upd_info and w.upd_info["behind"] == 2 and "third change" in w.upd_status.text() and "second change" in w.upd_status.text(),
    w.upd_status.text(),
)
ok("Check does not install", head() == before)
ok("Help menu says an update is available", w.act_update.text().startswith("Update available (2)"), w.act_update.text())
w.update_b.click()
settle()
ok(
    "Update installs it (fast-forward)",
    head() == git(W + "/seed", "rev-parse", "HEAD") and open(INST + "/app.txt").read() == "v2\n" and os.path.exists(INST + "/new.txt"),
)
ok("says to restart", "Restart Vitrine" in w.upd_status.text(), w.upd_status.text())
ok("no alert with no VM running", alerts == [], alerts)

# 3. the weekly check
runs = []
orig = m.Panel.run_update
m.Panel.run_update = lambda self, mode, manual=False, then_apply=False: runs.append((mode, manual))
w.ui["update_check"] = True
w.ui["update_last"] = time.time() - 86400
w.update_tick()
ok("not due after one day", runs == [], runs)
w.ui["update_last"] = time.time() - 8 * 86400
w.update_tick()
ok("due after eight days", runs == [("check", False)], runs)
w.ui["update_check"] = False
runs.clear()
w.update_tick()
ok("not run when switched off", runs == [])
w.ui["update_check"] = True
m.Panel.run_update = orig

# 4. a VM is running
subprocess.run(
    [
        "qemu-system-x86_64",
        "-machine",
        "q35",
        "-m",
        "64",
        "-display",
        "none",
        "-qmp",
        f"unix:{RUN}/dev.qmp,server=on,wait=off",
        "-daemonize",
        "-pidfile",
        RUN + "/dev.pid",
    ],
    check=True,
)
QPID = int(open(RUN + "/dev.pid").read())


def alive():
    return os.path.exists(f"/proc/{QPID}")


def qstatus():
    from vitrine.qmp import Qmp

    return Qmp(RUN + "/dev.qmp").call("query-status")["return"]["status"]


t0 = time.time()
while w.sidebar.state_of("dev") != "running" and time.time() - t0 < 15:
    pump(0.2)
ok("a real VM is running and the sidebar knows", w.sidebar.state_of("dev") == "running" and w.active_vms() == ["dev"], w.sidebar.state_of("dev"))
commit(W + "/seed", {"app.txt": "v3\n"}, "fourth change")
before = head()
w.ui["update_auto"] = False
w.run_update("check")
settle()  # what the weekly timer does
ok(
    "found while a VM runs: alert, no install",
    len(alerts) == 1 and alerts[0][0] == "open" and "running: dev" in alerts[0][2] and "does not close or stop" in alerts[0][2] and head() == before,
    alerts,
)
alerts.clear()
w.ui["update_auto"] = True
w.run_update("check")
settle()
settle()
ok(
    "auto-update installs while the VM runs and alerts afterwards",
    head() != before and open(INST + "/app.txt").read() == "v3\n" and len(alerts) == 1 and "updated automatically" in alerts[0][1],
    (alerts, head() == before),
)
ok("the VM was not touched", touched == [] and alive() and qstatus() == "running", touched)

# 5. Update clicked while a VM runs: asks first
alerts.clear()
commit(W + "/seed", {"app.txt": "v4\n"}, "fifth change")
before = head()
answer["v"] = QB.Cancel
w.update_b.click()
settle()
ok(
    "Cancel in the alert changes nothing",
    head() == before and "cancelled" in w.upd_status.text() and alerts and alerts[0][0] == "exec",
    (w.upd_status.text(), alerts),
)
alerts.clear()
answer["v"] = QB.Yes
answer["check"] = True
w.update_b.click()
settle()
ok("Update in the alert installs", head() != before and open(INST + "/app.txt").read() == "v4\n")
ok("'do not alert again' switches the alert off and saves it", w.upd_alert.isChecked() is False and cfg()["update_alert"] is False, cfg())
alerts.clear()
commit(W + "/seed", {"app.txt": "v5\n"}, "sixth change")
w.update_b.click()
settle()
ok("with the alert off, Update just installs while a VM runs", open(INST + "/app.txt").read() == "v5\n" and alerts == [], alerts)
w.run_update("check")
settle()
w.ui["update_auto"] = False
commit(W + "/seed", {"app.txt": "v6\n"}, "seventh change")
w.run_update("check")
settle()
ok("with the alert off, a found update is silent", alerts == [] and w.upd_info is not None, alerts)
ok("still no VM touched: the same QEMU process, still running", touched == [] and alive() and qstatus() == "running", touched)
w.upd_alert.setChecked(True)
ok("the setting can be turned back on", cfg()["update_alert"] is True)

# 6. settings persist
w.upd_check.setChecked(True)
w.upd_auto.setChecked(True)
ok("checkboxes are saved", cfg()["update_check"] and cfg()["update_auto"] and w.upd_auto.isEnabled())
w.upd_check.setChecked(False)
ok("auto-install needs the weekly check", not w.upd_auto.isEnabled() and cfg()["update_check"] is False)

# 7. things that must not be overwritten or must be refused
os.kill(QPID, 9)
t0 = time.time()
while w.sidebar.state_of("dev") != "off" and time.time() - t0 < 15:
    pump(0.2)
w.ui["update_alert"] = True
w.run_update("apply")
settle()
w.upd_info = None
git(INST, "reset", "-q", "--hard", "origin/main")
commit(W + "/seed", {"app.txt": "remote edit\n"}, "remote edit")
open(INST + "/app.txt", "w").write("my local edit\n")
w.update_b.click()
settle()
ok(
    "local edits are never overwritten",
    open(INST + "/app.txt").read() == "my local edit\n" and "Could not update" in w.upd_status.text(),
    w.upd_status.text(),
)
git(INST, "checkout", "-q", "app.txt")
git(INST, "commit", "-q", "--allow-empty", "-m", "local commit")
w.check_b.click()
settle()
ok("a checkout with its own commits is not updated", "own" in w.upd_status.text() and w.upd_info is None, w.upd_status.text())
git(INST, "reset", "-q", "--hard", "origin/main~1")
commit(W + "/seed", {"requirements.txt": "PySide6-Essentials\nvitrine-no-such-package-xyz==1.0\n"}, "needs a package")
os.environ.update(PIP_INDEX_URL="http://127.0.0.1:9/simple", PIP_RETRIES="0", PIP_NO_CACHE_DIR="1")
w.update_b.click()
settle()
ok(
    "a changed requirements.txt is installed, and a failure is reported",
    "did not install" in w.upd_status.text() and "setup.sh" in w.upd_status.text(),
    w.upd_status.text(),
)
for k in ("PIP_INDEX_URL", "PIP_RETRIES", "PIP_NO_CACHE_DIR"):
    os.environ.pop(k)

# 8. the backend alone: no checkout, no remote, unreachable remote, credentials hidden
plain = W + "/plain"
os.makedirs(plain)
config.REPO_DIR = plain
ok(
    "not a checkout",
    updates.check()["state"] == "unsupported"
    and "not a git checkout" in updates.check()["text"]
    and updates.version() == __version__
    and updates.source() is None,
)
lone = W + "/lone"
subprocess.run(["git", "init", "-q", lone], check=True)
config.REPO_DIR = lone
ok("no remote", updates.check()["state"] == "unsupported" and "no git remote" in updates.check()["text"])
git(lone, "remote", "add", "origin", "https://user:secret@127.0.0.1:9/x.git")
ok("the URL is shown without user:password", updates.source() == "https://127.0.0.1:9/x.git", updates.source())
commit_env = dict(os.environ)
git(lone, "commit", "-q", "--allow-empty", "-m", "x")
git(lone, "branch", "-M", "main")
t0 = time.time()
r = updates.check()
ok("an unreachable remote is an error, not a hang", r["state"] == "error" and time.time() - t0 < 30, r)
config.REPO_DIR = INST
shutil.rmtree(RUN, ignore_errors=True)

w.thread.alive = False
w.thread.wait(3000)
bad = [k for k, v in res.items() if v is False or (isinstance(v, str) and v.startswith("FAIL"))]
print(json.dumps(res, indent=1))
print("FAILED:", bad or "none")
