"""What to say about a VM: its kind and its setup, read from its own files."""

import json
import os

from . import config, macboxvm


def vm_kind(vm):
    return "macOS (macbox)" if vm.get("macbox") else "Vitrine" if vm.get("iso_link") else "QEMU"


def describe_vm(vm):
    """What to show about a VM on its setup page: [(group title, [(label, value)])]. Reads the VM's own files; nothing is changed."""
    mb = lambda e, k, d="": e.get(k, d) or d
    sec = []
    if vm.get("macbox"):
        inst = next((i for i in macboxvm.installs(config.ENV_PATH) if i["name"] == vm["name"]), None)
        e = inst["env"] if inst else {}
        sec.append(
            (
                "Setup",
                [
                    ("Type", "macOS, run by macbox" + (" (your first install)" if vm.get("default") else " (its own separate install)")),
                    ("macOS", (inst["macos"] if inst and inst["vitrine"] else "as installed") + ""),
                    ("State of the install", "Ready" if vm.get("created", True) else "Pending: macbox create has not run yet"),
                    ("CPUs", mb(e, "MACBOX_CPUS", "8")),
                    ("Memory", mb(e, "MACBOX_MEMORY", "12G")),
                    ("Disk", mb(e, "MACBOX_DISK_SIZE", "160G")),
                    ("Resolution", mb(e, "MACBOX_RESOLUTION", "1920x1080")),
                    ("Sound", "on" if e.get("MACBOX_AUDIO") == "on" else "off"),
                    ("GPU tuning", mb(e, "MACBOX_GPU_TUNING", "auto")),
                    ("Coherent", mb(e, "MACBOX_COHERENT", "auto")),
                ],
            )
        )
        sec.append(
            (
                "Where things are",
                [
                    ("Config file", vm.get("env") or config.ENV_PATH),
                    ("Its copy of macbox", vm.get("repo") or "your macbox checkout (shared with nothing else)"),
                    ("Home folder", (inst or {}).get("home", "")),
                    ("Docker image / container", f"{mb(e, 'MACBOX_IMAGE', 'macbox:run')}  /  {mb(e, 'MACBOX_CONTAINER', 'macbox')}"),
                    ("ssh", f"{vm.get('ssh')} (port {mb(e, 'MACBOX_SSH_PORT', '2226')})"),
                    ("Browser stream", f"http://127.0.0.1:{mb(e, 'MACBOX_SCREEN_PORT', '6081')}/"),
                    ("QMP socket", vm["qmp"]),
                ],
            )
        )
        return sec
    folder = os.path.dirname(vm["qmp"]) if vm.get("qmp") else ""
    spec = {}
    if vm.get("iso_link") and os.path.isfile(os.path.join(folder, "vitrine-vm.json")):
        try:
            spec = json.load(open(os.path.join(folder, "vitrine-vm.json")))
        except (OSError, ValueError):
            spec = {}
    if spec:
        iso = os.path.realpath(vm["iso_link"]) if os.path.islink(vm["iso_link"]) else "none attached"
        disk = {"new": f"new {spec.get('disk_gb')} GB disk (disk.qcow2)", "existing": spec.get("disk_path", ""), "none": "none (live media only)"}[
            spec.get("disk_mode", "none")
        ]
        sec.append(
            (
                "Setup",
                [
                    ("Type", f"{spec.get('os', 'QEMU')} on {spec.get('arch', 'x86_64')}, made by Vitrine"),
                    ("Memory", f"{spec.get('ram')} MB"),
                    ("CPUs", str(spec.get("cpus"))),
                    ("Disk", disk),
                    ("Firmware", "UEFI (OVMF)" if spec.get("uefi") else "BIOS (SeaBIOS)"),
                    ("TPM", "2.0 (swtpm)" if spec.get("tpm") else "no"),
                    ("Sound", "yes" if spec.get("sound") else "no"),
                    ("SSH forward", f"127.0.0.1:{spec['ssh_port']} to the guest's 22" if spec.get("ssh_port") else "none"),
                    ("Installer ISO", iso),
                ],
            )
        )
        sec.append(("Where things are", [("Folder", folder), ("Start script", os.path.join(folder, "run.sh")), ("QMP socket", vm["qmp"])]))
    else:
        sec.append(
            (
                "Setup",
                [
                    ("Type", "QEMU VM with a QMP socket" + ("" if vm.get("start") else " (you start it yourself)")),
                    ("SSH host", vm.get("ssh") or "none"),
                    ("Start command", vm.get("start") or "none"),
                    ("Stop command", vm.get("stop_all") or "none"),
                    ("Guest shutdown", vm.get("shutdown") or "sudo -n shutdown -h now over ssh, else the power button"),
                ],
            )
        )
        sec.append(("Where things are", [("QMP socket", vm.get("qmp") or "none"), ("Frame folder", vm.get("frame_dir", ""))]))
    return sec
