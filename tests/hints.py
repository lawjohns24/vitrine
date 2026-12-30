"""Install hints and QEMU lookup for Debian, Fedora, Red Hat rebuilds and Arch, with the system faked. Usage: hints.py SCRATCHDIR"""

import sys, os, json

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from vitrine import host, qemuvm

res = {}


def ok(name, cond, extra=""):
    res[name] = bool(cond) or f"FAIL {extra}"


def system(tools, osid=""):
    host.shutil.which = lambda c: ("/usr/bin/" + c) if c in tools else None
    host.os_id = lambda: osid
    qemuvm.shutil.which = host.shutil.which


tools = {"apt": ["apt-get"], "dnf": ["dnf"], "yum": ["yum"], "pacman": ["pacman"], "none": []}
system(tools["apt"], "ubuntu")
ok(
    "apt",
    host.install_hint("qemu-x86", "qemu-img", "ovmf", "swtpm") == "sudo apt install qemu-system-x86 qemu-utils ovmf swtpm",
    host.install_hint("qemu-x86", "qemu-img", "ovmf", "swtpm"),
)
ok(
    "apt, riscv64 and aarch64 firmware",
    host.install_hint("qemu-riscv64") == "sudo apt install qemu-system-misc"
    and host.install_hint("ovmf", "aavmf") == "sudo apt install ovmf qemu-efi-aarch64",
)
system(tools["dnf"], "fedora")
ok(
    "Fedora",
    host.install_hint("qemu-x86", "qemu-img", "ovmf") == "sudo dnf install qemu-system-x86-core qemu-img edk2-ovmf",
    host.install_hint("qemu-x86", "qemu-img", "ovmf"),
)
system(tools["dnf"], "rocky")
ok("Rocky has qemu-kvm, not qemu-system-x86-core", host.install_hint("qemu-x86") == "sudo dnf install qemu-kvm", host.install_hint("qemu-x86"))
system(tools["dnf"], "nobara")
ok("a Fedora derivative with its own ID keeps the Fedora name", host.install_hint("qemu-x86") == "sudo dnf install qemu-system-x86-core")
system(tools["yum"], "centos")
ok("yum", host.install_hint("qemu-img") == "sudo yum install qemu-img")
system(tools["pacman"], "arch")
ok(
    "Arch",
    host.install_hint("qemu-x86", "qemu-img", "ovmf", "aavmf") == "sudo pacman -S qemu-system-x86 qemu-img edk2-ovmf edk2-aarch64",
    host.install_hint("qemu-x86", "qemu-img", "ovmf", "aavmf"),
)
system(tools["none"])
ok("an unknown package manager gets a sentence, not a wrong command", host.install_hint("qemu-img") == "install it with your package manager")
# the messages the New VM dialog shows
spec = dict(name="t", arch="x86_64", disk_mode="new", uefi=True, tpm=True, iso="", folder="/nonexistent-vitrine-test")
system(tools["pacman"], "arch")
b, _ = qemuvm.problems(spec)
txt = " ".join(b)
ok(
    "New VM names the Arch commands",
    "sudo pacman -S qemu-system-x86" in txt and "sudo pacman -S qemu-img" in txt and "sudo pacman -S swtpm" in txt,
    txt,
)
system(tools["dnf"], "rocky")
b, _ = qemuvm.problems(spec)
ok("... and the Rocky ones", "sudo dnf install qemu-kvm" in " ".join(b), b)
# Red Hat's qemu-kvm stands in for qemu-system-x86_64
real_access = os.access
qemuvm.os.access = lambda p, m: True if p == qemuvm.RHEL_KVM else real_access(p, m)
system(tools["dnf"], "rocky")
ok("qemu-kvm is found for x86 guests", qemuvm.qemu_binary("x86_64") == qemuvm.RHEL_KVM and ("x86_64", False) in qemuvm.arches())
ok("... but not for other architectures", qemuvm.qemu_binary("aarch64") is None)
system(["qemu-system-x86_64"] + tools["dnf"])
ok("a real qemu-system-x86_64 wins, and run.sh keeps its plain name", qemuvm.qemu_binary("x86_64") == "qemu-system-x86_64")
qemuvm.os.access = real_access
ok("the Arch firmware path is searched", ("/usr/share/edk2/x64/OVMF_CODE.4m.fd", "/usr/share/edk2/x64/OVMF_VARS.4m.fd") in qemuvm.OVMF)
bad = [k for k, v in res.items() if v is False or (isinstance(v, str) and v.startswith("FAIL"))]
print(json.dumps(res, indent=1))
print("FAILED:", bad or "none")
