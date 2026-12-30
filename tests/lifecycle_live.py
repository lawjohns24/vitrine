import sys, os, time, json, subprocess

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
import vitrine as m
from vitrine import config
from PySide6 import QtWidgets

SP = sys.argv[1]
LOG = open(SP + '/live2.log', 'a', buffering=1)


def say(k, v):
    LOG.write(json.dumps({k: v}, default=str) + '\n')


config.CFG_PATH = SP + '/live2-config.json'
app = QtWidgets.QApplication([])
m.style(app, "dark")
m.Panel.ask_quit = lambda self, names: "yes"
m.Panel.confirm = lambda self, t: True
choice = {'v': 'guest'}
m.Panel.ask_stop = lambda self: choice['v']
w = m.Panel()
w.show()
w.open_vm("mac")


def pump(t):
    end = time.time() + t
    while time.time() < end:
        app.processEvents()
        time.sleep(0.03)


def wait(cond, timeout, label):
    t0 = time.time()
    while time.time() - t0 < timeout:
        app.processEvents()
        if cond():
            return round(time.time() - t0, 1)
        time.sleep(0.05)
    say(label + ' TIMEOUT', timeout)
    return None


def ssh(c, t=20):
    try:
        r = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=4', 'macbox', c], capture_output=True, text=True, timeout=t)
        return r.returncode, r.stdout.strip()
    except Exception:
        return 255, ''


def ssh_up():
    return ssh('true')[0] == 0


def boot():
    return ssh('sysctl -n kern.boottime')[1]


hl = SP + '/live2-hooks.log'
open(hl, 'w').close()
w.vm['hooks'] = {k: f'echo "{k} $VM_STATE" >> {hl}' for k in ('before_start', 'on_running', 'on_paused', 'on_stopped', 'on_reset')}
st = lambda: w.state
pump(3)
say('initial state', st())
w.acts['start'].trigger()
say('start from down -> running (s)', wait(lambda: st() == 'running', 300, 'start'))
say('ssh up (s)', wait(ssh_up, 300, 'ssh'))
b0 = boot()
say('boottime 0', b0)
say('sudo -n ok', ssh('sudo -n true')[0] == 0)
# graceful stop (ssh shutdown, ACPI fallback)
w.acts['stop'].trigger()
say('graceful stop -> off (s)', wait(lambda: st() == 'off', 150, 'graceful'))
w.acts['start'].trigger()
say('start -> running (s)', wait(lambda: st() == 'running', 300, 'start'))
say('ssh up (s)', wait(ssh_up, 300, 'ssh'))
b1 = boot()
say('boottime 1 (differs: it really rebooted)', b1 != b0)
# reset
w.acts['reset'].trigger()
pump(1)
say('reset: ssh down (s)', wait(lambda: not ssh_up(), 90, 'ssh down'))
say('reset: ssh up (s)', wait(ssh_up, 300, 'ssh up'))
b2 = boot()
say('boottime 2 (reset really rebooted)', b2 != b1)
# force stop
w.acts['kill'].trigger()
say('force stop -> off (s)', wait(lambda: st() == 'off', 30, 'kill'))
w.acts['start'].trigger()
say('start -> running (s)', wait(lambda: st() == 'running', 300, 'start'))
say('ssh up (s)', wait(ssh_up, 300, 'ssh'))
# stop container, then start at once: the start must queue behind the stop
choice['v'] = 'all'
w.acts['stop'].trigger()
say('stop+container -> off (s)', wait(lambda: st() == 'off', 200, 'down'))
w.acts['start'].trigger()
say('start right behind it -> running (s)', wait(lambda: st() == 'running', 300, 'start'))
say('ssh up (s)', wait(ssh_up, 300, 'ssh'))
# audio: host stream while the guest plays
subprocess.Popen(['ssh', 'macbox', 'afplay /System/Library/Sounds/Tink.aiff'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
ids = []
for i in range(10):
    time.sleep(0.15)
    sid = w.host_stream_id()
    ids.append(sid)
say('host stream ids while playing', ids)
a = subprocess.run(['pactl', 'list', 'sink-inputs'], capture_output=True, text=True).stdout
say('sink-inputs raw', a[:600])
say('hooks log', open(hl).read())
say('log tail', open(w.log_path()).read()[-500:])
say('DONE', st())
w.thread.alive = False
w.thread.wait(3000)
