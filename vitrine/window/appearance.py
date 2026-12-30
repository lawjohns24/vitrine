"""The look: it follows the desktop's light or dark setting unless Settings says otherwise."""

from PySide6 import QtGui, QtWidgets

from ..qt import Q
from ..theme import MODES, style
from ..widgets import group, hint


class AppearanceMixin:
    """Draws the whole window in the chosen look, and again when the desktop switches."""

    def _build_appearance(self):
        """The Settings page."""
        self.theme_box = QtWidgets.QComboBox()
        self.theme_box.addItems(["Follow the system", "Light", "Dark"])  # in the order of theme.MODES
        self.theme_box.setCurrentIndex(MODES.index(self.ui.get("theme", "system")))
        self.theme_box.currentIndexChanged.connect(self._theme_picked)
        pg, lay = self._page("Appearance", "Light or dark. Changes apply at once.")
        lay.addWidget(
            group("Theme", ("Look", self.theme_box), hint("Follow the system uses your desktop's light or dark setting, and changes when it does."))
        )
        lay.addStretch()
        return pg

    def _theme_picked(self, i):
        self.remember("theme", MODES[i])
        self.apply_theme()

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
