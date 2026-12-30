"""The dark look: stylesheet, drawn icons, status colours."""

from PySide6 import QtCore, QtGui

QSS = """
QDialog { background: #202124; }
QListWidget#nav { background: #1a1b1e; border: none; outline: 0; padding: 12px 8px; font-size: 13px; }
QListWidget#nav::item { padding: 10px 12px; margin: 1px 0; border-radius: 6px; color: #d0d1d6; }
QListWidget#nav::item:hover { background: #2a2b30; }
QListWidget#nav::item:selected { background: #3a78e8; color: white; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QLabel#h1 { font-size: 22px; font-weight: 600; color: #f1f1f4; }
QLabel#hint { color: #8f919a; }
QLabel#val { color: #f1f1f4; }
QGroupBox { background: #26272b; border: 1px solid #34353a; border-radius: 10px; margin-top: 12px; padding: 20px 16px 14px 16px; font-weight: 600; color: #aeb0b9; }
QGroupBox::title { subcontrol-origin: margin; subcontrol-position: top left; left: 14px; padding: 0 6px; }
QGroupBox QLabel, QGroupBox QCheckBox, QGroupBox QRadioButton { font-weight: 400; color: #e4e4e8; }
QGroupBox QLabel#hint { color: #8f919a; }
QLineEdit, QComboBox, QPlainTextEdit, QTableWidget { background: #17181b; border: 1px solid #3a3b41; border-radius: 6px; padding: 5px 8px; selection-background-color: #3a78e8; }
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus { border: 1px solid #3a78e8; }
QTableWidget { gridline-color: #2c2d32; alternate-background-color: #1c1d20; }
QHeaderView::section { background: #26272b; color: #aeb0b9; border: none; border-bottom: 1px solid #34353a; padding: 6px 8px; }
QPushButton { background: #34353b; border: 1px solid #45464d; border-radius: 6px; padding: 6px 16px; min-height: 18px; }
QPushButton:hover { background: #3d3e45; }
QPushButton:disabled { color: #6d6e75; background: #2a2b2f; }
QPushButton#primary { background: #3a78e8; border: 1px solid #3a78e8; color: white; }
QPushButton#primary:hover { background: #4a86f0; }
QSlider::groove:horizontal { height: 4px; background: #45464d; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #3a78e8; border-radius: 2px; }
QSlider::handle:horizontal { width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; background: #f1f1f4; }
QTabWidget::pane { border: none; border-top: 1px solid #34353a; }
QTabBar::tab { padding: 8px 18px; color: #aeb0b9; border-bottom: 2px solid transparent; }
QTabBar::tab:selected { color: #f1f1f4; border-bottom: 2px solid #3a78e8; }
QScrollBar:vertical { background: transparent; width: 12px; margin: 2px; }
QScrollBar::handle:vertical { background: #4a4b52; border-radius: 4px; min-height: 36px; }
QScrollBar::handle:vertical:hover { background: #5b5c64; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; }
QPlainTextEdit QScrollBar:vertical { background: #17181b; }
QListWidget { background: #17181b; border: 1px solid #3a3b41; border-radius: 6px; padding: 4px; outline: 0; }
QListWidget::item { padding: 8px 6px; border-radius: 5px; }
QListWidget::item:selected { background: #2a3447; }
QListWidget::indicator { width: 16px; height: 16px; border: 1px solid #6b6c73; border-radius: 4px; background: #17181b; }
QListWidget::indicator:checked { background: #3a78e8; border: 1px solid #3a78e8; }
QFrame#sep { background: #34353a; max-height: 1px; min-height: 1px; }
"""


def glyph(key, col, size=18, dpr=2, slash=False):
    """Small line icons drawn in one colour (the desktop's icon themes are dark and unreadable on this palette)."""
    pm = QtGui.QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(QtCore.Qt.transparent)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    p.scale(size / 16, size / 16)
    p.setPen(QtGui.QPen(col, 1.4, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap, QtCore.Qt.RoundJoin))
    p.setBrush(QtCore.Qt.NoBrush)
    F, R, B = QtCore.QPointF, QtCore.QRectF, QtGui.QBrush(col)
    if key == "play":
        p.setBrush(B)
        p.drawPolygon([F(4.5, 3), F(13, 8), F(4.5, 13)])
    elif key == "pause":
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(B)
        p.drawRect(R(3.5, 3, 3, 10))
        p.drawRect(R(9.5, 3, 3, 10))
    elif key == "restart":
        p.drawArc(R(3, 3, 10, 10), 40 * 16, 290 * 16)
        p.setBrush(B)
        p.drawPolygon([F(10.2, 1.8), F(14, 3.2), F(11.2, 6.2)])
    elif key == "stop":  # power symbol
        p.drawArc(R(3, 3.5, 10, 10), 120 * 16, -300 * 16)
        p.drawLine(F(8, 1.5), F(8, 7.5))
    elif key == "kill":
        p.drawLine(F(4, 4), F(12, 12))
        p.drawLine(F(12, 4), F(4, 12))
    elif key == "shot":
        p.drawRoundedRect(R(2, 4.5, 12, 8.5), 1.5, 1.5)
        p.drawEllipse(F(8, 8.8), 2.4, 2.4)
        p.drawLine(F(5.5, 4.5), F(6.5, 2.8))
        p.drawLine(F(6.5, 2.8), F(9.5, 2.8))
        p.drawLine(F(9.5, 2.8), F(10.5, 4.5))
    elif key == "full":
        for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            x, y = 8 - sx * 6, 8 - sy * 6
            p.drawLine(F(x, y), F(x + sx * 4, y))
            p.drawLine(F(x, y), F(x, y + sy * 4))
    elif key == "keys":
        p.drawRoundedRect(R(1.5, 4, 13, 8), 1.5, 1.5)
        p.setPen(QtGui.QPen(col, 1.6, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap))
        for x in (4.5, 7, 9.5, 12):
            p.drawPoint(F(x, 6.6))
        p.drawLine(F(4.5, 9.6), F(11.5, 9.6))
    elif key == "clip":
        p.drawRoundedRect(R(3, 3, 10, 11.5), 1.5, 1.5)
        p.setBrush(B)
        p.drawRect(R(6, 1.5, 4, 3))
        p.setBrush(QtCore.Qt.NoBrush)
        p.drawLine(F(5.5, 8), F(10.5, 8))
        p.drawLine(F(5.5, 11), F(9, 11))
    elif key == "settings":
        for y, x in ((4, 10), (8, 5.5), (12, 9)):
            p.drawLine(F(2, y), F(14, y))
            p.setBrush(B)
            p.drawEllipse(F(x, y), 1.7, 1.7)
            p.setBrush(QtCore.Qt.NoBrush)
    elif key == "pin":
        p.setBrush(B)
        p.drawPolygon([F(5.5, 2), F(10.5, 2), F(10, 6), F(12, 9), F(4, 9), F(6, 6)])
        p.drawLine(F(8, 9), F(8, 14.5))
    elif key == "hide":
        p.drawLine(F(3.5, 10), F(8, 5.5))
        p.drawLine(F(8, 5.5), F(12.5, 10))
    elif key == "audio":
        p.setBrush(B)
        p.drawPolygon([F(2, 6), F(5, 6), F(9, 3), F(9, 13), F(5, 10), F(2, 10)])
        p.setBrush(QtCore.Qt.NoBrush)
        p.drawArc(R(7, 5, 5, 6), -60 * 16, 120 * 16)
        p.drawArc(R(6, 3, 8, 10), -60 * 16, 120 * 16)
    elif key == "bolt":
        p.setBrush(B)
        p.drawPolygon([F(9, 1.5), F(3.5, 9), F(7.5, 9), F(6.5, 14.5), F(12.5, 6.5), F(8.5, 6.5)])
    elif key == "disk":
        p.drawRoundedRect(R(2, 4.5, 12, 7), 1.6, 1.6)
        p.drawLine(F(4.3, 9.2), F(8.5, 9.2))
        p.setBrush(B)
        p.drawEllipse(F(11.6, 9.2), 0.9, 0.9)
    elif key == "cd":
        p.drawEllipse(F(8, 8), 6, 6)
        p.drawEllipse(F(8, 8), 1.7, 1.7)
    elif key == "usb":
        p.drawLine(F(2.5, 8), F(12.5, 8))
        p.drawLine(F(6, 8), F(8.2, 4.6))
        p.drawLine(F(8.2, 4.6), F(10.2, 4.6))
        p.drawLine(F(7.4, 8), F(9.4, 11.4))
        p.drawLine(F(9.4, 11.4), F(11, 11.4))
        p.setBrush(B)
        p.drawEllipse(F(2.5, 8), 1.4, 1.4)
        p.drawPolygon([F(12.3, 6.3), F(15, 8), F(12.3, 9.7)])
        p.drawRect(R(10.2, 3.7, 1.8, 1.8))
        p.drawEllipse(F(11.9, 11.4), 1.0, 1.0)
    elif key == "net":
        p.drawRect(R(6.2, 1.8, 3.6, 3.2))
        p.drawLine(F(8, 5), F(8, 8))
        p.drawLine(F(3.5, 8), F(12.5, 8))
        p.drawLine(F(3.5, 8), F(3.5, 10.4))
        p.drawLine(F(12.5, 8), F(12.5, 10.4))
        p.drawRect(R(1.7, 10.4, 3.6, 3.2))
        p.drawRect(R(10.7, 10.4, 3.6, 3.2))
    elif key == "chev_l":
        p.drawLine(F(10, 3.5), F(5.5, 8))
        p.drawLine(F(5.5, 8), F(10, 12.5))
    elif key == "chev_r":
        p.drawLine(F(6, 3.5), F(10.5, 8))
        p.drawLine(F(10.5, 8), F(6, 12.5))
    elif key == "plus":
        p.drawLine(F(8, 3), F(8, 13))
        p.drawLine(F(3, 8), F(13, 8))
    elif key == "doc":
        p.drawRoundedRect(R(3.5, 2, 9, 12), 1.5, 1.5)
        p.drawLine(F(5.8, 6), F(10.2, 6))
        p.drawLine(F(5.8, 8.6), F(10.2, 8.6))
        p.drawLine(F(5.8, 11.2), F(8.6, 11.2))
    elif key == "cmd":
        p.drawRoundedRect(R(5.5, 5.5, 5, 5), 0.6, 0.6)
        for cx, cy in ((4, 4), (12, 4), (4, 12), (12, 12)):
            p.drawEllipse(F(cx, cy), 1.9, 1.9)
    elif key == "vm":
        p.drawRoundedRect(R(2, 2.5, 12, 8), 1.2, 1.2)
        p.drawLine(F(8, 10.5), F(8, 13))
        p.drawLine(F(5, 13.2), F(11, 13.2))
    if slash:
        p.setPen(QtGui.QPen(QtGui.QColor("#e5534b"), 1.8, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap))
        p.drawLine(F(2.5, 13.5), F(13.5, 2.5))
    p.end()
    return pm


LIGHT = {
    "running": "#4cc38a",
    "paused": "#e5534b",
    "suspended": "#e5534b",
    "guest-panicked": "#e5534b",
    "busy": "#4cc38a",
}  # grey is everything else: off


def light_color(state):
    return QtGui.QColor(LIGHT.get(state, "#6d6e75"))


def style(app):
    app.setStyle("Fusion")
    p, c, R = QtGui.QPalette(), QtGui.QColor, QtGui.QPalette.ColorRole
    for role, col in [
        (R.Window, c(32, 33, 36)),
        (R.WindowText, c(228, 228, 232)),
        (R.Base, c(24, 25, 28)),
        (R.AlternateBase, c(40, 41, 45)),
        (R.Text, c(228, 228, 232)),
        (R.Button, c(48, 49, 54)),
        (R.ButtonText, c(228, 228, 232)),
        (R.Highlight, c(64, 132, 255)),
        (R.HighlightedText, c(255, 255, 255)),
        (R.ToolTipBase, c(48, 49, 54)),
        (R.ToolTipText, c(228, 228, 232)),
        (R.PlaceholderText, c(130, 131, 138)),
    ]:
        p.setColor(role, col)
    for role in (R.WindowText, R.Text, R.ButtonText):
        p.setColor(QtGui.QPalette.Disabled, role, c(110, 111, 118))
    app.setPalette(p)
