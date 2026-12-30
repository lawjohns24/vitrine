"""The thread that polls a VM for its state and screen."""

import os
import time
import zlib

from PySide6 import QtCore, QtGui

from .qmp import Offline, read_ppm


class FrameThread(QtCore.QThread):
    frame = QtCore.Signal(QtGui.QImage)
    stats = QtCore.Signal(dict)

    def __init__(self):
        super().__init__()
        self.qmp, self.path = None, ""
        self.fps, self.idle_fps, self.mode = 30, 10, "active"  # mode: active | idle (unfocused) | hidden
        self.alive = True
        self.last_crc = None

    def target(self, qmp, path):
        self.qmp, self.path, self.last_crc = qmp, path, None

    def run(self):
        ema, slow_at, slow = None, 0, {}
        while self.alive:
            t0 = time.time()
            qmp, path = self.qmp, self.path
            st = {"state": "off"}
            if qmp:
                try:
                    cmds = [("query-status", {})]
                    want_frame = self.mode != "hidden"
                    if want_frame:
                        os.makedirs(os.path.dirname(path), exist_ok=True)
                        cmds.append(("screendump", {"filename": path}))
                    if t0 >= slow_at:
                        cmds += [("query-cpus-fast", {}), ("query-memory-size-summary", {})]
                    r = qmp.call_many(cmds)
                    st["state"] = r[0].get("return", {}).get("status", "off")
                    if t0 >= slow_at and "return" in r[-2] and "return" in r[-1]:
                        slow = {"vcpus": len(r[-2]["return"]), "ram_mb": r[-1]["return"].get("base-memory", 0) // 2**20}
                        slow_at = t0 + 2
                    if want_frame and "error" not in r[1]:
                        data = open(path, "rb").read()
                        crc = zlib.crc32(data)
                        if crc != self.last_crc:  # an idle desktop costs no decode and no repaint
                            self.last_crc = crc
                            img = read_ppm(data)
                            st["size"] = f"{img.width()}x{img.height()}"
                            self.frame.emit(img)
                except (Offline, OSError, ValueError, KeyError, IndexError):
                    st["state"] = "off"
            dt = time.time() - t0
            ema = dt if ema is None else ema * 0.8 + dt * 0.2
            st.update(slow, poll_ms=round(ema * 1000, 1))
            self.stats.emit(st)
            rate = {"active": self.fps, "idle": self.idle_fps, "hidden": 1}[self.mode]
            if st["state"] == "off":
                rate = 1
            time.sleep(max(0.0, 1.0 / max(1, rate) - (time.time() - t0)))
