import sys, os, time, ctypes, threading, json

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import vitrine as m
from vitrine.viewer import Viewer
from vitrine import config
from PySide6 import QtCore, QtWidgets, QtGui

config.CFG_PATH = sys.argv[1] + '/test-config.json'
rec = []
Viewer._send = lambda self, ev: rec.append(ev)
x11 = ctypes.CDLL('libX11.so.6')
xt = ctypes.CDLL('libXtst.so.6')
x11.XOpenDisplay.restype = ctypes.c_void_p
x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
x11.XStringToKeysym.restype = ctypes.c_ulong
x11.XStringToKeysym.argtypes = [ctypes.c_char_p]
x11.XKeysymToKeycode.restype = ctypes.c_ubyte
x11.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
x11.XFlush.argtypes = [ctypes.c_void_p]
xt.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
xt.XTestFakeButtonEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
xt.XTestFakeMotionEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
d = x11.XOpenDisplay(b':9')


def key(n, down):
    xt.XTestFakeKeyEvent(d, x11.XKeysymToKeycode(d, x11.XStringToKeysym(n.encode())), int(down), 0)
    x11.XFlush(d)
    time.sleep(0.08)


def btn(n, down):
    xt.XTestFakeButtonEvent(d, n, int(down), 0)
    x11.XFlush(d)
    time.sleep(0.08)


def move(x, y):
    xt.XTestFakeMotionEvent(d, 0, x, y, 0)
    x11.XFlush(d)
    time.sleep(0.15)


def flat():
    return [
        (
            e['data']['key']['data']
            if e['type'] == 'key'
            else e['type']
            + ':'
            + str(e['data'].get('button', e['data'].get('axis')))
            + ('+' if e['data'].get('down') else '-' if 'down' in e['data'] else '=%d' % e['data'].get('value', 0))
        )
        + ('/dn' if e['type'] == 'key' and e['data']['down'] else '/up' if e['type'] == 'key' else '')
        for batch in rec
        for e in batch
    ]


out = {}
app = QtWidgets.QApplication([])
m.style(app, "dark")
m.Panel.ask_quit = lambda self, names: "yes"
w = m.Panel()
w.show()
w.move(0, 0)
fs = []
w.view.toggle_fullscreen.connect(lambda: fs.append(1))
dropped = []
w.view.files_dropped.connect(dropped.append)


def script():
    try:
        time.sleep(2.5)
        g = w.view.mapToGlobal(QtCore.QPoint(0, 0))
        cx = g.x() + w.view.width() // 2
        cy = g.y() + w.view.height() // 2
        out['view_rect'] = (g.x(), g.y(), w.view.width(), w.view.height())
        move(cx, cy)
        time.sleep(0.3)
        rec.clear()
        btn(1, 1)
        btn(1, 0)
        out['click'] = flat()
        rec.clear()
        btn(4, 1)
        btn(4, 0)
        btn(5, 1)
        btn(5, 0)
        btn(6, 1)
        btn(6, 0)
        btn(7, 1)
        btn(7, 0)
        out['wheel'] = flat()
        rec.clear()
        key('Shift_L', 1)
        key('1', 1)
        key('1', 0)
        key('Shift_L', 0)
        out['shift+1'] = flat()
        rec.clear()
        key('Shift_L', 1)
        key('1', 1)
        key('Shift_L', 0)
        key('1', 0)
        out['shift+1 (shift released first)'] = flat()
        rec.clear()
        key('a', 1)
        key('a', 0)
        key('Return', 1)
        key('Return', 0)
        key('F5', 1)
        key('F5', 0)
        key('Left', 1)
        key('Left', 0)
        out['a ret f5 left'] = flat()
        w.view.ctrl_as_cmd = True
        rec.clear()
        key('Control_L', 1)
        key('c', 1)
        key('c', 0)
        key('Control_L', 0)
        out['ctrl_as_cmd ctrl+c'] = flat()
        w.view.ctrl_as_cmd = False
        rec.clear()
        key('Super_L', 1)
        key('space', 1)
        key('space', 0)
        key('Super_L', 0)
        out['super+space'] = flat()
        rec.clear()
        key('Control_L', 1)
        key('Alt_L', 1)
        key('g', 1)
        key('g', 0)
        key('Alt_L', 0)
        key('Control_L', 0)
        out['ctrl+alt+g grab_on'] = (w.view.grab_on, QtWidgets.QWidget.keyboardGrabber() is w.view, w.grab_act.isChecked(), flat())
        rec.clear()
        key('Super_L', 1)
        key('Tab', 1)
        key('Tab', 0)
        key('Super_L', 0)
        out['while grabbed super+tab'] = flat()
        key('Control_L', 1)
        key('Alt_L', 1)
        key('g', 1)
        key('g', 0)
        key('Alt_L', 0)
        key('Control_L', 0)
        out['released'] = (w.view.grab_on, QtWidgets.QWidget.keyboardGrabber() is None)
        key('Control_L', 1)
        key('Alt_L', 1)
        key('f', 1)
        key('f', 0)
        key('Alt_L', 0)
        key('Control_L', 0)
        out['ctrl+alt+f signal'] = len(fs)
        rec.clear()
        key('b', 1)
        time.sleep(0.2)
        QtCore.QMetaObject.invokeMethod(w.view, 'clearFocus', QtCore.Qt.BlockingQueuedConnection)
        time.sleep(0.3)
        out['held key released on focus loss'] = flat()
        key('b', 0)
    except Exception as e:
        out['error'] = repr(e)
    QtCore.QTimer.singleShot(0, app.quit) if False else None
    done.set()


done = threading.Event()
threading.Thread(target=script, daemon=True).start()


def poll():
    if done.is_set():
        app.quit()


t = QtCore.QTimer()
t.timeout.connect(poll)
t.start(200)
app.exec()
# drop test (no X needed)
mime = QtCore.QMimeData()
mime.setUrls([QtCore.QUrl.fromLocalFile('/etc/hostname')])
ev = QtGui.QDropEvent(QtCore.QPointF(10, 10), QtCore.Qt.CopyAction, mime, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier)
w.view.dropEvent(ev)
out['dropped'] = dropped
out['scale rects'] = {}
img = QtGui.QImage(1920, 1080, QtGui.QImage.Format_RGB888)
w.view.img = img
w.view.resize(1000, 800)
for mode in ('fit', '1:1', 'stretch'):
    w.view.scale_mode = mode
    r = w.view._rect()
    out['scale rects'][mode] = (r.x(), r.y(), r.width(), r.height())
w.thread.alive = False
w.thread.wait(3000)
print(json.dumps(out, indent=1))
