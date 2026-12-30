"""The icon-only bar that floats over the VM screen."""

from PySide6 import QtCore, QtGui, QtWidgets

from .qt import Q

AREA_KEYS = ("top", "bottom", "left", "right")


QSS_BAR = """
QFrame#quickbar { background: rgba(30, 31, 35, 238); border: 1px solid #4a4b52; border-radius: 12px; }
QFrame#quickbar QToolButton { background: transparent; border: none; border-radius: 8px; padding: 0; }
QFrame#quickbar QToolButton:hover { background: #3a3b42; }
QFrame#quickbar QToolButton:pressed { background: #474850; }
QFrame#quickbar QToolButton:checked { background: #2d4f8f; }
QFrame#quickbar QToolButton::menu-indicator { image: none; width: 0; }
QFrame#qsep { background: #4a4b52; border: none; }
"""


class Grip(QtWidgets.QWidget):
    """The bar's handle: drag it to another edge or along one; click it to open a collapsed bar."""

    def __init__(self, bar):
        super().__init__(bar)
        self.bar, self.press, self.moved = bar, None, False
        self.setCursor(Q.SizeAllCursor)
        self.setToolTip("Drag to move the bar to any edge")

    def sizeHint(self):
        return QtCore.QSize(16, 34) if self.bar.horizontal() else QtCore.QSize(34, 16)

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        p.setPen(Q.NoPen)
        p.setBrush(QtGui.QColor("#8f919a"))
        cols, rows = (2, 3) if self.bar.horizontal() else (3, 2)
        for i in range(cols):
            for j in range(rows):
                p.drawEllipse(QtCore.QPointF(self.width() / 2 + (i - (cols - 1) / 2) * 6, self.height() / 2 + (j - (rows - 1) / 2) * 6), 1.6, 1.6)

    def mousePressEvent(self, e):
        self.press, self.moved = e.globalPosition().toPoint(), False
        self.bar.grab_off = self.bar.mapFromGlobal(self.press)

    def mouseMoveEvent(self, e):
        if self.press is not None and (self.moved or (e.globalPosition().toPoint() - self.press).manhattanLength() > 6):
            self.moved = True
            self.bar.drag(e.globalPosition().toPoint())

    def mouseReleaseEvent(self, e):
        if self.press is None:
            return
        if self.moved:
            self.bar.drop(e.globalPosition().toPoint())
        else:
            self.bar.set_expanded(True)
        self.press = None


class QuickBar(QtWidgets.QFrame):
    """Icon-only actions that float over the VM screen: they never resize it. Pinned: always shown. Unpinned: a small handle that opens while the pointer is on it."""

    def __init__(self, panel, view, area="top", offset=0.5):
        super().__init__(view)
        self.panel, self.view, self.area, self.offset = panel, view, area if area in AREA_KEYS else "top", offset
        self.pinned, self.expanded, self.dragging, self.items, self.grab_off = True, True, False, [], QtCore.QPoint()
        self.setObjectName("quickbar")
        self.setStyleSheet(QSS_BAR)
        self.setAttribute(Q.WA_NoMousePropagation)  # nothing over the bar reaches the guest
        self.setFocusPolicy(Q.NoFocus)
        self.grip = Grip(self)
        self.lay = QtWidgets.QBoxLayout(QtWidgets.QBoxLayout.LeftToRight, self)
        self.lay.setSpacing(2)
        self.timer = QtCore.QTimer(self, singleShot=True, interval=700, timeout=self.maybe_collapse)
        view.installEventFilter(self)

    def horizontal(self):
        return self.area in ("top", "bottom")

    def eventFilter(self, o, e):
        if o is self.view and e.type() == QtCore.QEvent.Resize:
            self.place()
        return False

    def set_items(self, items):
        """Buttons, with None for a separator."""
        self.items = items
        self.rebuild()

    def rebuild(self):
        while self.lay.count():
            it = self.lay.takeAt(0)
            if it.widget() and it.widget().objectName() == "qsep":
                it.widget().deleteLater()
        h = self.horizontal()
        self.lay.setDirection(QtWidgets.QBoxLayout.LeftToRight if h else QtWidgets.QBoxLayout.TopToBottom)
        self.lay.setContentsMargins(6, 4, 6, 4) if h else self.lay.setContentsMargins(4, 6, 4, 6)
        self.grip.updateGeometry()
        self.lay.addWidget(self.grip)
        self.parts = []
        for it in self.items:
            if it is None:
                it = QtWidgets.QFrame(objectName="qsep")
                it.setFixedSize(*((1, 22) if h else (22, 1)))
            self.lay.addWidget(it)
            self.parts.append(it)
        self.set_expanded(self.expanded, force=True)

    def set_expanded(self, on, force=False):
        if on == self.expanded and not force:
            return
        self.expanded = on
        for w in self.parts:
            w.setVisible(on)
        self.grip.update()
        self.lay.activate()
        self.adjustSize()
        self.place()

    def apply(self, visible, pinned):
        self.pinned = pinned
        self.setVisible(visible)
        self.set_expanded(pinned or self.underMouse())

    def set_area(self, area, offset=None):
        self.area = area
        if offset is not None:
            self.offset = offset
        self.rebuild()

    def place(self):
        W, H, w, h, m = self.view.width(), self.view.height(), self.width(), self.height(), 8
        if self.horizontal():
            x, y = min(max(int(self.offset * W - w / 2), m), max(m, W - w - m)), m if self.area == "top" else H - h - m
        else:
            x, y = m if self.area == "left" else W - w - m, min(max(int(self.offset * H - h / 2), m), max(m, H - h - m))
        self.move(x, y)
        self.raise_()

    def enterEvent(self, e):
        self.timer.stop()
        if not self.pinned:
            self.set_expanded(True)

    def leaveEvent(self, e):
        if not self.pinned and not self.dragging:
            self.timer.start()

    def maybe_collapse(self):
        if self.pinned or self.dragging:
            return
        if QtWidgets.QApplication.activePopupWidget() is not None or self.underMouse():
            return self.timer.start()
        self.set_expanded(False)

    def drag(self, global_pos):
        self.dragging = True
        self.move(self.view.mapFromGlobal(global_pos) - self.grab_off)
        self.raise_()

    def drop(self, global_pos):
        self.dragging = False
        p = self.view.mapFromGlobal(global_pos)
        W, H = max(1, self.view.width()), max(1, self.view.height())
        area = min((p.y(), "top"), (H - p.y(), "bottom"), (p.x(), "left"), (W - p.x(), "right"))[1]
        offset = min(max((p.x() / W if area in ("top", "bottom") else p.y() / H), 0.05), 0.95)
        self.panel.quick_moved(area, offset)
        if not self.pinned and not self.underMouse():
            self.timer.start()
