"""Things that belong to this computer rather than to a VM."""

import shutil


def terminal_argv(inner):
    """A terminal running 'bash -lc inner', or None."""
    for t, pre in (("gnome-terminal", ["--"]), ("x-terminal-emulator", ["-e"]), ("xterm", ["-e"])):
        if shutil.which(t):
            return [t, *pre, "bash", "-lc", inner]
    return None


# what to install, by package manager (setup.sh keeps the same table for its own checks)
PACKAGES = {
    "qemu-x86": {"apt": "qemu-system-x86", "dnf": "qemu-system-x86-core", "pacman": "qemu-system-x86"},
    "qemu-aarch64": {"apt": "qemu-system-arm", "dnf": "qemu-system-aarch64-core", "pacman": "qemu-system-aarch64"},
    "qemu-arm": {"apt": "qemu-system-arm", "dnf": "qemu-system-arm-core", "pacman": "qemu-system-arm"},
    "qemu-riscv64": {"apt": "qemu-system-misc", "dnf": "qemu-system-riscv-core", "pacman": "qemu-system-riscv"},
    "qemu-img": {"apt": "qemu-utils", "dnf": "qemu-img", "pacman": "qemu-img"},
    "ovmf": {"apt": "ovmf", "dnf": "edk2-ovmf", "pacman": "edk2-ovmf"},
    "aavmf": {"apt": "qemu-efi-aarch64", "dnf": "edk2-aarch64", "pacman": "edk2-aarch64"},
    "swtpm": {"apt": "swtpm", "dnf": "swtpm", "pacman": "swtpm"},
}
INSTALL = {"apt": "sudo apt install", "dnf": "sudo dnf install", "yum": "sudo yum install", "pacman": "sudo pacman -S"}


RHEL_IDS = ("rhel", "centos", "rocky", "almalinux", "ol")  # Red Hat Enterprise Linux and its rebuilds: QEMU is qemu-kvm there, unlike Fedora itself


def os_id():
    """The ID in /etc/os-release ('fedora', 'rocky', 'arch', ...), or ''. ID_LIKE is not used: Rocky lists fedora in it."""
    try:
        with open("/etc/os-release") as fh:
            for line in fh:
                if line.startswith("ID="):
                    return line.split("=", 1)[1].strip().strip("\"'").lower()
    except OSError:
        pass
    return ""


def package_manager():
    """'apt', 'dnf', 'yum' or 'pacman' for what this computer has, else None."""
    return next((name for cmd, name in (("apt-get", "apt"), ("dnf", "dnf"), ("yum", "yum"), ("pacman", "pacman")) if shutil.which(cmd)), None)


def install_hint(*what):
    """The command that installs these (keys of PACKAGES) here, or a plain sentence when the package manager is not one we know."""
    pm = package_manager()
    if not pm:
        return "install it with your package manager"
    table = "dnf" if pm == "yum" else pm
    names = ["qemu-kvm" if key == "qemu-x86" and table == "dnf" and os_id() in RHEL_IDS else PACKAGES[key][table] for key in what]
    return f"{INSTALL[pm]} {' '.join(dict.fromkeys(names))}"
