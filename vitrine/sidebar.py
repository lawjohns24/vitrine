"""The sidebar listing every VM with its status light, and the message shown when none is selected."""

from PySide6 import QtCore, QtGui, QtWidgets

from .qt import Q
from .theme import light_color, QSS
from .vminfo import vm_kind
from .widgets import hint


class VmDelegate(QtWidgets.QStyledItemDelegate):
    def __init__(self, sidebar):
        super().__init__(sidebar)
        self.sb = sidebar

    def sizeHint(self, opt, idx):
        return QtCore.QSize(opt.rect.width(), 38)

    def paint(self, p, opt, idx):
        p.save()
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        r = opt.rect.adjusted(4, 2, -4, -2)
        sel, hov = bool(opt.state & QtWidgets.QStyle.State_Selected), bool(opt.state & QtWidgets.QStyle.State_MouseOver)
        p.setPen(Q.NoPen)
        if sel or hov:
            p.setBrush(QtGui.QColor("#2b4f8f" if sel else "#2a2b30"))
            p.drawRoundedRect(r, 7, 7)
        st = idx.data(Q.UserRole + 1)
        c = QtCore.QPointF(r.center().x() if self.sb.rail else r.left() + 17, r.center().y())
        col = light_color(st)
        if st == "pending":
            p.setBrush(Q.NoBrush)
            p.setPen(QtGui.QPen(col, 1.6))
            p.drawEllipse(c, 4.6, 4.6)
        else:
            p.setBrush(col)
            p.drawEllipse(c, 5.2, 5.2)
        if not self.sb.rail:
            p.setPen(QtGui.QColor("#f1f1f4" if sel else "#dcdce0"))
            f = p.font()
            f.setPointSizeF(f.pointSizeF() + 0.5)
            p.setFont(f)
            kind = idx.data(Q.UserRole + 2)
            kw = QtGui.QFontMetrics(p.font()).horizontalAdvance(kind) * 0.8 + 8
            text = QtGui.QFontMetrics(p.font()).elidedText(idx.data(Q.DisplayRole), Q.ElideRight, int(r.width() - 38 - kw))
            p.drawText(QtCore.QRectF(r.left() + 34, r.top(), r.width() - 38, r.height()), Q.AlignVCenter | Q.AlignLeft, text)
            f.setPointSizeF(f.pointSizeF() * 0.78)
            p.setFont(f)
            p.setPen(QtGui.QColor("#b8c4dc" if sel else "#7d7f88"))
            p.drawText(QtCore.QRectF(r.left(), r.top(), r.width() - 8, r.height()), Q.AlignVCenter | Q.AlignRight, kind)
        p.restore()


class Sidebar(QtWidgets.QFrame):
    """Every VM, each with a light: grey off, red suspended, green running. Full, a rail of just the lights, or hidden."""

    selected = QtCore.Signal(str)
    activated = QtCore.Signal(str)

    def __init__(self, panel):
        super().__init__()
        self.panel, self.states, self.rail = panel, {}, False
        self.setObjectName("sidebar")
        self.setStyleSheet(QSS + SIDEBAR_QSS)
        self.title = QtWidgets.QLabel("Virtual machines", objectName="sbtitle")
        self.collapse = QtWidgets.QToolButton(objectName="sbtool")
        self.collapse.clicked.connect(lambda: panel.set_sidebar("full" if self.rail else "rail"))
        self.filter = QtWidgets.QLineEdit(placeholderText="Search")
        self.filter.setClearButtonEnabled(True)
        self.filter.textChanged.connect(self.refresh)
        self.list = QtWidgets.QListWidget(objectName="vmlist")
        self.list.setItemDelegate(VmDelegate(self))
        self.list.setMouseTracking(True)
        self.list.setVerticalScrollBarPolicy(Q.ScrollBarAsNeeded)
        self.list.setHorizontalScrollBarPolicy(Q.ScrollBarAlwaysOff)
        self.list.setContextMenuPolicy(Q.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self.menu)
        self.list.itemClicked.connect(lambda it: self.selected.emit(it.data(Q.UserRole)))
        self.list.currentItemChanged.connect(
            lambda cur, _: cur is not None and not self.list.signalsBlocked() and self.selected.emit(cur.data(Q.UserRole))
        )
        self.list.itemDoubleClicked.connect(lambda it: self.activated.emit(it.data(Q.UserRole)))
        self.list.itemActivated.connect(lambda it: self.activated.emit(it.data(Q.UserRole)))
        B = lambda text, fn, tip: (lambda b: (b.clicked.connect(fn), b.setToolTip(tip), b)[2])(QtWidgets.QPushButton(text, objectName="sbbtn"))
        self.b_new, self.b_add, self.b_scan = (
            B("+  New VM...", panel.new_vm, "Install an OS, or add another macOS VM"),
            B("Add existing...", panel.add_vm, "Add a QEMU VM that is already set up"),
            B("Scan for VMs...", panel.scan_vms, "Find QEMU VMs already on this computer"),
        )
        self.plus = QtWidgets.QToolButton(objectName="sbtool")
        pm = QtWidgets.QMenu(self.plus)
        pm.addAction("New VM...", panel.new_vm)
        pm.addAction("Add existing...", panel.add_vm)
        pm.addAction("Scan for VMs...", panel.scan_vms)
        self.plus.setMenu(pm)
        self.plus.setPopupMode(QtWidgets.QToolButton.InstantPopup)
        self.plus.setToolTip("New VM, add existing, scan")
        top = QtWidgets.QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.addWidget(self.title, 1)
        top.addWidget(self.collapse)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(8, 10, 8, 10)
        lay.setSpacing(8)
        lay.addLayout(top)
        lay.addWidget(self.filter)
        lay.addWidget(self.list, 1)
        lay.addWidget(self.plus, 0, Q.AlignHCenter)
        for b in (self.b_new, self.b_add, self.b_scan):
            lay.addWidget(b)
        self.set_rail(False)

    def set_rail(self, rail):
        self.rail = rail
        self.collapse.setIcon(self.panel._icon("chev_r" if rail else "chev_l"))
        self.collapse.setToolTip("Show the VM names" if rail else "Collapse to the lights")
        for w in (self.title, self.filter, self.b_new, self.b_add, self.b_scan):
            w.setVisible(not rail)
        self.plus.setVisible(rail)
        self.plus.setIcon(self.panel._icon("plus"))
        self.layout().setContentsMargins(4 if rail else 8, 10, 4 if rail else 8, 10)
        self.refresh()

    def refresh(self, *_):
        keep = self.current()
        vms = self.panel.vms
        q = self.filter.text().strip().lower()
        names = [n for n in sorted(vms) if not q or q in n.lower() or q in vm_kind(vms[n]).lower()]
        self.list.blockSignals(True)
        self.list.clear()
        for n in names:
            vm = vms[n]
            st = "pending" if (vm.get("macbox") and not vm.get("created", True)) else self.states.get(n, "off")
            it = QtWidgets.QListWidgetItem(n)
            it.setData(Q.UserRole, n)
            it.setData(Q.UserRole + 1, st)
            it.setData(Q.UserRole + 2, vm_kind(vm))
            words = {
                "running": "running",
                "paused": "suspended",
                "suspended": "suspended",
                "off": "off",
                "busy": "running",
                "pending": "setup pending",
            }.get(st, st)
            it.setToolTip(f"{n}: {words}")
            it.setSizeHint(QtCore.QSize(10, 38))
            self.list.addItem(it)
            if n == keep:
                self.list.setCurrentItem(it)
        self.list.blockSignals(False)
        self.list.viewport().update()

    def set_states(self, states):
        self.states.update(states)
        self.refresh()

    def names(self):
        return [self.list.item(i).data(Q.UserRole) for i in range(self.list.count())]

    def state_of(self, name):
        for i in range(self.list.count()):
            if self.list.item(i).data(Q.UserRole) == name:
                return self.list.item(i).data(Q.UserRole + 1)

    def current(self):
        it = self.list.currentItem()
        return it.data(Q.UserRole) if it else None

    def select(self, name):
        """Show a VM as selected without announcing it."""
        self.list.blockSignals(True)
        self.list.clearSelection()
        for i in range(self.list.count()):
            if self.list.item(i).data(Q.UserRole) == name:
                self.list.setCurrentRow(i)
                break
        else:
            self.list.setCurrentItem(None)
        self.list.blockSignals(False)
        self.list.viewport().update()

    def menu(self, pos):
        it = self.list.itemAt(pos)
        if not it:
            return
        n = it.data(Q.UserRole)
        vm = self.panel.vms[n]
        m = QtWidgets.QMenu(self)
        m.addAction("Setup and notes", lambda: self.selected.emit(n))
        m.addAction("Open the screen", lambda: self.activated.emit(n))
        if vm.get("macbox"):
            m.addAction("Install macOS / next step in a terminal...", lambda: self.panel.continue_macbox(n))
        m.addSeparator()
        m.addAction("Remove...", lambda: self.panel.remove_named(n))
        m.exec(self.list.viewport().mapToGlobal(pos))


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


class MessagePage(QtWidgets.QWidget):
    """Shown when no VM is selected: pick one, or make one."""

    def __init__(self, panel):
        super().__init__()
        self.setStyleSheet(QSS)
        self.title = QtWidgets.QLabel("", objectName="h1", alignment=Q.AlignCenter)
        self.sub = hint("")
        self.sub.setAlignment(Q.AlignCenter)
        col = QtWidgets.QVBoxLayout()
        col.setSpacing(14)
        col.addWidget(self.title)
        col.addWidget(self.sub)
        row = QtWidgets.QHBoxLayout()
        for text, fn, primary in (
            ("New VM...", panel.new_vm, True),
            ("Add existing...", panel.add_vm, False),
            ("Scan for VMs...", panel.scan_vms, False),
        ):
            b = QtWidgets.QPushButton(text)
            if primary:
                b.setObjectName("primary")
            b.clicked.connect(fn)
            row.addWidget(b)
        col.addLayout(row)
        box = QtWidgets.QWidget()
        box.setLayout(col)
        box.setMaximumWidth(520)
        lay = QtWidgets.QHBoxLayout(self)
        lay.addStretch()
        lay.addWidget(box)
        lay.addStretch()

    def update_for(self, has_vms):
        self.title.setText("Select a virtual machine" if has_vms else "No virtual machines yet")
        self.sub.setText(
            "Pick one in the sidebar to see its setup and notes, double-click it to open its screen, or make a new one."
            if has_vms
            else "Install an OS, add a QEMU VM that is already set up, or scan this computer for ones that are. Any macbox macOS VM is listed by itself."
        )
