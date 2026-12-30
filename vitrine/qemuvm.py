"""Create QEMU VMs for Vitrine: a folder with a disk, firmware, a run.sh and the config entry Vitrine lists.

Pure functions (no Qt): plan() builds the run.sh and the entry, create() writes it. x86_64 and i386 are complete;
aarch64, arm and riscv64 are generated the same way but need their UEFI firmware installed (marked experimental).
"""

import json
import os
import platform
import re
import shlex
import shutil
import socket
import subprocess

from .host import install_hint

HOST = platform.machine()
PRESETS = {  # what the guest needs to install without extra drivers (SATA + e1000e for Windows; virtio for Linux)
    "Linux": dict(disk="virtio", net="virtio-net-pci", ram=4096, cpus=2, disk_gb=32, uefi=False, tpm=False),
    "Windows 11": dict(disk="ahci", net="e1000e", ram=8192, cpus=4, disk_gb=64, uefi=True, tpm=True),
    "Windows 10": dict(disk="ahci", net="e1000e", ram=4096, cpus=4, disk_gb=64, uefi=False, tpm=False),
    "BSD / other": dict(disk="ahci", net="e1000e", ram=2048, cpus=2, disk_gb=20, uefi=False, tpm=False),
}
ARCHES = {  # arch: (binary, machine, gpu, firmware needed for UEFI, complete)
    "x86_64": ("qemu-system-x86_64", "q35", ["-vga", "std"], True),
    "i386": ("qemu-system-i386", "pc", ["-vga", "std"], True),
    "aarch64": ("qemu-system-aarch64", "virt,gic-version=max", ["-device", "virtio-gpu-pci"], False),
    "arm": ("qemu-system-arm", "virt", ["-device", "virtio-gpu-pci"], False),
    "riscv64": ("qemu-system-riscv64", "virt", ["-device", "virtio-gpu-pci"], False),
}
OVMF = [
    ("/usr/share/OVMF/OVMF_CODE_4M.fd", "/usr/share/OVMF/OVMF_VARS_4M.fd"),
    ("/usr/share/OVMF/OVMF_CODE.fd", "/usr/share/OVMF/OVMF_VARS.fd"),
    ("/usr/share/edk2/ovmf/OVMF_CODE.fd", "/usr/share/edk2/ovmf/OVMF_VARS.fd"),
    ("/usr/share/edk2-ovmf/x64/OVMF_CODE.fd", "/usr/share/edk2-ovmf/x64/OVMF_VARS.fd"),
    ("/usr/share/edk2/x64/OVMF_CODE.4m.fd", "/usr/share/edk2/x64/OVMF_VARS.4m.fd"),  # Arch
    ("/usr/share/edk2/x64/OVMF_CODE.fd", "/usr/share/edk2/x64/OVMF_VARS.fd"),
]
AAVMF = [
    ("/usr/share/AAVMF/AAVMF_CODE.fd", "/usr/share/AAVMF/AAVMF_VARS.fd"),
    ("/usr/share/edk2/aarch64/QEMU_EFI-pflash.raw", "/usr/share/edk2/aarch64/vars-template-pflash.raw"),
]


def arches():
    """Installed guest architectures: [(arch, experimental)]"""
    return [(a, not v[3]) for a, v in ARCHES.items() if qemu_binary(a)]


QEMU_KEYS = {"x86_64": "qemu-x86", "i386": "qemu-x86", "aarch64": "qemu-aarch64", "arm": "qemu-arm", "riscv64": "qemu-riscv64"}
RHEL_KVM = "/usr/libexec/qemu-kvm"  # Red Hat Enterprise Linux and its rebuilds ship x86 QEMU under this name, off the PATH


def qemu_binary(arch):
    """What runs a guest of this architecture: its qemu-system-* on the PATH, or Red Hat's qemu-kvm for x86. None if neither is installed."""
    name = ARCHES[arch][0]
    if shutil.which(name):
        return name
    return RHEL_KVM if arch in ("x86_64", "i386") and os.access(RHEL_KVM, os.X_OK) else None


def uefi_firmware(arch):
    return next(
        ((c, v) for c, v in (OVMF if arch in ("x86_64", "i386") else AAVMF if arch == "aarch64" else []) if os.path.exists(c) and os.path.exists(v)),
        None,
    )


def kvm_ok(arch):
    host_ok = {"x86_64": ("x86_64",), "i386": ("x86_64", "i686"), "aarch64": ("aarch64",), "arm": ("aarch64", "armv7l"), "riscv64": ("riscv64",)}[
        arch
    ]
    return HOST in host_ok and os.access("/dev/kvm", os.R_OK | os.W_OK)


def free_port(start=2200):
    for p in range(start, start + 200):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", p)) != 0:
                return p
    return start


def problems(spec):
    """(blocking, warnings) for a spec"""
    block, warn = [], []
    arch = spec["arch"]
    if not re.fullmatch(r"[A-Za-z0-9._-]+", spec["name"]):
        block.append("The name may use letters, digits, dot, dash and underscore.")
    if arch not in dict(arches()):
        block.append(f"qemu-system-{arch} is not installed ({install_hint(QEMU_KEYS[arch])}).")
    if not shutil.which("qemu-img") and spec["disk_mode"] == "new":
        block.append(f"qemu-img is not installed ({install_hint('qemu-img')}).")
    if spec["disk_mode"] == "existing" and not os.path.isfile(spec.get("disk_path", "")):
        block.append("Choose the existing disk image.")
    if spec.get("iso") and not os.path.isfile(spec["iso"]):
        block.append("The installer ISO is not there.")
    if spec["uefi"] and not uefi_firmware(arch):
        block.append(
            f"UEFI firmware is not installed ({install_hint('ovmf', *(['aavmf'] if arch == 'aarch64' else []))}); choose BIOS or install it."
        )
    if arch in ("aarch64", "arm", "riscv64") and not spec["uefi"] and arch != "riscv64":
        block.append(f"{arch} guests need UEFI firmware.")
    if spec.get("tpm") and not shutil.which("swtpm"):
        block.append(f"A TPM needs swtpm ({install_hint('swtpm')}). Windows 11 needs it; Windows 10 does not.")
    if not kvm_ok(arch):
        warn.append("No hardware acceleration (KVM) for this architecture on this machine: the guest runs emulated and will be slow.")
    if ARCHES[arch][3] is False:
        warn.append(f"{arch} guests are experimental in Vitrine: the command is generated but has not been tested on this machine.")
    if os.path.exists(os.path.join(spec["folder"], spec["name"])):
        block.append(f"{os.path.join(spec['folder'], spec['name'])} already exists.")
    return block, warn


def build_script(spec):
    arch = spec["arch"]
    binary, machine, gpu, _ = ARCHES[arch]
    binary = qemu_binary(arch) or binary
    x86 = arch in ("x86_64", "i386")
    q = shlex.quote
    kvm = kvm_ok(arch)
    a = [
        "-name",
        spec["name"],
        "-machine",
        f"{machine},accel={'kvm' if kvm else 'tcg'}",
        "-cpu",
        "host" if kvm else "max",
        "-smp",
        str(spec["cpus"]),
        "-m",
        str(spec["ram"]),
    ]
    fw = uefi_firmware(arch) if spec["uefi"] else None
    if fw:
        a += ["-drive", "if=pflash,format=raw,readonly=on,file=" + fw[0], "-drive", "if=pflash,format=raw,file=OVMF_VARS.fd"]
    if spec["disk_mode"] != "none":
        path = "disk.qcow2" if spec["disk_mode"] == "new" else spec["disk_path"]
        fmt = "qcow2" if spec["disk_mode"] == "new" else spec.get("disk_format", "raw")
        a += ["-drive", f"file={path},if=none,id=hd0,format={fmt}"]
        a += (
            ["-device", "virtio-blk-pci,drive=hd0,bootindex=2"]
            if spec["disk"] == "virtio" or not x86
            else ["-device", "ide-hd,drive=hd0,bus=ide.0,bootindex=2"]
        )
    if not x86:
        a += ["-device", "virtio-scsi-pci,id=scsi0"]
    a += ["-device", "@@CDDEV@@"]  # the install media drive: empty unless installer.iso exists
    hostfwd = f",hostfwd=tcp:127.0.0.1:{spec['ssh_port']}-:22" if spec.get("ssh_port") else ""
    a += ["-netdev", f"user,id=n0{hostfwd}", "-device", f"{spec['net'] if x86 else 'virtio-net-pci'},netdev=n0"]
    a += gpu + ["-device", "qemu-xhci", "-device", "usb-kbd", "-device", "usb-tablet"]
    if spec.get("sound") and x86:
        a += ["-audiodev", "pa,id=snd0", "-device", "ich9-intel-hda", "-device", "hda-duplex,audiodev=snd0"]
    if spec.get("tpm"):
        a += ["-chardev", "socket,id=chrtpm,path=tpm/swtpm.sock", "-tpmdev", "emulator,id=tpm0,chardev=chrtpm", "-device", "tpm-tis,tpmdev=tpm0"]
    a += ["-qmp", "unix:qmp.sock,server=on,wait=off", "-display", "none", "-daemonize", "-pidfile", "qemu.pid"]
    s = [
        "#!/bin/sh",
        "# Written by vitrine. Edit freely: Vitrine only runs it. installer.iso (a link Vitrine manages) is the install media; remove it to boot the disk.",
        'cd "$(dirname "$0")" || exit 1',
        '[ -s qemu.pid ] && kill -0 "$(cat qemu.pid)" 2>/dev/null && exit 0     # already running',
        "rm -f qmp.sock",
    ]
    if spec.get("tpm"):
        s += ["mkdir -p tpm", "swtpm socket --tpm2 --tpmstate dir=tpm --ctrl type=unixio,path=tpm/swtpm.sock --terminate --daemon"]
    cdbase = "ide-cd,bus=ide.1,id=cdrom0,bootindex=1" if x86 else "scsi-cd,bus=scsi0.0,id=cdrom0,bootindex=1"
    s += [
        'ISO=""',
        f'CDDEV="{cdbase}"',
        'if [ -e installer.iso ]; then ISO="-drive file=installer.iso,media=cdrom,if=none,id=cd0,readonly=on,format=raw"; CDDEV="$CDDEV,drive=cd0"; fi',
    ]
    cmdline = " ".join('"$CDDEV"' if x == "@@CDDEV@@" else q(x) for x in a)
    s += [f"exec {q(binary)} $ISO \\", "  " + cmdline]
    return "\n".join(s) + "\n"


def plan(spec):
    d = os.path.join(spec["folder"], spec["name"])
    entry = {
        "qmp": os.path.join(d, "qmp.sock"),
        "frame_dir": d,
        "start": f"sh {shlex.quote(os.path.join(d, 'run.sh'))}",
        "iso_link": os.path.join(d, "installer.iso"),
    }
    return build_script(spec), entry


def create(spec):
    """Write the VM folder. Returns (name, config entry). Raises ValueError with the reason when it cannot."""
    block, _ = problems(spec)
    if block:
        raise ValueError(" ".join(block))
    d = os.path.join(spec["folder"], spec["name"])
    os.makedirs(d)
    try:
        script, entry = plan(spec)
        if spec["disk_mode"] == "existing":
            info = subprocess.run(["qemu-img", "info", "--output=json", spec["disk_path"]], capture_output=True, text=True)
            spec = {**spec, "disk_format": json.loads(info.stdout).get("format", "raw") if info.returncode == 0 else "raw"}
            script, entry = plan(spec)
        if spec["disk_mode"] == "new":
            r = subprocess.run(
                ["qemu-img", "create", "-f", "qcow2", os.path.join(d, "disk.qcow2"), f"{spec['disk_gb']}G"], capture_output=True, text=True
            )
            if r.returncode != 0:
                raise ValueError("qemu-img: " + (r.stderr or r.stdout).strip())
        fw = uefi_firmware(spec["arch"]) if spec["uefi"] else None
        if fw:
            shutil.copy(fw[1], os.path.join(d, "OVMF_VARS.fd"))
        if spec.get("iso"):
            os.symlink(spec["iso"], os.path.join(d, "installer.iso"))
        with open(os.path.join(d, "run.sh"), "w") as f:
            f.write(script)
        os.chmod(os.path.join(d, "run.sh"), 0o700)
        with open(os.path.join(d, "vitrine-vm.json"), "w") as f:
            json.dump({k: v for k, v in spec.items()}, f, indent=2)
    except Exception:
        shutil.rmtree(d, ignore_errors=True)
        raise
    return spec["name"], entry
