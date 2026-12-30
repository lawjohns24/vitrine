"""Paths, the config file, macbox env files and the list of VMs. Other modules read these paths at call time (config.X) so tests can point them elsewhere."""

import json
import os
import shlex
import shutil

from . import macboxvm

HOME = os.path.expanduser("~")
CFG_PATH = os.path.join(HOME, ".config", "vitrine", "config.json")
ENV_PATH = os.path.join(HOME, ".config", "macbox", "macbox.env")
SSH_CONFIG = os.path.join(HOME, ".ssh", "config")
RUN = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
CACHE_DIR = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.join(HOME, ".cache"), "vitrine")
REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MACBOX_URL = "https://github.com/0xdaniell/macbox"
QMP_DOCS = "https://www.qemu.org/docs/master/interop/qmp-intro.html"


EVENTS = [
    ("before_start", "Before start"),
    ("on_running", "VM became running"),
    ("on_paused", "VM paused"),
    ("on_stopped", "VM stopped / not running"),
    ("on_reset", "After a reset from here"),
]


def load_cfg():
    try:
        with open(CFG_PATH) as fh:
            c = json.load(fh)
    except (OSError, ValueError):
        c = {}
    c.setdefault("ui", {})
    c.setdefault("vms", {})
    c.setdefault("notes", {})
    return c


def save_cfg(c):
    """Private to the user: it holds commands, hooks and notes."""
    os.makedirs(os.path.dirname(CFG_PATH), mode=0o700, exist_ok=True)
    tmp = CFG_PATH + ".tmp"
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as fh:
        json.dump(c, fh, indent=2)
    os.replace(tmp, CFG_PATH)


def read_env(path=None):
    """macbox.env is sourced by bash: KEY=VALUE lines, optional quotes."""
    path = path or ENV_PATH
    out = {}
    try:
        for line in open(path):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip().strip("'\"")
    except OSError:
        pass
    return out


def write_env(updates, path=None):
    """Change or append KEY=VALUE lines, leaving every other line (comments included) as it was."""
    path = path or ENV_PATH
    lines = open(path).read().splitlines() if os.path.exists(path) else []
    seen = set()
    for i, line in enumerate(lines):
        k = line.split("=", 1)[0].strip()
        if k in updates and "=" in line and not line.lstrip().startswith("#"):
            lines[i] = f"{k}={shlex.quote(updates[k]) if updates[k] else ''}"
            seen.add(k)
    for k, v in updates.items():
        if k not in seen:
            lines.append(f"{k}={shlex.quote(v) if v else ''}")
    with open(path, "w") as fh:
        fh.write("\n".join(lines) + "\n")


def sound_repo(inst):
    return inst.get("repo") or macboxvm.checkout()


def sound_on(inst):
    return inst["env"].get("MACBOX_AUDIO") == "on" and macboxvm.has_sound(sound_repo(inst))


def set_sound(inst, on):
    """Sound for one macbox VM that is set up: its macbox script gets (or loses) Vitrine's lines, and the setting follows."""
    macboxvm.set_sound_lines(sound_repo(inst), on)
    write_env({"MACBOX_AUDIO": "on" if on else "off"}, inst["path"])


def discover(cfg):
    """VMs: every macOS VM macbox has (one config file per install, see macboxvm.py), the other VMs in those macbox homes, plus the ones in config.json."""
    mbbin = shutil.which("macbox") or os.path.join(HOME, "macbox", "macbox")
    insts = macboxvm.installs(ENV_PATH)
    if not any(i["default"] for i in insts) and os.path.isdir(macboxvm._install(ENV_PATH, True)["vmdir"]):
        insts.insert(0, macboxvm._install(ENV_PATH, True))  # no config file yet, but the VM is there
    vms = {}
    for home in dict.fromkeys(i["home"] for i in insts):  # VMs in a macbox home that no config manages: viewable, not startable
        vdir = os.path.join(home, "home/.local/share/reims-ctl/vms")
        try:
            names = sorted(os.listdir(vdir))
        except OSError:
            names = []
        for n in names:
            vms[n] = {
                "name": n,
                "qmp": os.path.join(vdir, n, "qmp.sock"),
                "frame_dir": os.path.join(home, "shots"),
                "ssh": "",
                "start": "",
                "stop_all": "",
                "macbox": "",
            }
    for i in insts:
        pre = "" if i["default"] else f"env MACBOX_CONFIG={shlex.quote(i['path'])} "
        own = os.path.join(i["repo"], "macbox") if i.get("repo") else mbbin  # a Vitrine-made install runs its own copy of macbox
        vms[i["name"]] = {
            "name": i["name"],
            "qmp": os.path.join(i["vmdir"], "qmp.sock"),
            "frame_dir": os.path.join(i["home"], "shots"),  # the container sees MACBOX_HOME at the same path
            "ssh": i["ssh_host"],
            "start": f"{pre}{shlex.quote(own)} up",
            "stop_all": f"{pre}{shlex.quote(own)} down",
            "macbox": own,
            "repo": i.get("repo"),
            "root": i.get("root"),
            "env": i["path"],
            "default": i["default"],
            "created": i["created"],
            "macos": i["macos"],
            "vitrine_made": i["vitrine"],
        }
    for n, over in cfg["vms"].items():
        base = vms.setdefault(n, {"name": n, "qmp": "", "frame_dir": RUN, "ssh": "", "start": "", "stop_all": "", "macbox": ""})
        base.update({k: v for k, v in over.items() if k in ("qmp", "frame_dir", "ssh", "start", "stop_all", "guest_dir", "shutdown", "iso_link")})
        base["hooks"], base["actions"] = over.get("hooks", {}), over.get("actions", [])
    for v in vms.values():
        v.setdefault("hooks", {})
        v.setdefault("actions", [])
        v.setdefault("guest_dir", "Downloads")
    return vms
