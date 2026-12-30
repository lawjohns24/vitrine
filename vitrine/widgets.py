"""Small helpers shared by the windows and dialogs."""

from PySide6 import QtWidgets

from .qt import Q


def hrow(*ws):
    w = QtWidgets.QWidget()
    h = QtWidgets.QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    for x in ws:
        h.addWidget(x)
    return w


def hint(text):
    return QtWidgets.QLabel(text, objectName="hint", wordWrap=True)


def group(title, *rows):
    g = QtWidgets.QGroupBox(title)
    f = QtWidgets.QFormLayout(g)
    f.setHorizontalSpacing(20)
    f.setVerticalSpacing(12)
    f.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
    for r in rows:
        f.addRow(*r) if isinstance(r, tuple) else f.addRow(r)
    return g


def scroll_body(dialog, margins=(28, 24, 28, 12)):
    """A dialog whose content scrolls when the window is small: (outer layout for the fixed footer, layout for the scrolling body, the scroll area)."""
    outer = QtWidgets.QVBoxLayout(dialog)
    outer.setContentsMargins(0, 0, 0, 14)
    outer.setSpacing(8)
    sa = QtWidgets.QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QtWidgets.QFrame.NoFrame)
    sa.setHorizontalScrollBarPolicy(Q.ScrollBarAlwaysOff)
    body = QtWidgets.QWidget()
    lay = QtWidgets.QVBoxLayout(body)
    lay.setContentsMargins(*margins)
    lay.setSpacing(12)
    sa.setWidget(body)
    outer.addWidget(sa, 1)
    return outer, lay, sa


def fit_dialog(dialog, sa, footer=140):
    """Open at the size the content wants, but never taller than the screen: the rest scrolls."""
    avail = QtWidgets.QApplication.primaryScreen().availableGeometry().height() - 70
    want = sa.widget().sizeHint().height() + footer
    dialog.resize(dialog.width(), min(max(dialog.height(), want), avail))
