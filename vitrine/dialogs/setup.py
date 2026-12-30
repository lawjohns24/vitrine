"""A prompt that has an AI agent set macbox up from its own documentation."""

import os
import shlex
import shutil

from PySide6 import QtCore, QtGui, QtWidgets

from .. import config, macboxvm
from ..host import terminal_argv
from ..theme import QSS
from ..widgets import hint


def setup_prompt(sound):
    """The prompt that asks an AI agent to set macbox up from the project's own documentation, and nothing else."""
    s = (
        f"Set up macbox on this machine: {config.MACBOX_URL}. Follow its AGENTS.md and ask me before changing the host.\n\n"
        "Rules:\n"
        "- Use the project's own documentation and commands (AGENTS.md, docs/setup.md). Do not improvise or substitute your own approach.\n"
        "- Ask me before any change to this machine: packages, groups, sysctl, udev rules, Docker.\n"
        "- Never ask for a password in chat and never put one on a command line. The Apple licence screens and the Apple Account are mine to click through.\n"
        "- Done means macbox status shows the VM running. Vitrine (the viewer) finds a macbox VM by itself, so there is nothing to attach.\n"
    )
    if sound:
        s += (
            f"- The one thing outside the documentation you may offer, last and only if I say yes: a local sound patch for macbox at {macboxvm.AUDIO_PATCH}. "
            "It is NOT supported by the macbox project, and you must say so when you offer it. Apply it with git apply from the macbox checkout; "
            "git checkout macbox undoes it. Sound is per VM: it only takes effect for a VM whose macbox config has MACBOX_AUDIO=on. Offer nothing else beyond the documentation.\n"
        )
    else:
        s += "- Do not add anything beyond what the documentation describes.\n"
    return s


class SetupDialog(QtWidgets.QDialog):
    """A prompt that has an AI agent set up the full macbox project from its own documentation."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Set up macbox")
        self.resize(760, 640)
        self.setStyleSheet(QSS)
        self.sound = QtWidgets.QCheckBox("Let the agent offer the optional sound patch (not supported by the macbox project)")
        self.prompt = QtWidgets.QPlainTextEdit(readOnly=True)
        self.sound.toggled.connect(lambda: self.prompt.setPlainText(setup_prompt(self.sound.isChecked())))
        copy, run, gh, close = (
            QtWidgets.QPushButton("Copy prompt"),
            QtWidgets.QPushButton("Run with Claude Code in a terminal"),
            QtWidgets.QPushButton("macbox on GitHub"),
            QtWidgets.QPushButton("Close"),
        )
        copy.clicked.connect(lambda: QtWidgets.QApplication.clipboard().setText(self.prompt.toPlainText()))
        run.clicked.connect(self.run_agent)
        run.setEnabled(bool(shutil.which("claude")) and terminal_argv("true") is not None)
        run.setToolTip("" if run.isEnabled() else "Needs the claude command and a terminal. Copy the prompt into any agent instead.")
        gh.clicked.connect(lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl(config.MACBOX_URL)))
        close.clicked.connect(self.accept)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 16)
        lay.setSpacing(14)
        lay.addWidget(QtWidgets.QLabel("Set up macbox", objectName="h1"))
        lay.addWidget(
            hint(
                "macbox gives a Linux machine a macOS VM with GPU acceleration, Xcode and iOS Simulators. Its setup is long and touches the host, "
                "so it is done by following the project's own documentation. Give this prompt to an AI agent (Claude Code, Codex...): it sets macbox up "
                "from the docs and asks before changing your machine. When macbox is running, Vitrine attaches the VM by itself."
            )
        )
        lay.addWidget(self.sound)
        lay.addWidget(self.prompt, 1)
        bar = QtWidgets.QHBoxLayout()
        for b in (copy, run, gh):
            bar.addWidget(b)
        bar.addStretch()
        bar.addWidget(close)
        lay.addLayout(bar)
        self.prompt.setPlainText(setup_prompt(False))

    def run_agent(self):
        os.makedirs(config.CACHE_DIR, exist_ok=True)
        f = os.path.join(config.CACHE_DIR, "setup-prompt.txt")
        with open(f, "w") as fh:
            fh.write(self.prompt.toPlainText())
        argv = terminal_argv(f'cd ~ && claude "$(cat {shlex.quote(f)})"; echo; read -rp "Press Enter to close" _')
        if argv:
            QtCore.QProcess.startDetached(argv[0], argv[1:])
