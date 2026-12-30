"""The look: it follows the desktop's light or dark setting unless Settings says otherwise."""

from PySide6 import QtGui, QtWidgets

from ..qt import Q
from ..theme import style


class AppearanceMixin:
    """Draws the whole window in the chosen look, and again when the desktop switches."""

    def follow_desktop(self):
        QtWidgets.QApplication.instance().styleHints().colorSchemeChanged.connect(self._desktop_changed)

    def _desktop_changed(self, *_):
        if self.ui.get("theme", "system") == "system":
            self.apply_theme()

    def apply_theme(self):
        """The palette and style sheet change app-wide; the icons Vitrine draws itself are redrawn here."""
        style(QtWidgets.QApplication.instance(), self.ui.get("theme", "system"))
        for w in self.findChildren(QtGui.QAction) + self.findChildren(QtWidgets.QAbstractButton):
            if w.property("ikey"):
                w.setIcon(self._icon(w.property("ikey")))
        for i in range(self.nav.count()):
            self.nav.item(i).setIcon(self._icon(self.nav.item(i).data(Q.UserRole)))
        self.sidebar.set_rail(self.sidebar.rail)
        self.devstrip.update_from(self.devstrip.last)
        if self.detail.name in self.vms:
            self.detail.show_vm(self.vms[self.detail.name])
