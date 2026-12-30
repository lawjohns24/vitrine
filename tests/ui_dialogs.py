"""The New VM and Add VM dialogs on a small screen or in a small window: nothing is squished, everything scrolls, the buttons stay in view. Usage: ui_dialogs.py SCRATCHDIR"""

import sys, os, time, json

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import vitrine as m
from PySide6 import QtCore, QtWidgets

SP = sys.argv[1]
res = {}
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


avail = QtWidgets.QApplication.primaryScreen().availableGeometry().height()
res["screen height"] = avail


def squished(d):
    out = []
    for cls in (QtWidgets.QLineEdit, QtWidgets.QSpinBox, QtWidgets.QComboBox, QtWidgets.QPushButton, QtWidgets.QCheckBox, QtWidgets.QRadioButton):
        for w in d.sa.widget().findChildren(cls):
            if cls is QtWidgets.QLineEdit and isinstance(w.parent(), (QtWidgets.QSpinBox, QtWidgets.QComboBox)):
                continue  # the editor inside a spin box / combo box is smaller than a stand-alone one by design
            if w.isVisible() and w.height() < w.sizeHint().height() - 1:
                out.append((cls.__name__, w.text()[:20] if hasattr(w, "text") and callable(w.text) else "", w.height(), w.sizeHint().height()))
    for g in d.sa.widget().findChildren(QtWidgets.QGroupBox):
        if g.isVisible() and g.height() < g.minimumSizeHint().height() - 1:
            out.append(("group", g.title(), g.height(), g.minimumSizeHint().height()))
    return out


def check(d, label):
    d.show()
    pump(0.4)
    sb = d.sa.verticalScrollBar()
    ok(f"{label}: no taller than the screen", d.height() <= avail, (d.height(), avail))
    ok(f"{label}: content scrolls when it does not fit", sb.maximum() > 0 or d.sa.widget().height() <= d.sa.viewport().height(), (sb.maximum(),))
    ok(f"{label}: nothing is squished", not squished(d), squished(d))
    ok(
        f"{label}: the footer buttons stay in view",
        all(
            b.isVisible() and 0 <= b.mapTo(d, QtCore.QPoint(0, 0)).y() and b.mapTo(d, QtCore.QPoint(0, b.height())).y() <= d.height()
            for b in d.findChildren(QtWidgets.QPushButton)
            if b.parent() is d
        ),
        "",
    )
    d.resize(520, 330)
    pump(0.4)
    ok(
        f"{label}: still nothing squished at the smallest size, and it scrolls",
        not squished(d) and d.sa.verticalScrollBar().maximum() > 0,
        (squished(d), d.sa.verticalScrollBar().maximum()),
    )
    sb = d.sa.verticalScrollBar()
    sb.setValue(sb.maximum())
    pump(0.2)
    d.grab().save(SP + f"/ui-dialog-{label.replace(' ', '_')}-small.png")
    return d


w = m.Panel()
w.resize(900, 600)
d = m.NewVmDialog(w, set())
check(d, "New VM, Linux")
d.close()
d = m.NewVmDialog(w, set())
d.os.setCurrentText("Windows 11")
check(d, "New VM, Windows 11")
d.close()
d = m.NewVmDialog(w, set())
d.os.setCurrentText(m.MACOS_TYPE)
check(d, "New VM, macOS")
d.close()
d = m.AddVmDialog(w, set())
check(d, "Add VM")
d.close()
# scrolled to the end, the last row is reachable
d = m.NewVmDialog(w, set())
d.show()
pump(0.4)
sb = d.sa.verticalScrollBar()
sb.setValue(sb.maximum())
pump(0.2)
vp = d.sa.viewport()
pos = d.folder.mapTo(vp, QtCore.QPoint(0, d.folder.height()))
ok("scrolled to the end, the Folder row (the last one) is fully in view", 0 <= pos.y() <= vp.height(), (pos.y(), vp.height()))
sb.setValue(0)
pump(0.2)
pos2 = d.name.mapTo(vp, QtCore.QPoint(0, 0))
ok("scrolled to the top, the Name row is in view", 0 <= pos2.y() < vp.height(), pos2.y())
w.thread.alive = False
w.thread.wait(3000)
bad = [k for k, v in res.items() if isinstance(v, str) and v.startswith("FAIL")]
print(json.dumps(res, indent=1))
print("FAILED:", bad or "none")
