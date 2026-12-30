"""The look: dark or light (the desktop's choice unless Settings says otherwise), the style sheet, drawn icons, status colours."""

import re

from PySide6 import QtCore, QtGui

MODES = ("system", "light", "dark")
scheme = "dark"  # what is drawn now
_system_palette = None  # the desktop's own palette, kept from before Vitrine sets its own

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


SIDEBAR_QSS = """
QFrame#sidebar { background: #1a1b1e; border: none; border-right: 1px solid #2b2c30; }
QLabel#sbtitle { color: #aeb0b9; font-weight: 600; padding-left: 4px; }
QListWidget#vmlist { background: transparent; border: none; outline: 0; padding: 0; }
QToolButton#sbtool { background: transparent; border: none; border-radius: 7px; padding: 5px; }
QToolButton#sbtool:hover { background: #2a2b30; }
QToolButton#sbtool::menu-indicator { image: none; }
QPushButton#sbbtn { text-align: left; background: transparent; border: none; border-radius: 7px; padding: 8px 10px; color: #c9cad0; }
QPushButton#sbbtn:hover { background: #2a2b30; }
"""

QSS_BAR = """
QFrame#quickbar { background: rgba(30, 31, 35, 238); border: 1px solid #4a4b52; border-radius: 12px; }
QFrame#quickbar QToolButton { background: transparent; border: none; border-radius: 8px; padding: 0; }
QFrame#quickbar QToolButton:hover { background: #3a3b42; }
QFrame#quickbar QToolButton:pressed { background: #474850; }
QFrame#quickbar QToolButton:checked { background: #2d4f8f; }
QFrame#quickbar QToolButton::menu-indicator { image: none; width: 0; }
QFrame#qsep { background: #4a4b52; border: none; }
"""

# The sheets above are written in the dark colours. Light swaps each one for the colour here; every colour in the code must be listed (tests/ui_theme.py).
TO_LIGHT = {
    "#202124": "#f4f5f7", "#1a1b1e": "#e9eaee", "#26272b": "#ffffff", "#17181b": "#ffffff", "#1c1d20": "#f3f4f6",
    "#2a2b30": "#dcdee4", "#2a2b2f": "#ebecef", "#34353b": "#e6e7eb", "#3d3e45": "#dadce2", "#2a3447": "#d3e0fa",
    "#2b4f8f": "#c5d8fa", "#2d4f8f": "#c5d8fa", "#34353a": "#d3d5db", "#3a3b41": "#c4c6ce", "#45464d": "#b9bcc5",
    "#2b2c30": "#d3d5db", "#2c2d32": "#e3e4e8", "#4a4b52": "#b4b7c0", "#5b5c64": "#9a9da8", "#6b6c73": "#8b8e98",
    "#3a3b42": "#d9dbe1", "#474850": "#cbced6", "#f1f1f4": "#1b1c20", "#e4e4e8": "#26272c", "#dcdce0": "#2b2c31",
    "#d0d1d6": "#33343a", "#c9cad0": "#3d3e45", "#aeb0b9": "#5a5c66", "#8f919a": "#6b6d77", "#7d7f88": "#70727c",
    "#6d6e75": "#9a9ca5", "#b8c4dc": "#2f4a85", "#4cc38a": "#1f9d63", "#3a78e8": "#3a78e8", "#4a86f0": "#4a86f0",
    "#e5534b": "#e5534b", "rgba(30, 31, 35, 238)": "rgba(250, 250, 252, 238)",
}  # fmt: skip
_SWAP = re.compile("|".join(re.escape(k) for k in TO_LIGHT))


def _dye(text):
    return _SWAP.sub(lambda m: TO_LIGHT[m[0]], text) if scheme == "light" else text


def tint(color):
    """A colour written in the dark look, as it is drawn now."""
    return QtGui.QColor(_dye(color))


def qss():
    return _dye(QSS + SIDEBAR_QSS + QSS_BAR)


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
    elif key == "theme":  # half-filled disc
        p.drawEllipse(F(8, 8), 5.5, 5.5)
        p.setBrush(B)
        p.drawChord(R(2.5, 2.5, 11, 11), 90 * 16, 180 * 16)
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


STATES = {
    "running": "#4cc38a",
    "paused": "#e5534b",
    "suspended": "#e5534b",
    "guest-panicked": "#e5534b",
    "busy": "#4cc38a",
}  # grey is everything else: off


def light_color(state):
    return tint(STATES.get(state, "#6d6e75"))


# role: (dark, light)
PALETTE = {
    "Window": ((32, 33, 36), (244, 245, 247)),
    "WindowText": ((228, 228, 232), (38, 39, 44)),
    "Base": ((24, 25, 28), (255, 255, 255)),
    "AlternateBase": ((40, 41, 45), (243, 244, 246)),
    "Text": ((228, 228, 232), (38, 39, 44)),
    "Button": ((48, 49, 54), (230, 231, 235)),
    "ButtonText": ((228, 228, 232), (38, 39, 44)),
    "Highlight": ((64, 132, 255), (64, 132, 255)),
    "HighlightedText": ((255, 255, 255), (255, 255, 255)),
    "ToolTipBase": ((48, 49, 54), (250, 250, 252)),
    "ToolTipText": ((228, 228, 232), (38, 39, 44)),
    "PlaceholderText": ((130, 131, 138), (120, 122, 130)),
}
DISABLED_TEXT = ((110, 111, 118), (150, 152, 160))


def system_scheme(app):
    """The desktop's choice. Qt reads it from the portal, GTK or KDE; when it can't, judge by the palette the desktop gave."""
    cs = app.styleHints().colorScheme()
    if cs != QtCore.Qt.ColorScheme.Unknown:
        return "dark" if cs == QtCore.Qt.ColorScheme.Dark else "light"
    return "dark" if _system_palette.color(QtGui.QPalette.Window).lightness() < 128 else "light"


def style(app, mode="system"):
    """Draw in "light" or "dark"; anything else follows the desktop. Returns the look in use."""
    global scheme, _system_palette
    if _system_palette is None:
        _system_palette = app.palette()
    scheme = mode if mode in ("light", "dark") else system_scheme(app)
    i = scheme == "light"
    if app.style().objectName() != "fusion":
        app.setStyle("Fusion")
    p, c, R = QtGui.QPalette(), QtGui.QColor, QtGui.QPalette.ColorRole
    for role, pair in PALETTE.items():
        p.setColor(getattr(R, role), c(*pair[i]))
    for role in (R.WindowText, R.Text, R.ButtonText):
        p.setColor(QtGui.QPalette.Disabled, role, c(*DISABLED_TEXT[i]))
    app.setPalette(p)
    app.setStyleSheet(qss())
    return scheme
