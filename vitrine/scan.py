"""Find QEMU VMs already on this machine, for Vitrine to import. Pure functions (no Qt).

Sources: running QEMU processes that have a QMP socket, run scripts that start QEMU with -qmp, VM folders Vitrine made,
disk images (qcow2, vmdk, vdi, vhdx, vhd), and libvirt domains (their disks) when virsh is installed.
"""

import glob
import json
import os
import re
import shlex
import shutil
import subprocess
import xml.etree.ElementTree as ET

HOME = os.path.expanduser("~")
RUNTIME = os.environ.get("XDG_RUNTIME_DIR") or os.path.join(HOME, ".cache", "vitrine")  # a per-user folder, never a shared /tmp
VM_DIRS = [
    HOME + "/VMs",
    HOME + "/vms",
    HOME + "/qemu",
    HOME + "/QEMU",
    HOME + "/.local/share/gnome-boxes/images",
    HOME + "/.local/share/libvirt/images",
    HOME + "/VirtualBox VMs",
    HOME + "/.local/share/quickemu",
    HOME + "/Downloads",
    HOME + "/Documents",
    "/var/lib/libvirt/images",
]
DISK_EXT = (".qcow2", ".vmdk", ".vdi", ".vhdx", ".vhd")


def _walk(root, depth):
    root = os.path.expanduser(root)
    if not os.path.isdir(root):
        return
    base = root.rstrip("/").count("/")
    for d, dirs, files in os.walk(root, followlinks=False):
        if d.count("/") - base >= depth:
            dirs[:] = []
        dirs[:] = [x for x in dirs if not x.startswith(".") and x not in ("node_modules", "__pycache__")]
        yield d, dirs, files


def qmp_path_from_args(args):
    """The unix socket path of a QEMU command line's QMP monitor, or ''"""
    for i, a in enumerate(args):
        if a == "-qmp" and i + 1 < len(args):
            m = re.match(r"unix:([^,]+)", args[i + 1])
            if m:
                return m[1]
        if a == "-chardev" and i + 1 < len(args) and "socket" in args[i + 1] and "server" in args[i + 1]:
            ch = dict(kv.split("=", 1) for kv in args[i + 1].split(",") if "=" in kv)
            if (
                ch.get("id")
                and any(args[j] == "-mon" and f"chardev={ch['id']}" in args[j + 1] and "mode=control" in args[j + 1] for j in range(len(args) - 1))
                and ch.get("path")
            ):
                return ch["path"]
    return ""


def running_qemu():
    out = []
    for p in glob.glob("/proc/[0-9]*"):
        try:
            exe = os.path.basename(os.readlink(p + "/exe"))
            if not exe.startswith("qemu-system"):
                continue
            args = open(p + "/cmdline", "rb").read().decode(errors="replace").split("\0")[1:]
            if os.stat(p).st_uid != os.getuid():
                continue
        except OSError:
            continue
        q = qmp_path_from_args(args)
        if not q:
            continue
        name = next((args[i + 1].split(",")[0] for i, a in enumerate(args[:-1]) if a == "-name"), os.path.basename(os.path.dirname(q)) or "qemu")
        mem = next((args[i + 1] for i, a in enumerate(args[:-1]) if a == "-m"), "")
        out.append(
            {
                "kind": "running",
                "name": re.sub(r"[^A-Za-z0-9._-]", "-", name.replace("guest=", "")),
                "detail": f"running {exe}, pid {os.path.basename(p)}, QMP {q}" + (f", {mem} MB" if mem else ""),
                "entry": {"qmp": q, "frame_dir": os.path.dirname(q) if os.access(os.path.dirname(q), os.W_OK) else RUNTIME},
            }
        )
    return out


def run_scripts(dirs=None, depth=3):
    out = []
    for r in dirs or VM_DIRS:
        for d, _, files in _walk(r, depth):
            for f in files:
                if not f.endswith((".sh", ".bash", ".command")):
                    continue
                path = os.path.join(d, f)
                try:
                    if os.path.getsize(path) > 40000:
                        continue
                    text = open(path, errors="replace").read()
                except OSError:
                    continue
                if "qemu-system" not in text or "-qmp" not in text:
                    continue
                try:
                    args = shlex.split(text.replace("\\\n", " "), comments=True)
                except ValueError:
                    continue
                q = qmp_path_from_args(args)
                if not q:
                    continue
                if not os.path.isabs(q):
                    q = os.path.join(d, q)  # scripts that cd to their own folder first
                name = next((a.split(",")[0] for i, a in enumerate(args[:-1]) if args[i] == "-name" for a in [args[i + 1]]), os.path.basename(d))
                out.append(
                    {
                        "kind": "script",
                        "name": re.sub(r"[^A-Za-z0-9._-]", "-", name),
                        "detail": f"script {path}",
                        "script": path,
                        "entry": {"qmp": q, "frame_dir": os.path.dirname(q), "start": "sh " + shlex.quote(path)},
                    }
                )
    return out


def vitrine_folders(dirs=None):
    out = []
    for r in dirs or [HOME + "/VMs"]:
        for d in sorted(glob.glob(os.path.join(os.path.expanduser(r), "*"))):
            if os.path.isfile(d + "/run.sh") and os.path.isfile(d + "/vitrine-vm.json"):
                out.append(
                    {
                        "kind": "vitrine",
                        "name": os.path.basename(d),
                        "detail": f"made by Vitrine, {d}",
                        "entry": {
                            "qmp": d + "/qmp.sock",
                            "frame_dir": d,
                            "start": f"sh {shlex.quote(d + '/run.sh')}",
                            "iso_link": d + "/installer.iso",
                        },
                    }
                )
    return out


def disk_images(dirs=None, depth=3):
    out, seen = [], set()
    for r in dirs or VM_DIRS:
        for d, _, files in _walk(r, depth):
            for f in files:
                path = os.path.join(d, f)
                if not f.lower().endswith(DISK_EXT) or path in seen or not os.access(path, os.R_OK):
                    continue
                seen.add(path)
                info = (
                    subprocess.run(["qemu-img", "info", "--output=json", path], capture_output=True, text=True) if shutil.which("qemu-img") else None
                )
                if info is None or info.returncode != 0:
                    continue
                j = json.loads(info.stdout)
                out.append(
                    {
                        "kind": "disk",
                        "name": re.sub(r"[^A-Za-z0-9._-]", "-", os.path.splitext(f)[0]),
                        "disk": path,
                        "format": j.get("format", "raw"),
                        "detail": f"disk image {path} ({j.get('format')}, {j.get('virtual-size', 0) // 2**30} GB)",
                    }
                )
    return out


def libvirt_domains():
    out = []
    if not shutil.which("virsh"):
        return out
    for uri in ("qemu:///session", "qemu:///system"):
        r = subprocess.run(["virsh", "-c", uri, "list", "--all", "--name"], capture_output=True, text=True, timeout=20)
        if r.returncode != 0:
            continue
        for name in [n for n in r.stdout.split("\n") if n.strip()]:
            x = subprocess.run(["virsh", "-c", uri, "dumpxml", name], capture_output=True, text=True, timeout=20)
            if x.returncode != 0:
                continue
            if "<!DOCTYPE" in x.stdout or "<!ENTITY" in x.stdout:  # a libvirt domain never has these; refuse entity tricks outright
                continue
            try:
                # local virsh output, and DOCTYPE and ENTITY were refused above
                root = ET.fromstring(x.stdout)  # nosec B314
            except ET.ParseError:
                continue
            mem = root.findtext("memory") or "0"
            mem_mb = int(mem) // 1024 if root.find("memory").get("unit", "KiB") == "KiB" else int(mem)
            disks = [s.get("file") for s in root.findall("./devices/disk[@device='disk']/source") if s.get("file")]
            arch = (root.find("./os/type").get("arch") if root.find("./os/type") is not None else "x86_64") or "x86_64"
            uefi = root.find("./os").get("firmware") == "efi" or root.find("./os/loader") is not None
            out.append(
                {
                    "kind": "libvirt",
                    "name": re.sub(r"[^A-Za-z0-9._-]", "-", name),
                    "disk": disks[0] if disks else "",
                    "ram": mem_mb,
                    "cpus": int(root.findtext("vcpu") or 1),
                    "arch": arch,
                    "uefi": uefi,
                    "detail": f"libvirt {uri}: {name}, {mem_mb} MB, {root.findtext('vcpu')} CPU(s), disk {disks[0] if disks else '(none)'}",
                }
            )
    return out


def scan(known_qmp=(), known_disks=()):
    """Everything importable that is not already listed (by QMP socket path or disk path)."""
    found = (
        vitrine_folders() + running_qemu() + run_scripts() + libvirt_domains() + disk_images()
    )  # libvirt before bare disks: it knows the memory, CPUs and firmware
    out, taken = [], set()
    for c in found:
        key = c.get("entry", {}).get("qmp") or c.get("disk")
        if not key or key in known_qmp or key in known_disks or key in taken:
            continue
        if c["kind"] == "disk" and any(key == (x.get("disk")) for x in out):
            continue
        taken.add(key)
        out.append(c)
    return out
