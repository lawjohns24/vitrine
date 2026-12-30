"""macbox installs for Vitrine: every macOS VM is its own, completely separate macbox install. Pure functions (no Qt).

macbox reads MACBOX_CONFIG (default ~/.config/macbox/macbox.env). An extra macOS VM made by Vitrine gets
  - its own copy of macbox (a git clone of your macbox checkout, so the optional sound patch is applied to that VM's copy only),
  - its own MACBOX_HOME (its own build of the tools, macOS installer, VM disk, run state),
  - its own Docker image, container, ssh alias, ports and config file.
Nothing is shared with the first install except the host (GPU, Docker) and the ssh key file macbox hard-codes (~/.ssh/macbox_ed25519).
"""

import os
import re
import shlex
import shutil
import socket
import subprocess

HOME = os.path.expanduser("~")
MARK = "# vitrine:"  # a line in a config Vitrine wrote: "# vitrine: macos=tahoe"
ROOT = os.path.join(HOME, ".local", "share", "vitrine", "macbox")  # one folder per extra macOS VM: repo/ and home/
DOCKER = "docker"
AUDIO_PATCH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "macbox-audio.patch")  # the optional sound patch, not part of macbox
# Sound: Vitrine's own lines, added to an install's macbox script after setup. Each goes before the line of the script that starts as given.
_SOCK = "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/pulse/native"
_ON = f'  [ "${{MACBOX_AUDIO:-off}}" = on ] && [ -S "{_SOCK}" ] && '
MARK_SOUND = "  # vitrine-sound\n"
SOUND_LINES = (
    ("$DOCKER run -d ", _ON + f'vol+=(-v "{_SOCK}:/run/macbox-pulse")' + MARK_SOUND),
    ('echo "${out[*]}"', _ON + 'out+=(-audiodev "pa,id=snd0,server=unix:/run/macbox-pulse" -device virtio-sound-pci,audiodev=snd0)' + MARK_SOUND),
)
COPY_KEYS = [
    "MACBOX_GUEST_USER",
    "MACBOX_REFRESH",
    "MACBOX_CPUSET",
    "MACBOX_BUILD_CPUSET",
    "MACBOX_RENDER_NODE",
    "MACBOX_DISK_CACHE",
    "MACBOX_GPU_TUNING",
    "MACBOX_COHERENT",
    "MACBOX_VIDEO",
    "MACBOX_VIEW_SWITCH",
    "MACBOX_USB",
    "MACBOX_SIM_PREFIX",
    "MACBOX_POOL",
]


def parse(path):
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


def _install(path, default):
    e = parse(path)
    name = e.get("MACBOX_VM", "mac")
    home = e.get("MACBOX_HOME") or os.path.join(HOME, ".local/share/macbox")
    try:
        text = open(path).read()
    except OSError:
        text = ""
    m = re.search(re.escape(MARK) + r"\s*macos=(\S+)", text)
    rp = re.search(r"repo=(\S+)", text.split(MARK, 1)[1].split("\n", 1)[0]) if MARK in text else None
    rt = re.search(r"root=(\S+)", text.split(MARK, 1)[1].split("\n", 1)[0]) if MARK in text else None
    vmdir = os.path.join(home, "home/.local/share/reims-ctl/vms", name)
    return {
        "path": path,
        "default": default,
        "name": name,
        "home": home,
        "vmdir": vmdir,
        "created": os.path.isfile(os.path.join(vmdir, "vm.toml")),
        "container": e.get("MACBOX_CONTAINER", "macbox"),
        "ssh_host": e.get("MACBOX_SSH_HOST", "macbox"),
        "ssh_port": int(e.get("MACBOX_SSH_PORT", 2226) or 2226),
        "screen_port": int(e.get("MACBOX_SCREEN_PORT", 6081) or 6081),
        "user": e.get("MACBOX_GUEST_USER", "dev"),
        "vitrine": bool(m),
        "macos": m[1] if m else "tahoe",
        "repo": rp[1] if rp else None,
        "root": rt[1] if rt else None,
        "image": e.get("MACBOX_IMAGE", "macbox:run"),
        "env": e,
    }


def installs(default_path):
    """The default macbox config, then every other config beside it that names a VM."""
    out = [_install(default_path, True)] if os.path.exists(default_path) else []
    d = os.path.dirname(default_path)
    try:
        names = sorted(os.listdir(d))
    except OSError:
        names = []
    for f in names:
        p = os.path.join(d, f)
        if f.endswith(".env") and p != default_path and "MACBOX_VM" in parse(p):
            out.append(_install(p, False))
    return out


def port_free(p):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", p)) != 0


def free_port(start, used):
    p = start
    while p in used or not port_free(p):
        p += 1
    return p


def problems(spec, existing, checkout, default_env):
    """Reasons a new macbox VM cannot be made yet"""
    out = []
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", spec["name"]):
        out.append("The name may use letters, digits, dash and underscore (it names the container and the ssh alias too).")
    if spec["name"] in {i["name"] for i in existing}:
        out.append(f"There is already a macbox VM called {spec['name']}.")
    if not checkout:
        out.append("macbox is not installed here. Use Help > Set up macbox (the full project) first.")
    if not os.path.exists(default_env):
        out.append("macbox has no config yet (macbox init). Set it up first: Help > Set up macbox (the full project).")
    return out


def plan(spec, existing, default_env, conf_dir, source=None):
    """What a new macOS VM is: its own copy of macbox, its own home, image, container, ssh alias, ports and config file."""
    name = spec["name"]
    base = next((i for i in existing if i["default"]), None) or _install(default_env, True)
    used_ssh = {i["ssh_port"] for i in existing}
    used_screen = {i["screen_port"] for i in existing}
    root = os.path.join(ROOT, name)
    env = {k: base["env"][k] for k in COPY_KEYS if k in base["env"]} if spec.get("copy_settings", True) else {}
    env.update(
        {
            "MACBOX_HOME": os.path.join(root, "home"),
            "MACBOX_IMAGE": f"macbox-{name}:run",
            "MACBOX_AUDIO": "off",  # sound is switched on after setup, per VM
            "MACBOX_VM": name,
            "MACBOX_CONTAINER": f"macbox-{name}",
            "MACBOX_SSH_HOST": f"macbox-{name}",
            "MACBOX_SSH_PORT": str(free_port(2227, used_ssh)),
            "MACBOX_SCREEN_PORT": str(free_port(6082, used_screen)),
            "MACBOX_CPUS": str(spec["cpus"]),
            "MACBOX_MEMORY": f"{spec['mem_gb']}G",
            "MACBOX_DISK_SIZE": f"{spec['disk_gb']}G",
            "MACBOX_RESOLUTION": spec.get("resolution") or base["env"].get("MACBOX_RESOLUTION", "1920x1080"),
        }
    )
    return {
        "name": name,
        "path": os.path.join(conf_dir, f"{name}.env"),
        "env": env,
        "macos": spec.get("macos") or "tahoe",
        "user": env.get("MACBOX_GUEST_USER", "dev"),
        "root": root,
        "repo": os.path.join(root, "repo"),
        "source": source,
    }


def make_repo(p):
    """This VM's own copy of macbox: a clone of the source checkout (committed state, no shared objects)."""
    os.makedirs(p["root"], exist_ok=True)
    r = subprocess.run(["git", "clone", "-q", "--no-hardlinks", p["source"], p["repo"]], capture_output=True, text=True)
    if r.returncode != 0:
        shutil.rmtree(p["root"], ignore_errors=True)
        raise ValueError("git clone of the macbox checkout failed: " + (r.stderr or r.stdout).strip())


def block(p):
    e = p["env"]
    return (
        f"# >>> vitrine macbox {p['name']}\nHost {e['MACBOX_SSH_HOST']}\n  HostName 127.0.0.1\n  Port {e['MACBOX_SSH_PORT']}\n  User {p['user']}\n"
        f"  IdentityFile ~/.ssh/macbox_ed25519\n  IdentitiesOnly yes\n  UserKnownHostsFile ~/.ssh/known_hosts_macbox\n  StrictHostKeyChecking accept-new\n"
        f"  ServerAliveInterval 30\n# <<< vitrine macbox {p['name']}\n"
    )


def _strip_block(text, name):
    return re.sub(rf"# >>> vitrine macbox {re.escape(name)}\n.*?# <<< vitrine macbox {re.escape(name)}\n", "", text, flags=re.S)


def write(p, ssh_config=None):
    """Write the config (never over an existing one) and, when asked, the ssh alias block."""
    os.makedirs(os.path.dirname(p["path"]), exist_ok=True)
    with open(p["path"], "x") as f:
        f.write(
            f"# macbox settings for the macOS VM {p['name']} (written by Vitrine; macbox reads it with MACBOX_CONFIG={p['path']})\n"
            f"{MARK} macos={p['macos']} repo={p['repo']} root={p['root']}\n"
        )
        for k, v in p["env"].items():
            f.write(f"{k}={shlex.quote(v)}\n")
    if ssh_config:
        text = _strip_block(open(ssh_config).read() if os.path.exists(ssh_config) else "", p["name"])
        os.makedirs(os.path.dirname(ssh_config), exist_ok=True)
        with open(ssh_config, "w") as f:
            f.write(text + ("\n" if text and not text.endswith("\n") else "") + block(p))
        os.chmod(ssh_config, 0o600)


def remove(inst, ssh_config=None):
    """Delete a config Vitrine wrote and its ssh alias. The VM's disk is not touched."""
    if not inst["vitrine"] or inst["default"]:
        raise ValueError("only a macOS VM that Vitrine added can be removed here")
    os.remove(inst["path"])
    if ssh_config and os.path.exists(ssh_config):
        text = open(ssh_config).read()
        with open(ssh_config, "w") as f:
            f.write(_strip_block(text, inst["name"]))


def owns_root(inst):
    """True only for an install Vitrine made, and only when its folder is where Vitrine puts them (ROOT/<name>): a config file cannot point a delete at anything else."""
    root = inst.get("root")
    return bool(
        inst.get("vitrine") and not inst.get("default") and root and os.path.realpath(root) == os.path.realpath(os.path.join(ROOT, inst["name"]))
    )


def drop_image(tag):
    """Best effort: the Docker image of a removed install (only ones named macbox-<name>:run, as Vitrine makes them)."""
    if re.fullmatch(r"macbox-[A-Za-z0-9][A-Za-z0-9_-]*:run", tag or "") and shutil.which(DOCKER):
        subprocess.run([DOCKER, "image", "rm", "-f", tag], capture_output=True)


def create_command(inst, macbox_bin):
    """A separate install builds its own tools first (macbox build, 20 to 60 minutes), then macbox create. The first install is already built."""
    cfg = "" if inst["default"] else f"MACBOX_CONFIG={shlex.quote(inst['path'])} "
    mb = shlex.quote(macbox_bin)
    create = f"{cfg}{mb} create --macos {shlex.quote(inst['macos'])}"
    if inst["default"] or not inst.get("repo"):
        return create
    return f"cd {shlex.quote(inst['repo'])} && {cfg}{mb} doctor; {cfg}{mb} build && {create}"


def sound_state(checkout):
    """'none' (no checkout) | 'applied' | 'available' | 'incompatible': the optional sound patch against a macbox checkout"""
    if not checkout:
        return "none"
    git = lambda *a: subprocess.run(["git", "-C", checkout, *a], capture_output=True, text=True)
    if git("apply", "-R", "--check", AUDIO_PATCH).returncode == 0:
        return "applied"
    return "available" if git("apply", "--check", AUDIO_PATCH).returncode == 0 else "incompatible"


def apply_sound(checkout):
    r = subprocess.run(["git", "-C", checkout, "apply", AUDIO_PATCH], capture_output=True, text=True)
    return r.returncode == 0, r.stderr.strip()


def _script(repo):
    with open(os.path.join(repo, "macbox")) as fh:
        return fh.readlines()


def has_sound(repo):
    try:
        return bool(repo) and "virtio-sound" in "".join(_script(repo))
    except OSError:
        return False


def set_sound_lines(repo, on):
    """Add Vitrine's sound lines to this install's macbox script, or take them out. Lines that are not marked as Vitrine's are never touched."""
    if not repo:
        raise ValueError("macbox was not found")
    lines = _script(repo)
    if not on:
        lines = [x for x in lines if not x.endswith(MARK_SOUND)]
    elif "virtio-sound" not in "".join(lines):
        for start, new in SOUND_LINES:
            at = [n for n, x in enumerate(lines) if x.strip().startswith(start)]
            if len(at) != 1:
                raise ValueError("this version of macbox has changed, so sound cannot be added to it. Nothing was changed.")
            lines.insert(at[0], new)
    with open(os.path.join(repo, "macbox"), "w") as fh:  # writing in place keeps it executable
        fh.write("".join(lines))


def checkout():
    """Your macbox checkout: $MACBOX_DIR, the one the macbox command runs, or ~/macbox."""
    mb = shutil.which("macbox")
    cands = [os.environ.get("MACBOX_DIR")]
    if mb:
        real = os.path.realpath(mb)
        try:
            m = re.search(r'exec "([^"]+)"', open(real).read(600))  # a wrapper that execs the real script
        except (OSError, UnicodeDecodeError):
            m = None
        cands += [os.path.dirname(m[1]) if m else None, os.path.dirname(real)]
    cands.append(os.path.join(HOME, "macbox"))
    return next((c for c in cands if c and os.path.isfile(os.path.join(c, "macbox")) and os.path.isdir(os.path.join(c, ".git"))), None)
