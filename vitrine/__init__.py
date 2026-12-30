"""Vitrine: install, view and control QEMU virtual machines."""

from ._version import __version__
from .dialogs import AddVmDialog, MACOS_TYPE, NewVmDialog, ScanDialog, setup_prompt, SetupDialog, SoundPatchDialog
from .host import terminal_argv
from .qmp import Offline, Qmp, read_ppm
from .quickbar import QuickBar
from .sidebar import MessagePage, Sidebar
from .theme import light_color, style
from .vminfo import describe_vm, vm_kind
from .window import Panel

__all__ = [
    "__version__",
    "MACOS_TYPE",
    "AddVmDialog",
    "MessagePage",
    "NewVmDialog",
    "Offline",
    "Panel",
    "Qmp",
    "QuickBar",
    "ScanDialog",
    "SetupDialog",
    "Sidebar",
    "SoundPatchDialog",
    "describe_vm",
    "light_color",
    "read_ppm",
    "setup_prompt",
    "style",
    "terminal_argv",
    "vm_kind",
]
