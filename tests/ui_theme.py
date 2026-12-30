"""Light and dark: the look follows the system unless Settings says otherwise. Offscreen; Qt's colour-scheme override stands in for the desktop.
Usage: ui_theme.py SCRATCHDIR"""

import sys, os, re, glob, json, tempfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import vitrine as m
from vitrine import config, macboxvm, theme as T
from PySide6 import QtCore, QtGui, QtWidgets

res = {}


def check(name, fn):
    try:
        v = fn()
        res[name] = True if v is True else f"FAIL {v}"
    except Exception as e:  # a missing feature is a failed check, not a crash
        res[name] = f"FAIL {type(e).__name__}: {e}"


app = QtWidgets.QApplication([])
CS = QtCore.Qt.ColorScheme


asked = T.system_scheme
OS = {"scheme": "light"}
T.system_scheme = lambda _app: OS["scheme"]  # Qt only reports a scheme on a real desktop; the offscreen platform never does


def desktop(scheme):
    """The desktop switches theme: Qt emits colorSchemeChanged."""
    OS["scheme"] = scheme
    app.styleHints().colorSchemeChanged.emit(CS.Dark if scheme == "dark" else CS.Light)
    app.processEvents()


def judged_by(color):
    """With no answer from Qt, the palette the desktop gave decides."""
    T._system_palette = QtGui.QPalette(QtGui.QColor(color))
    T._system_palette.setColor(QtGui.QPalette.Window, QtGui.QColor(color))
    return asked(app)


def win_light():
    return app.palette().color(QtGui.QPalette.Window).lightness()


def icon_light(action):
    img = action.icon().pixmap(18, 18).toImage()
    px = [QtGui.QColor(img.pixel(x, y)) for x in range(18) for y in range(18) if QtGui.QColor.fromRgba(img.pixel(x, y)).alpha() > 200]
    return max(c.lightness() for c in px)


desktop("light")
check(
    "system, desktop light: light look",
    lambda: T.style(app, "system") == "light" and win_light() > 200 and "#202124" not in app.styleSheet() or win_light(),
)
desktop("dark")
check(
    "system, desktop dark: dark look", lambda: T.style(app, "system") == "dark" and win_light() < 80 and "#202124" in app.styleSheet() or win_light()
)
desktop("light")
check("forced dark on a light desktop", lambda: T.style(app, "dark") == "dark" and win_light() < 80 or win_light())
desktop("dark")
check("forced light on a dark desktop", lambda: T.style(app, "light") == "light" and win_light() > 200 or win_light())
check("an unknown mode follows the desktop", lambda: T.style(app, "nonsense") == "dark")
check("no answer from Qt: a dark desktop palette means dark", lambda: judged_by("#2b2b30") == "dark")
check("no answer from Qt: a light desktop palette means light", lambda: judged_by("#f0f0f2") == "light")


def undecided():
    """Every colour written into the code has a light counterpart, so none is forgotten."""
    src = T.QSS + T.SIDEBAR_QSS + T.QSS_BAR + "".join(T.STATES.values())
    for f in glob.glob(ROOT + "/vitrine/**/*.py", recursive=True):
        if not f.endswith("theme.py"):
            src += open(f).read()
    return sorted(set(re.findall(r"#[0-9a-f]{6}", src)) - set(T.TO_LIGHT))


check("every colour has a light counterpart", lambda: undecided() == [] or undecided())

W = tempfile.mkdtemp(prefix="vtth")
config.CFG_PATH, config.ENV_PATH, config.HOME, macboxvm.HOME = W + "/c.json", W + "/none.env", W + "/h", W + "/h"
json.dump({"ui": {"startup_list": False, "update_check": False}, "vms": {"dev": {"qmp": W + "/q", "frame_dir": W}}}, open(config.CFG_PATH, "w"))
w = None


def build():
    global w
    desktop("light")
    T.style(app, "system")
    w = m.Panel()
    w.show()
    w.select_vm("dev", "detail")
    app.processEvents()


check("the window opens in the system look", lambda: build() or True)
check(
    "one app-wide style sheet, none on single widgets",
    lambda: app.styleSheet() == T.qss() and w.sidebar.styleSheet() == "" and w.detail.styleSheet() == "",
)
check("the menu icons are dark on a light window", lambda: icon_light(w.act_detail_q) < 110 or icon_light(w.act_detail_q))
off_light = m.light_color("off").name()
check("the detail page shows the off light in the light colour", lambda: off_light in w.detail.state.text() or w.detail.state.text())

desktop("dark")  # the user switches the desktop theme while Vitrine is open
check("following the desktop live: scheme", lambda: T.scheme == "dark" and win_light() < 80 or T.scheme)
check("following the desktop live: menu icons", lambda: icon_light(w.act_detail_q) > 150 or icon_light(w.act_detail_q))
check(
    "following the desktop live: status light",
    lambda: m.light_color("off").name() != off_light and m.light_color("off").name() in w.detail.state.text(),
)
check("following the desktop live: device icons", lambda: w.devstrip.shown["disk"][0] == m.light_color("off").name() or w.devstrip.shown["disk"])

if w:
    w.ui["theme"] = "light"
    w.apply_theme()
desktop("light")
desktop("dark")
check("a forced look ignores the desktop", lambda: T.scheme == "light" and win_light() > 200 or T.scheme)

# Settings > Appearance
desktop("light")
if w:
    w.ui.pop("theme", None)
    w.apply_theme()


def pick(i):
    try:
        w.theme_box.setCurrentIndex(i)
    except AttributeError:
        pass  # the checks report it


saved = lambda: json.load(open(config.CFG_PATH))["ui"].get("theme")
check("Settings has an Appearance page", lambda: "Appearance" in w.pages)
check("it starts on following the system", lambda: w.theme_box.currentText() == "Follow the system" or w.theme_box.currentText())
pick(2)
check("choosing Dark on a light desktop", lambda: T.scheme == "dark" and saved() == "dark" or (T.scheme, saved()))
desktop("dark")
desktop("light")
check("a chosen look stays when the desktop switches", lambda: T.scheme == "dark")
pick(1)
check("choosing Light", lambda: T.scheme == "light" and saved() == "light" or (T.scheme, saved()))
desktop("dark")
pick(0)
check("choosing the system look again follows the desktop", lambda: T.scheme == "dark" and saved() == "system" or (T.scheme, saved()))
desktop("light")
check("and keeps following it", lambda: T.scheme == "light")
if w:
    w.thread.alive = False
    w.thread.wait(3000)
bad = [k for k, v in res.items() if v is not True]
print(json.dumps(res, indent=1))
print("FAILED:", bad or "none")
