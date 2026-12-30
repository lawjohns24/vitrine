import sys, os, time, json, subprocess

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
import vitrine as m
from vitrine.keys import text_events
from vitrine import config
from PySide6 import QtWidgets

SP = sys.argv[1]
res = {}
RUN = config.RUN
sock = RUN + '/vitrine-dev.qmp'
if os.path.exists(sock):
    os.remove(sock)
config.CFG_PATH = SP + '/generic-config.json'
json.dump(
    {
        'vms': {
            'dev': {
                'qmp': sock,
                'frame_dir': RUN,
                'start': f'qemu-system-x86_64 -machine q35 -m 128 -display none -vga std -qmp unix:{sock},server,nowait -daemonize -pidfile {RUN}/vitrine-dev.pid',
                'hooks': {'on_running': f'echo ran > {SP}/dev-hook.txt'},
            }
        }
    },
    open(config.CFG_PATH, 'w'),
)
app = QtWidgets.QApplication([])
m.style(app, "dark")
m.Panel.ask_quit = lambda self, names: "yes"
m.Panel.confirm = lambda self, t: True
w = m.Panel()
w.show()


def pump(t):
    end = time.time() + t
    while time.time() < end:
        app.processEvents()
        time.sleep(0.03)


def wait(cond, timeout):
    t0 = time.time()
    while time.time() - t0 < timeout:
        app.processEvents()
        if cond():
            return round(time.time() - t0, 1)
        time.sleep(0.05)


res['vms'] = [a.data() for a in w.vm_group.actions()]
w.select_vm('dev')
pump(2)
res['dev initial state'] = w.state
res['dev env tab enabled (macbox-only)'] = w.env_tab.isEnabled()
w.acts['start'].trigger()
res['dev start->running s'] = wait(lambda: w.state == 'running', 20)
res['dev frame'] = wait(lambda: w.view.img is not None, 10)
res['dev frame size'] = (w.view.img.width(), w.view.img.height()) if w.view.img else None
res['dev stats'] = (w.stats.get('vcpus'), w.stats.get('ram_mb'))
w.send_steps(text_events('ab'))
pump(0.5)
w.acts['pause'].trigger()
res['dev pause s'] = wait(lambda: w.state == 'paused', 5)
w.acts['pause'].trigger()
res['dev resume s'] = wait(lambda: w.state == 'running', 5)
w.acts['reset'].trigger()
pump(1)
res['dev after reset'] = w.state
res['dev shutdown path (no ssh -> ACPI)'] = None
w.stop_vm = w.stop_vm
m.Panel.ask_stop = lambda self: 'guest'
w.acts['stop'].trigger()
pump(1)
res['dev after ACPI stop request'] = w.state
w.acts['kill'].trigger()
res['dev force stop->off s'] = wait(lambda: w.state == 'off', 10)
res['dev hook file'] = open(SP + '/dev-hook.txt').read().strip() if os.path.exists(SP + '/dev-hook.txt') else None
w.select_vm('mac')
res['switch back: mac state'] = wait(lambda: w.state == 'running', 10)
res['mac frame after switch'] = wait(lambda: w.view.img is not None, 10)
# host mute while playing
subprocess.Popen(['ssh', 'macbox', 'afplay -v 0.05 /System/Library/Sounds/Tink.aiff'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
t0 = time.time()
sid = None
while time.time() - t0 < 4 and sid is None:
    time.sleep(0.1)
    sid = w.host_stream_id()
res['stream id'] = sid
if sid is not None:
    w.set_host_mute(True)
    pump(1)
    r = json.loads(subprocess.run(['pactl', '-f', 'json', 'list', 'sink-inputs'], capture_output=True, text=True).stdout)
    res['muted on host'] = [s['mute'] for s in r if s['index'] == sid]
    w.set_host_mute(False)
w.thread.alive = False
w.thread.wait(3000)
subprocess.run(['pkill', '-f', 'vitrine-dev.qmp'])
print(json.dumps(res, indent=1, default=str))
