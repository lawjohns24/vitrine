"""The dialogs."""

from .add_vm import AddVmDialog
from .new_vm import MACOS_TYPE, NewVmDialog
from .scan_vms import ScanDialog
from .setup import setup_prompt, SetupDialog
from .sound import SoundPatchDialog

__all__ = ["AddVmDialog", "MACOS_TYPE", "NewVmDialog", "ScanDialog", "SetupDialog", "SoundPatchDialog", "setup_prompt"]
