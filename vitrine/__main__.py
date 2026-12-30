"""python -m vitrine"""

import sys

from PySide6 import QtWidgets

from .theme import style
from .window import Panel


def main(argv=None):
    app = QtWidgets.QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("vitrine")
    app.setApplicationDisplayName("Vitrine")
    style(app)
    window = Panel()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
