"""Devices of a running VM, through QMP/HMP: what is attached, and the quick changes that can be made live. Pure functions (no Qt).

Everything is best effort and says why when QEMU refuses. Only what Vitrine attached itself (ids starting vt-) is ever detached: the VM's own disks are never touched.
"""

import json
import os
import re
import subprocess


def hmp(q, line):
    r = q.call("human-monitor-command", **{"command-line": line})
    return str(r.get("return", "")).replace("\r", "") if "error" not in r else "error: " + r["error"].get("desc", "")


def ok(r):
    return "error" not in r


def err(r):
    return r.get("error", {}).get("desc", "QEMU refused")


def parse_network(text):
    """'info network' -> [{'nic': 'virtio-net-pci.0', 'netdev': 'n0', 'kind': 'user', 'model': ..., 'mac': ..., 'down': bool}]. A NIC line is followed by its indented netdev line."""
    nics = []
    for line in text.splitlines():
        if not line.strip():
            continue
        m = re.match(r"\s*(\\ )?([^:\s]+): (.*)", line)
        if not m:
            continue
        kv = dict(p.split("=", 1) for p in m[3].split(",") if "=" in p)
        if not m[1] and kv.get("type") == "nic":
            nics.append(
                {"nic": m[2], "model": kv.get("model", ""), "mac": kv.get("macaddr", ""), "down": "link down" in m[3], "netdev": m[2], "kind": ""}
            )
        elif m[1] and nics:
            nics[-1]["netdev"], nics[-1]["kind"] = m[2], kv.get("type", "")
    return nics


def parse_usb(text):
    """'info usb' -> [{'product': ..., 'id': ..., 'speed': ...}]"""
    out = []
    for line in text.splitlines():
        m = re.search(r"Device (\S+), Port (\S+), Speed ([^,]+), Product (.*?)(?:, ID: (\S+))?$", line.strip())
        if m:
            out.append({"addr": m[1], "port": m[2], "speed": m[3], "product": m[4], "id": m[5] or ""})
    return out


def host_usb(root="/sys/bus/usb/devices"):
    """USB devices plugged into this computer (hubs left out): [{'vid', 'pid', 'name'}]"""
    out = []
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return out
    for n in names:
        if ":" in n:
            continue
        d = os.path.join(root, n)
        rd = lambda f: open(os.path.join(d, f)).read().strip() if os.path.exists(os.path.join(d, f)) else ""
        if not rd("idVendor") or rd("bDeviceClass") == "09":
            continue
        out.append(
            {
                "vid": rd("idVendor"),
                "pid": rd("idProduct"),
                "name": " ".join(x for x in (rd("manufacturer"), rd("product")) if x) or f"{rd('idVendor')}:{rd('idProduct')}",
                "bus": n,
            }
        )
    return out


def probe(q):
    """What the VM has right now. Raises nothing: a field is empty when QEMU cannot say."""
    info = {"disks": [], "cds": [], "usb": [], "nics": [], "ok": True}
    r = q.call("query-block")
    if not ok(r):
        info["ok"] = False
        return info
    for b in r.get("return", []):
        qdev = b.get("qdev", "") or ""
        ident = (
            qdev
            if qdev and not qdev.startswith("/")
            else qdev.split("/")[3] if qdev.startswith("/machine/peripheral/") and len(qdev.split("/")) > 3 else ""
        )
        if b.get("device", "").startswith("pflash"):
            continue  # firmware images are not disks anyone attaches or detaches
        if b.get("removable") and not ident and (b.get("device", "").startswith(("sd", "floppy")) or not b.get("device")):
            continue  # the SD card slot and floppy that QEMU always has are not drives anyone loads
        ins = b.get("inserted") or {}
        img = ins.get("image") or {}
        d = {
            "id": ident,
            "device": b.get("device", ""),
            "file": os.path.basename(ins.get("file", "")),
            "path": ins.get("file", ""),
            "size": img.get("virtual-size", 0),
            "format": img.get("format", ""),
            "ro": bool(ins.get("ro")),
            "ours": ident.startswith("vt-"),
        }
        (info["cds"] if b.get("removable") else info["disks"]).append(
            {**d, "medium": bool(ins), "tray_open": bool(b.get("tray_open"))} if b.get("removable") else d
        )
    info["usb"] = parse_usb(hmp(q, "info usb"))
    info["nics"] = parse_network(hmp(q, "info network"))
    return info


def _who(dev):
    """QEMU addresses a drive by its device id, or by its legacy name when it has none."""
    if dev["id"]:
        return {"id": dev["id"]}
    return {"device": dev["device"]} if dev["device"] else None


def insert_medium(q, dev, path, fmt="raw"):
    who = _who(dev)
    if not who:
        return False, "this drive has no name QEMU can address"
    if dev.get("medium"):
        eject_medium(q, dev)
    r = q.call("blockdev-change-medium", filename=path, format=fmt, **who)
    return (True, f"inserted {os.path.basename(path)}") if ok(r) else (False, err(r))


def eject_medium(q, dev):
    who = _who(dev)
    if not who:
        return False, "this drive has no name QEMU can address"
    r = q.call("blockdev-open-tray", force=True, **who)
    if not ok(r):
        return False, err(r)
    r = q.call("blockdev-remove-medium", **who) if "id" in who else q.call("eject", force=True, **who)
    return (True, "ejected") if ok(r) else (False, err(r))


def image_format(path):
    r = subprocess.run(["qemu-img", "info", "--output=json", path], capture_output=True, text=True)
    try:
        return json.loads(r.stdout).get("format", "raw") if r.returncode == 0 else "raw"
    except ValueError:
        return "raw"


def attach_disk(q, path, existing_ids=()):
    """A disk image as a USB drive (hot-pluggable on every VM that has a USB controller). Returns (ok, message or id)."""
    n = 1
    while f"vt-hd{n}" in existing_ids:
        n += 1
    ident = f"vt-hd{n}"
    fmt = image_format(path)
    for cmd, args in (
        ("blockdev-add", {"driver": "file", "node-name": f"{ident}-file", "filename": path}),
        ("blockdev-add", {"driver": fmt, "node-name": f"{ident}-node", "file": f"{ident}-file"}),
        ("device_add", {"driver": "usb-storage", "drive": f"{ident}-node", "id": ident}),
    ):
        r = q.call(cmd, **args)
        if not ok(r):
            for node in (f"{ident}-node", f"{ident}-file"):
                q.call("blockdev-del", **{"node-name": node})
            return False, err(r)
    return True, ident


def attach_cd(q, path, existing_ids=()):
    """An image (an ISO, or any disk image) as a new CD/DVD drive: a virtual USB CD-ROM that can then be ejected and loaded like a real one. Works on any VM with a USB controller."""
    n = 1
    while f"vt-cd{n}" in existing_ids:
        n += 1
    ident = f"vt-cd{n}"
    fmt = image_format(path)
    steps = (
        ("blockdev-add", {"driver": "file", "node-name": f"{ident}-file", "filename": path, "read-only": True}),
        ("blockdev-add", {"driver": fmt, "node-name": f"{ident}-node", "file": f"{ident}-file", "read-only": True}),
        ("device_add", {"driver": "usb-bot", "id": f"{ident}-bot"}),
        ("device_add", {"driver": "scsi-cd", "bus": f"{ident}-bot.0", "drive": f"{ident}-node", "id": ident}),
    )
    for cmd, args in steps:
        r = q.call(cmd, **args)
        if not ok(r):
            q.call("device_del", id=f"{ident}-bot")
            for node in (f"{ident}-node", f"{ident}-file"):
                q.call("blockdev-del", **{"node-name": node})
            return False, err(r)
    return True, ident


def attach_usb_host(q, vid, pid):
    ident = f"vt-usb-{vid}-{pid}"
    try:
        v, p = int(vid, 16), int(pid, 16)
    except ValueError:
        return False, f"{vid}:{pid} is not a USB vendor and product id"
    r = q.call("device_add", driver="usb-host", vendorid=v, productid=p, id=ident)
    return (True, ident) if ok(r) else (False, err(r))


def detach(q, ident, timeout=4.0):
    """Only things Vitrine attached (vt-...). The guest has to let go of it first; blockdevs are removed after."""
    import time

    if not ident.startswith("vt-"):
        return False, "only devices attached from here can be detached from here"
    r = q.call("device_del", id=ident)
    if not ok(r):
        return False, err(r)
    if ident.startswith("vt-cd"):
        q.call("device_del", id=f"{ident}-bot")  # the USB CD-ROM's controller goes with its drive
    t0 = time.time()
    while time.time() - t0 < timeout:
        blocks = q.call("query-block").get("return", [])
        if not any(ident in (b.get("qdev") or "") for b in blocks) and ident not in hmp(q, "info usb"):
            break
        time.sleep(0.2)
    for node in (f"{ident}-node", f"{ident}-file"):  # the node is released a moment after the device is gone: retry
        t1 = time.time()
        while (
            time.time() - t1 < timeout
            and "error" in q.call("blockdev-del", **{"node-name": node})
            and node in json.dumps(q.call("query-named-block-nodes").get("return", []))
        ):
            time.sleep(0.2)
    return True, f"detached {ident}"


def set_link(q, netdev, up):
    r = q.call("set_link", name=netdev, up=up)
    return (True, "network " + ("connected" if up else "disconnected")) if ok(r) else (False, err(r))
