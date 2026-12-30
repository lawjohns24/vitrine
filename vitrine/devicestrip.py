"""Disk, CD, USB and network icons for the selected VM."""

from PySide6 import QtCore, QtGui, QtWidgets

from .qt import Q
from .theme import glyph, tint


class DeviceStrip(QtWidgets.QWidget):
    """Disk, CD, USB and network of the selected VM as icons in the status bar: dim = none, light = present, green = in use, a red slash = disconnected. Click for the quick changes."""

    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 6, 0)
        lay.setSpacing(2)
        self.btn = {}
        for key, tip in (("disk", "Disks"), ("cd", "CD / DVD"), ("usb", "USB"), ("net", "Network")):
            b = QtWidgets.QToolButton()
            b.setAutoRaise(True)
            b.setIconSize(QtCore.QSize(16, 16))
            b.setFocusPolicy(Q.NoFocus)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, k=key: panel.device_menu(k, self.btn[k]))
            lay.addWidget(b)
            self.btn[key] = b
        self.update_from({})

    def icon(self, key, col, slash=False):
        ic = QtGui.QIcon()
        ic.addPixmap(glyph(key, col, 16, 2, slash))
        return ic

    def update_from(self, info):
        self.last = info  # drawn again when the look changes
        self.GREY, self.LIGHT, self.GREEN = tint("#6d6e75"), tint("#c9cad0"), tint("#4cc38a")
        d, c, u, n = info.get("disks", []), info.get("cds", []), info.get("usb", []), info.get("nics", [])
        hid = [x for x in u if "Keyboard" in x["product"] or "Tablet" in x["product"] or "Mouse" in x["product"]]
        states = {
            "disk": (
                self.GREEN if any(x["ours"] for x in d) else self.LIGHT if d else self.GREY,
                False,
                "Disks: "
                + (
                    "; ".join(
                        f"{x['file'] or x['device']} ({x['size'] // 2**30 or x['size'] // 2**20} {'GB' if x['size'] >= 2**30 else 'MB'})" for x in d
                    )
                    if d
                    else "none"
                ),
            ),
            "cd": (
                self.GREEN if any(x["medium"] for x in c) else self.LIGHT if c else self.GREY,
                False,
                "CD / DVD: " + ("; ".join(f"{x['id'] or x['device']}: {x['file'] or 'empty'}" for x in c) if c else "no drive"),
            ),
            "usb": (
                self.GREEN if len(u) > len(hid) else self.LIGHT if u else self.GREY,
                False,
                "USB: " + ("; ".join(x["product"] for x in u) if u else "no controller or devices"),
            ),
            "net": (
                self.GREY if not n else self.LIGHT if all(x["down"] for x in n) else self.GREEN,
                bool(n) and all(x["down"] for x in n),
                "Network: "
                + (
                    "; ".join(f"{x['nic']} {'disconnected' if x['down'] else 'connected'} ({x['kind'] or 'network'})" for x in n)
                    if n
                    else "no adapter"
                ),
            ),
        }
        self.shown = {k: (col.name(), slash) for k, (col, slash, _) in states.items()}  # what is drawn: read by the tests
        for k, (col, slash, tip) in states.items():
            self.btn[k].setIcon(self.icon(k, col, slash))
            self.btn[k].setToolTip(tip + "  (click for quick changes)")
