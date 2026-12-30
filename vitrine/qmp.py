"""QMP: one short-lived connection per request (QEMU serves one client at a time), and the PPM screen dump reader."""

import json
import socket
import threading
import time

from PySide6 import QtGui


class Offline(Exception):
    """Nothing answered. refused=True: nothing listens at all (QEMU is not running, or left a stale socket); False: it did not answer in time (another client holds it)."""

    def __init__(self, path="", refused=False):
        super().__init__(path)
        self.refused = refused

    pass


class Qmp:
    """Short-lived QMP connections, serialised by a lock."""

    def __init__(self, path):
        self.path, self.lock = path, threading.Lock()

    def call_many(self, cmds, timeout=4.0):
        """[(cmd, args), ...] on one connection -> list of replies. Raises Offline if nothing listens."""
        with self.lock:
            end = time.time() + timeout
            while True:
                s = socket.socket(socket.AF_UNIX)
                try:
                    s.settimeout(1.0)
                    s.connect(self.path)
                    f = s.makefile("rw")
                    self._read(f)  # greeting (blocks while another client holds the socket)
                    out = []
                    for cmd, args in [("qmp_capabilities", {})] + list(cmds):
                        f.write(json.dumps({"execute": cmd, "arguments": args}) + "\n")
                        f.flush()
                        try:
                            out.append(self._read(f))
                        except ConnectionError:
                            if cmd == "quit":  # QEMU hangs up as it exits
                                out.append({"return": {}})
                            else:
                                raise
                    return out[1:]
                except (FileNotFoundError, ConnectionRefusedError, NotADirectoryError):
                    raise Offline(self.path, True)
                except (OSError, ValueError, ConnectionError):
                    if time.time() > end:
                        raise Offline(self.path)
                    time.sleep(0.05)
                finally:
                    s.close()

    def call(self, cmd, **args):
        return self.call_many([(cmd, args)])[0]

    @staticmethod
    def _read(f):
        while True:
            line = f.readline()
            if not line:
                raise ConnectionError("QMP closed")
            msg = json.loads(line)
            if "event" not in msg:
                return msg


def read_ppm(data):
    """P6 PPM bytes -> QImage (a deep copy)."""
    parts = data.split(b"\n", 3)
    if parts[0] != b"P6":
        raise ValueError("not a P6 PPM")
    w, h = map(int, parts[1].split())
    if len(parts[3]) < w * h * 3:
        raise ValueError("short frame")
    return QtGui.QImage(parts[3], w, h, w * 3, QtGui.QImage.Format_RGB888).copy()
