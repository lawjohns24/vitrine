"""Menus, quick bar, VM switching, and settings sync, offscreen. Usage: ui_menus.py SCRATCHDIR (writes PNGs there)."""

import sys, os, time, json

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import vitrine as m
from vitrine import config
from PySide6 import QtCore, QtGui, QtWidgets

SP = sys.argv[1]
res = {}
config.CFG_PATH = SP + "/ui-config.json"
import shutil

shutil.copy(config.ENV_PATH, SP + "/env-copy")
config.ENV_PATH = SP + "/env-copy"
env_before = open(config.ENV_PATH).read()
if os.path.exists(config.CFG_PATH):
    os.remove(config.CFG_PATH)
json.dump({"ui": {"startup_list": False}, "vms": {"dev": {"qmp": SP + "/none.qmp", "frame_dir": SP, "start": "true"}}}, open(config.CFG_PATH, "w"))
app = QtWidgets.QApplication([])
m.style(app, "dark")
m.Panel.ask_quit = lambda self, names: "yes"  # these tests close windows with VMs running: never block on the quit question
w = m.Panel()
w.resize(1360, 800)
w.show()
w.open_vm("dev")


def pump(t):
    end = time.time() + t
    while time.time() < end:
        app.processEvents()
        time.sleep(0.03)


def ok(name, cond, extra=""):
    res[name] = bool(cond) or f"FAIL {extra}"


def cfg():
    return json.load(open(config.CFG_PATH))["ui"]


pump(1.5)
mb = w.menuBar()
res["menus"] = [a.text().replace("&", "") for a in mb.actions()]
ok("menus are VM View Input Tools Actions Help", res["menus"] == ["VM", "View", "Input", "Tools", "Actions", "Help"])
res["VM menu"] = [a.text() for a in mb.actions()[0].menu().actions() if a.text()]
res["Tools menu"] = [a.text() for a in mb.actions()[3].menu().actions() if a.text()]
res["Switch VM entries"] = [a.text() for a in w.vm_menu.actions() if a.text()]
ok("quick bar lists both VMs", [a.data() for a in w.vm_group.actions()] == sorted(w.vms) and len(w.vms) >= 2)
res["bar buttons (tooltips)"] = [b.toolTip() for b in w.quick.findChildren(QtWidgets.QToolButton)]
w.vm_menu.aboutToShow.emit()
res["current VM label"] = [a.text() for a in w.vm_group.actions()]
w.grab().save(SP + "/ui-top.png")
w.vm_menu.adjustSize()
w.vm_menu.grab().save(SP + "/ui-vmmenu.png")
mb.actions()[1].menu().adjustSize()
mb.actions()[1].menu().grab().save(SP + "/ui-viewmenu.png")
# switching VMs through the menu
[a for a in w.vm_group.actions() if a.data() == "dev"][0].trigger()
pump(0.5)
ok("menu switch to dev", w.vm["name"] == "dev" and w.vm_btn.text() == "dev" and w.windowTitle().startswith("dev"))
ok("macbox-only entry disabled for dev", not w.act_envtab.isEnabled())
[a for a in w.vm_group.actions() if a.data() == "mac"][0].trigger()
pump(0.5)
ok("menu switch back", w.vm["name"] == "mac" and w.act_envtab.isEnabled())
# menu items and the Settings checkboxes stay in step
view = mb.actions()[1].menu()
st = [a for a in view.actions() if a.text() == "Stats overlay"][0]
st.trigger()
ok("menu -> checkbox", w.show_stats.isChecked() and w.view.show_stats and cfg().get("stats") is True)
w.show_stats.setChecked(False)
ok("checkbox -> menu", not st.isChecked())
sc = [a for a in w.scale_group.actions() if a.data() == "1:1"][0]
sc.trigger()
ok("scaling radio", w.view.scale_mode == "1:1" and w.sc.currentText() == "1:1")
w.sc.setCurrentText("fit")
ok("scaling combo -> radio", [a for a in w.scale_group.actions() if a.data() == "fit"][0].isChecked())
vw = w.view.size()
w.act_settings.trigger()
pump(0.6)
ok("Settings opens as its own window", w.settings.isVisible() and w.settings.isWindow() and w.settings.windowTitle() == "Vitrine Settings")
ok("the view does not resize for Settings", w.view.size() == vw)
res["settings pages"] = [w.nav.item(i).text() for i in range(w.nav.count())]
for name, i in w.pages.items():
    w.open_settings(name)
    pump(0.3)
    w.settings.grab().save(SP + "/ui-settings-" + str(i) + ".png")
    ok(f"page {name} shows", w.stack.currentIndex() == i and w.stack.currentWidget().isVisible())
w.settings.close()
pump(0.3)
ok("Settings closes, view still the same size", not w.settings.isVisible() and w.view.size() == vw)
w.open_settings("Display")
pump(0.3)
w.sc.setCurrentText("stretch")
st2 = [a for a in view.actions() if a.text() == "Smooth scaling"][0]
w.smooth.setChecked(False)
ok("Settings checkbox -> menu", not st2.isChecked())
w.smooth.setChecked(True)
w.sc.setCurrentText("fit")
w.settings.close()
w.open_monitor("Statistics")
pump(1.5)
ok(
    "Monitor opens as its own window on Statistics",
    w.monitor.isVisible() and w.monitor.isWindow() and w.mon_tabs.currentIndex() == 1 and w.view.size() == vw,
)
ok("statistics filled", w.stat_vals["QMP socket"].text() != "" and w.stat_vals["vCPUs"].text() != "")
w.monitor.grab().save(SP + "/ui-monitor.png")
w.open_monitor("Console")
w.mon_in.setText("info status")
w.monitor_run()
pump(0.5)
ok("console runs HMP", "running" in w.mon_out.toPlainText() or "paused" in w.mon_out.toPlainText())
w.show_log()
pump(1.2)
ok("VM > Start/stop log opens the log tab", w.mon_tabs.currentIndex() == 2 and w.log_out.toPlainText() != "")
w.monitor.close()
w.open_settings("VM (macbox)")
ok("macbox page enabled for the macbox VM", w.env_tab.isEnabled() and not w.env_note.isVisible())
w.settings.close()
# the quick bar: an overlay of icons that never resizes the VM screen
from PySide6 import QtTest

q, view = w.quick, w.view
vw = view.size()
Qt = QtCore.Qt
btns = q.findChildren(QtWidgets.QToolButton)
ok("every bar button is icon-only, with an icon", btns and all(b.toolButtonStyle() == Qt.ToolButtonIconOnly and not b.icon().isNull() for b in btns))
ok("every bar button has a tooltip naming it", all(len(b.toolTip()) > 3 for b in btns), [b.toolTip() for b in btns if len(b.toolTip()) <= 3])
ok("the bar floats over the view (a child of it, not part of the layout)", q.parent() is view and w.main_stack.indexOf(view) == 0)
w.set_quick(visible=False)
pump(0.2)
ok("hide: the bar goes, the view keeps its size", not q.isVisible() and view.size() == vw and cfg()["quick_visible"] is False)
w.set_quick(visible=True)
pump(0.2)
ok("show: the bar returns, the view keeps its size", q.isVisible() and view.size() == vw)
ok("pinned: open", q.pinned and q.expanded)
for side in ("left", "right", "bottom", "top"):
    w.dock_quick(side)
    pump(0.3)
    inside = view.rect().contains(q.geometry())
    edge = {"top": q.y() == 8, "bottom": q.y() + q.height() == view.height() - 8, "left": q.x() == 8, "right": q.x() + q.width() == view.width() - 8}[
        side
    ]
    vertical = q.height() > q.width()
    ok(
        f"dock {side}: on that edge, inside the view, saved, view unchanged",
        edge
        and inside
        and vertical == (side in ("left", "right"))
        and cfg()["quick_area"] == side
        and view.size() == vw
        and [a for a in w.pos_group.actions() if a.data() == side][0].isChecked(),
        (q.geometry(), view.size()),
    )
    w.grab().save(SP + f"/ui-bar-{side}.png")
# unpinned: a small visible handle, opens under the pointer
w.dock_quick("top")
w.set_quick(pinned=False)
pump(0.3)
ok(
    "unpinned: folded into a small handle that stays visible",
    q.isVisible() and not q.expanded and q.width() < 80 and q.height() < 50 and cfg()["quick_pinned"] is False,
    q.geometry(),
)
w.grab().save(SP + "/ui-bar-collapsed.png")
q.enterEvent(None)
pump(0.2)
ok("the pointer on the handle opens it", q.expanded and q.width() > 300 and view.size() == vw)
q.leaveEvent(None)
q.timer.stop()
q.maybe_collapse()
pump(0.2)
ok("it folds again when the pointer leaves", not q.expanded and view.size() == vw)
QtTest.QTest.mouseClick(q.grip, Qt.LeftButton)
pump(0.2)
ok("a click on the handle opens it too", q.expanded)
q.set_expanded(False)
# the bar is not part of the guest's screen: clicks on it never reach the VM
sent = []
orig_send = view._send
view._send = lambda ev: sent.append(ev)
q.set_expanded(True)
QtTest.QTest.mouseClick(q, Qt.LeftButton, Qt.NoModifier, QtCore.QPoint(1, 1))
QtTest.QTest.mouseClick(q.grip, Qt.LeftButton)
pump(0.1)
ok("clicks on the bar do not reach the guest", not sent, sent)
view._send = orig_send
w.set_quick(pinned=True)
pump(0.2)


# drag the handle to another edge, and along it
def drag_to(x, y):
    g = q.grip
    ev = lambda t, gp, b=Qt.LeftButton, bs=Qt.LeftButton: QtGui.QMouseEvent(
        t, QtCore.QPointF(g.mapFromGlobal(gp)), QtCore.QPointF(gp), b, bs, Qt.NoModifier
    )
    start = g.mapToGlobal(g.rect().center())
    end = view.mapToGlobal(QtCore.QPoint(x, y))
    g.mousePressEvent(ev(QtCore.QEvent.MouseButtonPress, start))
    g.mouseMoveEvent(ev(QtCore.QEvent.MouseMove, start + QtCore.QPoint(20, 20), Qt.NoButton))  # past the click threshold: the bar follows
    g.mouseMoveEvent(ev(QtCore.QEvent.MouseMove, end, Qt.NoButton))
    g.mouseReleaseEvent(ev(QtCore.QEvent.MouseButtonRelease, end, Qt.LeftButton, Qt.NoButton))
    pump(0.3)


W, H = view.width(), view.height()
drag_to(6, int(H * 0.3))
ok(
    "drag to the left edge: docks left near 30% down",
    q.area == "left" and abs(q.offset - 0.3) < 0.05 and q.x() == 8 and cfg()["quick_area"] == "left",
    (q.area, q.offset),
)
drag_to(int(W * 0.7), H - 4)
ok(
    "drag to the bottom edge: docks there, centred near 70%",
    q.area == "bottom" and abs((q.x() + q.width() / 2) / W - 0.7) < 0.06 and cfg()["quick_offset"] > 0.6,
    (q.area, q.offset, q.geometry()),
)
w.grab().save(SP + "/ui-bar-dragged.png")
w.dock_quick("right")
pump(0.3)
w2 = m.Panel()
w2.show()
pump(1)
ok("a new window puts the bar where it was left", w2.quick.area == "right" and abs(w2.quick.offset - cfg()["quick_offset"]) < 0.001)
w2.close()
w.dock_quick("top")
w.quick_moved("top", 0.5)
# fullscreen
# fullscreen: menu bar steps aside, bar stays
w.showFullScreen()
pump(0.5)
ok("fullscreen: checked, menu bar hidden, bar kept", w.act_full.isChecked() and not mb.isVisible() and w.quick.isVisible())
w.showNormal()
pump(0.5)
ok("leaving fullscreen restores the menu bar", mb.isVisible() and not w.act_full.isChecked())
# Settings pages that write: hooks and actions, macbox env
w.open_settings("Hooks & actions")
w.hook_edits["on_running"].setText("echo hi")
w.add_action_row("Status", "hmp", "info status")
w.act_table.item(0, 0)
w.save_hooks()
pump(0.3)
saved = json.load(open(config.CFG_PATH))["vms"]["mac"]
ok("hooks saved", saved["hooks"]["on_running"] == "echo hi" and saved["actions"][0]["name"] == "Status")
ok("Actions menu has the new action", "Status" in [a.text() for a in w.act_menu.actions()])
w.select_vm("mac")
ok("hook shown again after reselect", w.hook_edits["on_running"].text() == "echo hi")
w.confirm = lambda t: False
w.save_env()
ok("env Save leaves macbox.env byte-identical", open(config.ENV_PATH).read() == env_before)
w.env_widgets["MACBOX_REFRESH"].setText("75")
w.save_env()
new = open(config.ENV_PATH).read()
ok(
    "env Save writes the changed value and keeps the rest",
    [l for l in new.splitlines() if l not in env_before.splitlines()] == ["MACBOX_REFRESH=75"]
    and len(new.splitlines()) == len(env_before.splitlines()),
)
w.settings.close()
w.thread.alive = False
w.thread.wait(3000)
bad = [k for k, v in res.items() if v is False or (isinstance(v, str) and v.startswith("FAIL"))]
print(json.dumps(res, indent=1))
print("FAILED:", bad or "none")
