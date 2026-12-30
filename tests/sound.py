"""Sound for a macbox VM that is already set up: Vitrine adds its own lines to that install's macbox script and switches the setting on.
python tests/sound.py <scratch dir>"""

import os, socket, subprocess, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from vitrine import macboxvm

fails = []


def ok(name, cond, got=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {got}"))
    cond or fails.append(name)


d = tempfile.mkdtemp(dir=sys.argv[1])
run = tempfile.mkdtemp()  # short: a unix socket path has to stay under 108 bytes
os.makedirs(run + "/pulse")
s = socket.socket(socket.AF_UNIX)
s.bind(run + "/pulse/native")
# a stand-in with the two places Vitrine looks for
STAND_IN = """#!/bin/bash
set -eu
container_start() {
  local vol=()
  $DOCKER run -d "${vol[@]}" image
}
qemu_extra() {
  local out=(-base)
  echo "${out[*]}"
}
DOCKER=echo
container_start
qemu_extra
"""
script = d + "/macbox"
open(script, "w").write(STAND_IN)
os.chmod(script, 0o755)


def call(audio, runtime=run):
    env = {**os.environ, "MACBOX_AUDIO": audio, "XDG_RUNTIME_DIR": runtime}
    return subprocess.run([script], capture_output=True, text=True, env=env, check=True).stdout


ok("no sound before", not macboxvm.has_sound(d) and "virtio-sound" not in call("on"))
macboxvm.set_sound_lines(d, True)
got = call("on")
ok("added: the container gets the socket", f"-v {run}/pulse/native:/run/macbox-pulse image" in got, got)
ok("added: QEMU gets the sound device", "-base -audiodev pa,id=snd0" in got and "virtio-sound-pci" in got, got)
ok("the setting off adds nothing", "pulse" not in call("off"))
ok("no sound server: adds nothing", "pulse" not in call("on", runtime=d))
once = open(script).read()
macboxvm.set_sound_lines(d, True)
ok("adding twice adds once", open(script).read() == once)
macboxvm.set_sound_lines(d, False)
ok("removed: the script is as it was, still executable", open(script).read() == STAND_IN and os.access(script, os.X_OK))
open(script, "w").write(STAND_IN + "# virtio-sound added by hand\n")
macboxvm.set_sound_lines(d, True)
ok("a script that has sound already is left alone", open(script).read() == STAND_IN + "# virtio-sound added by hand\n")
open(script, "w").write("#!/bin/bash\necho changed\n")
try:
    macboxvm.set_sound_lines(d, True)
    refused = False
except ValueError:
    refused = True
ok("a macbox without those places is refused and not touched", refused and open(script).read() == "#!/bin/bash\necho changed\n")

print("FAILED:", ", ".join(fails) or "none")
sys.exit(1 if fails else 0)
