"""The widget that shows a VM screen and sends the mouse and keyboard to it."""

from PySide6 import QtCore, QtGui, QtWidgets

from .keys import ev_key, QK, SHIFT_BASE
from .qmp import Offline
from .qt import Q


class Viewer(QtWidgets.QWidget):
    files_dropped = QtCore.Signal(list)
    toggle_fullscreen = QtCore.Signal()
    grab_changed = QtCore.Signal(bool)

    def __init__(self):
        super().__init__()
        self.qmp, self.img = None, None
        self.scale_mode, self.smooth, self.ctrl_as_cmd, self.show_stats = "fit", True, False, False
        self.stats_text, self.grab_on, self.held, self.swallow = "", False, {}, set()
        self.setFocusPolicy(Q.StrongFocus)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setMinimumSize(480, 270)
        self.pending = None
        QtCore.QTimer(self, interval=16, timeout=self._flush_move).start()

    # drawing
    def _rect(self):
        if not self.img:
            return QtCore.QRect()
        sz = self.img.size()
        if self.scale_mode == "stretch":
            return self.rect()
        if self.scale_mode == "1:1":
            return QtCore.QRect(QtCore.QPoint((self.width() - sz.width()) // 2, (self.height() - sz.height()) // 2), sz)
        s = sz.scaled(self.size(), Q.KeepAspectRatio)
        return QtCore.QRect(QtCore.QPoint((self.width() - s.width()) // 2, (self.height() - s.height()) // 2), s)

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        p.fillRect(self.rect(), QtGui.QColor(18, 18, 20))
        if self.img:
            p.setRenderHint(QtGui.QPainter.SmoothPixmapTransform, self.smooth)
            p.drawImage(self._rect(), self.img)
        else:
            p.setPen(QtGui.QColor(150, 150, 155))
            p.drawText(self.rect(), Q.AlignCenter, "VM not running")
        if self.show_stats and self.stats_text:
            p.fillRect(6, 6, 420, 22, QtGui.QColor(0, 0, 0, 150))
            p.setPen(QtGui.QColor(120, 255, 160))
            p.drawText(12, 22, self.stats_text)
        if self.grab_on:
            p.setPen(QtGui.QPen(QtGui.QColor(255, 170, 40), 3))
            p.drawRect(self.rect().adjusted(1, 1, -2, -2))

    def set_frame(self, img):
        self.img = img
        self.update()

    def clear(self):
        self.img = None
        self.update()

    # input
    def _abs(self, pos):
        r = self._rect()
        if r.isEmpty():
            return None
        x = min(max(pos.x() - r.x(), 0), r.width() - 1)
        y = min(max(pos.y() - r.y(), 0), r.height() - 1)
        return int(x * 32767 / max(1, r.width() - 1)), int(y * 32767 / max(1, r.height() - 1))

    def _send(self, events):
        if self.qmp:
            try:
                self.qmp.call("input-send-event", events=events)
            except Offline:
                pass

    def _flush_move(self):
        if self.pending:
            x, y = self.pending
            self.pending = None
            self._send([{"type": "abs", "data": {"axis": "x", "value": x}}, {"type": "abs", "data": {"axis": "y", "value": y}}])

    def mouseMoveEvent(self, e):
        a = self._abs(e.position().toPoint())
        if a:
            self.pending = a

    def _btn(self, e, down):
        name = {Q.LeftButton: "left", Q.RightButton: "right", Q.MiddleButton: "middle", Q.BackButton: "side", Q.ForwardButton: "extra"}.get(
            e.button()
        )
        a = self._abs(e.position().toPoint())
        if name and a:
            self.setFocus()
            self.pending = None
            self._send(
                [
                    {"type": "abs", "data": {"axis": "x", "value": a[0]}},
                    {"type": "abs", "data": {"axis": "y", "value": a[1]}},
                    {"type": "btn", "data": {"button": name, "down": down}},
                ]
            )

    def mousePressEvent(self, e):
        self._btn(e, True)

    def mouseReleaseEvent(self, e):
        self._btn(e, False)

    def wheelEvent(self, e):
        for delta, pos, neg in ((e.angleDelta().y(), "wheel-up", "wheel-down"), (e.angleDelta().x(), "wheel-left", "wheel-right")):
            if delta:
                for d in (True, False):
                    self._send([{"type": "btn", "data": {"button": pos if delta > 0 else neg, "down": d}}])

    def _key(self, e, down):
        if down and e.modifiers() & Q.ControlModifier and e.modifiers() & Q.AltModifier:
            if e.key() in (Q.Key_G, Q.Key_F):
                self.swallow.add(e.nativeScanCode() or e.key())
                if e.key() == Q.Key_G:  # the way out of a keyboard grab
                    self.set_grab(not self.grab_on)
                else:
                    self.toggle_fullscreen.emit()
                return
        if e.isAutoRepeat():
            return
        ident = e.nativeScanCode() or e.key()  # the same physical key releases what it pressed
        if not down and ident in self.swallow:
            self.swallow.discard(ident)
            return
        code = self._code(e) if down else (self.held.pop(ident, None) or self._code(e))
        if not code:
            return
        if self.ctrl_as_cmd and code == "ctrl":
            code = "meta_l"
        if down:
            self.held[ident] = code
        self._send([ev_key(code, down)])

    @staticmethod
    def _code(e):
        k = e.key()
        if k in (Q.Key_Asterisk, Q.Key_Plus):
            if e.modifiers() & Q.KeypadModifier:
                return "kp_multiply" if k == Q.Key_Asterisk else "kp_add"
            return "8" if k == Q.Key_Asterisk else "equal"
        return QK.get(k) or SHIFT_BASE.get(k)

    def keyPressEvent(self, e):
        self._key(e, True)

    def keyReleaseEvent(self, e):
        self._key(e, False)

    def focusNextPrevChild(self, _):
        return False  # Tab belongs to the guest

    def event(self, e):
        if e.type() == QtCore.QEvent.ShortcutOverride:  # no host shortcut may eat a guest key
            e.accept()
            return True
        return super().event(e)

    def focusInEvent(self, e):
        if self.grab_on:
            self.grabKeyboard()
        super().focusInEvent(e)

    def focusOutEvent(self, e):
        if self.grab_on:
            self.releaseKeyboard()
        for code in self.held.values():  # no key stays stuck in the guest
            self._send([ev_key(code, False)])
        self.held.clear()
        super().focusOutEvent(e)

    def set_grab(self, on):
        self.grab_on = on
        self.grabKeyboard() if on else self.releaseKeyboard()
        self.grab_changed.emit(on)
        self.update()

    def set_cursor_hidden(self, hide):
        self.setCursor(Q.BlankCursor if hide else Q.ArrowCursor)

    # files dropped on the view go to the guest
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.files_dropped.emit([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])
