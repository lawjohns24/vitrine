"""Things that belong to this computer rather than to a VM."""

import shutil


def terminal_argv(inner):
    """A terminal running 'bash -lc inner', or None."""
    for t, pre in (("gnome-terminal", ["--"]), ("x-terminal-emulator", ["-e"]), ("xterm", ["-e"])):
        if shutil.which(t):
            return [t, *pre, "bash", "-lc", inner]
    return None
