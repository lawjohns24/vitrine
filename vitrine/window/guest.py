"""Talking to the guest: input, clipboard, files, audio, screenshots, installer ISO."""

import json
import os
import shlex
import subprocess
import threading
import time

from PySide6 import QtWidgets

from .. import config
from ..keys import text_events
from ..qmp import Offline


class GuestMixin:
    """Talking to the guest: input, clipboard, files, audio, screenshots, installer ISO."""

    def attach_iso(self, path=None):
        link = self.vm.get("iso_link") if self.vm else None
        path = (
            path or QtWidgets.QFileDialog.getOpenFileName(self, "Installer or live ISO", config.HOME, "Disc images (*.iso *.img);;All files (*)")[0]
        )
        if not (link and path):
            return
        if os.path.lexists(link):
            os.remove(link)
        os.symlink(path, link)
        note = "it is used at the next boot (Restart)"
        if self.state in ("running", "paused") and self.qmp:
            r = self.qmp.call("blockdev-change-medium", id="cdrom0", filename=path, format="raw")
            note = (
                "inserted in the running VM; Restart to boot from it"
                if "error" not in r
                else f"inserted for the next start ({r['error'].get('desc', '')})"
            )
        self.msg(f"ISO attached: {note}")

    def detach_iso(self):
        link = self.vm.get("iso_link") if self.vm else None
        if not link:
            return
        if os.path.lexists(link):
            os.remove(link)
        if self.state in ("running", "paused") and self.qmp:
            self.qmp.call("blockdev-open-tray", id="cdrom0", force=True)
            self.qmp.call("blockdev-remove-medium", id="cdrom0")
        self.msg("installer ISO detached: the VM boots from its disk")

    def type_text(self):
        t, ok = QtWidgets.QInputDialog.getText(self, "Type into the guest", "Text (ASCII):")
        if ok and t:
            self.send_steps(text_events(t))

    # quick bar: an overlay on the VM screen (it never resizes it). Pinned: always open. Unpinned: a handle that opens under the pointer.

    def send_steps(self, steps):
        """Each step is one input-send-event; spaced out so the guest sees them in order."""
        qmp = self.qmp
        if not qmp:
            return

        def go():
            for s in steps:
                try:
                    qmp.call("input-send-event", events=s)
                except Offline:
                    return
                time.sleep(0.03)

        threading.Thread(target=go, daemon=True).start()

    def screenshot(self):
        if not self.view.img:
            return
        d = os.path.join(config.HOME, "Pictures")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, time.strftime(f"{self.vm['name']}-%Y%m%d-%H%M%S.png"))
        self.view.img.save(p)
        self.msg(f"saved {p}")

    def toggle_fullscreen(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def set_guest_volume(self):
        v = self.vol.value()
        self.vol_lb.setText(f"{v}%")
        self.ssh(f"osascript -e 'set volume output volume {v}' -e 'set volume {'with' if self.mute.isChecked() else 'without'} output muted'")

    def read_guest_volume(self):
        def done(c, o, e):
            try:
                vol, muted = [x.strip() for x in o.split(",")]
                self.vol.setValue(int(vol))
                self.vol_lb.setText(f"{vol}%")
                self.mute.setChecked(muted == "true")
            except ValueError:
                self.msg(f"could not read the guest volume: {(e or o).strip()[:120]}")

        self.ssh("osascript -e 'set v to get volume settings' -e '(output volume of v as text) & \",\" & (output muted of v as text)'", done=done)

    def host_stream_id(self):
        try:
            out = json.loads(subprocess.run(["pactl", "-f", "json", "list", "sink-inputs"], capture_output=True, text=True, timeout=3).stdout or "[]")
        except (OSError, ValueError, subprocess.SubprocessError):
            return None
        for s in out:
            if s.get("properties", {}).get("application.name") == self.vm["name"]:
                return s["index"]

    def set_host_mute(self, on):
        i = self.host_stream_id()
        if i is None:
            self.msg("No audio stream from this VM right now (it appears while macOS plays sound)")
            self.hostmute.setChecked(False)
            return
        self.sh(f"pactl set-sink-input-mute {i} {int(on)}")

    def push_clip(self, auto=False):
        text = QtWidgets.QApplication.clipboard().text()
        if not text or (auto and text == self.last_host_clip):
            return
        self.last_host_clip = text
        self.ssh(
            "LANG=en_US.UTF-8 pbcopy",
            stdin=text,
            done=lambda c, o, e: auto or self.msg("clipboard sent" if c == 0 else f"send failed: {e.strip()[:120]}"),
        )

    def pull_clip(self, auto=False):
        def done(c, o, e):
            if c != 0:
                return auto or self.msg(f"get failed: {e.strip()[:120]}")
            if o and o != self.last_guest_clip:
                self.last_guest_clip = self.last_host_clip = o
                QtWidgets.QApplication.clipboard().setText(o)
                auto or self.msg("guest clipboard copied to the host")

        self.ssh("LANG=en_US.UTF-8 pbpaste", done=done)

    def upload_files(self, paths):
        host = self.vm.get("ssh")
        if not host:
            return self.msg("No ssh host for this VM")
        if not paths:
            return
        dest = f"{host}:{self.guest_dir.text().strip() or 'Downloads'}/"
        self.sh(
            "scp -q -o BatchMode=yes -- " + " ".join(shlex.quote(p) for p in paths) + " " + shlex.quote(dest),
            done=lambda c, o, e: self.msg(f"sent {len(paths)} file(s)" if c == 0 else f"scp failed: {e.strip()[:160]}"),
        )

    def download_file(self):
        host = self.vm.get("ssh")
        path, ok = QtWidgets.QInputDialog.getText(self, "Fetch from guest", "Path in the guest (relative to its home):")
        if not (host and ok and path.strip()):
            return
        dest = os.path.join(config.HOME, "Downloads")
        self.sh(
            f"scp -q -o BatchMode=yes -- {shlex.quote(host + ':' + path.strip())} {shlex.quote(dest)}/",
            done=lambda c, o, e: self.msg(f"saved in {dest}" if c == 0 else f"scp failed: {e.strip()[:160]}"),
        )

    def monitor_run(self):
        line = self.mon_in.text().strip()
        if not line or not self.qmp:
            return
        self.mon_in.clear()
        self.mon_out.appendPlainText("> " + line)
        try:
            if line.startswith("{"):
                j = json.loads(line)
                self.mon_out.appendPlainText(json.dumps(self.qmp.call(j["execute"], **j.get("arguments", {})), indent=1))
            else:
                r = self.qmp.call("human-monitor-command", **{"command-line": line})
                self.mon_out.appendPlainText(str(r.get("return", r)).rstrip())
        except (Offline, ValueError, KeyError) as e:
            self.mon_out.appendPlainText(f"error: {e}")
