"""Android USB host client. USB device IDs are not operating system tty paths."""

from app.serial_display import Canvas
from app.device_view import Frames, decode
from app.board_status import DisplayStream, KEYS, PREFIX
from time import monotonic
import json
import os
import queue
import socket
import struct
from threading import Event
from PySide6.QtCore import QThread, Signal


def channel():
    name = os.getenv("WYNONAHA_USB")
    if not name:
        raise OSError("USB host unavailable")
    s = socket.socket(socket.AF_UNIX)
    try:
        s.settimeout(1.5)
        s.connect("\0" + name)
        return s
    except OSError:
        s.close()
        raise


def read_exact(s, length):
    data = bytearray()
    while len(data) < length:
        chunk = s.recv(length - len(data))
        if not chunk:
            raise OSError("USB closed")
        data.extend(chunk)
    return bytes(data)


def scan():
    with channel() as s:
        s.sendall(b"L")
        with s.makefile("rb") as stream:
            return json.loads(stream.read(65536))


def open_board(url):
    data = url.encode("ascii")
    with channel() as s:
        s.sendall(b"W" + struct.pack(">H", len(data)) + data)
        return read_exact(s, 1) == b"\x01"


def request_access(device):
    with channel() as s:
        s.sendall(b"P" + struct.pack(">i", device))
        if read_exact(s, 1) != b"\x01":
            raise OSError("USB permission request failed")


def label(d):
    vid, pid = d["vid"], d["pid"]
    title = {0x303A: "Espressif", 0x10C4: "CP210x", 0x0403: "FTDI", 0x1A86: "WCH"}.get(
        vid, "USB"
    )
    if vid == 0x1A86:
        title = {0x7523: "CH340", 0x5523: "CH341", 0x55D4: "CH9102/343"}.get(pid, title)
    if title == "USB" and d["driver"] == "CdcAcmSerialDriver":
        title = "CDC ACM"
    return f"{title} · {vid:04X}:{pid:04X} · #{d['id']}"


class Monitor(QThread):
    new_line = Signal(str)
    opened = Signal()

    def __init__(self, device, baud):
        super().__init__()
        self.open_error = None
        self.device = device
        self.baud = baud
        self.running = True
        self.messages = queue.Queue(64)
        self.refresh_mirror = Event()
        self.set_viewing(False)
        self.connected = False

    def set_viewing(self, enabled):
        self.refresh_mirror.clear()
        self.mirroring = False
        self.received = 0
        self.text_stream = False
        self.frame_count = 0
        self.frame = None
        self.board_seen = None
        self.stream = DisplayStream()
        self.viewing = enabled

    def board_ready(self):
        seen = self.board_seen
        return (
            self.connected
            and self.viewing
            and seen is not None
            and monotonic() - seen < 2
        )

    def board_key(self, key):
        if key not in KEYS or not self.board_ready():
            return False
        return self.send("BS1:" + key)

    def stop(self):
        self.running = False

    def send(self, text):
        data = (text + "\n").encode()
        if len(data) > 65536 or not self.connected:
            return False
        try:
            self.messages.put_nowait(data)
            return True
        except queue.Full:
            return False

    def run(self):
        try:
            with channel() as s:
                s.sendall(b"V" + struct.pack(">ii", self.device, self.baud))
                status = read_exact(s, 1)
                if status != b"\x01":
                    self.open_error = status[0]
                    return
                self.connected = True
                self.opened.emit()
                pending = b""
                frames = None
                canvas = None
                while self.running:
                    if self.mirroring and canvas is None:
                        canvas = Canvas()
                        data = b"display start\n"
                    elif canvas is not None and (
                        not self.mirroring or self.refresh_mirror.is_set()
                    ):
                        self.refresh_mirror.clear()
                        canvas = None
                        data = b"display stop\n"
                    else:
                        data = None
                    if data is None:
                        try:
                            data = self.messages.get_nowait()
                        except queue.Empty:
                            data = b""
                    s.sendall(struct.pack(">I", len(data)) + data)
                    (n,) = struct.unpack(">I", read_exact(s, 4))
                    if n > 16384:
                        raise OSError("USB block too large")
                    chunk = read_exact(s, n)
                    if canvas is not None:
                        pending, frames = b"", None
                        image = canvas.feed(chunk)
                        if self.mirroring:
                            self.received += n
                            if image is not None:
                                self.frame = image
                                self.frame_count = canvas.count
                        continue
                    if self.viewing:
                        pending = b""
                        if frames is None:
                            frames = Frames()
                        self.received += len(chunk)
                        if chunk:
                            self.text_stream = all(
                                b in (9, 10, 13) or 32 <= b < 127 for b in chunk[:256]
                            )
                        for image in self.stream.feed(chunk):
                            self.frame = image
                            self.frame_count += 1
                            self.board_seen = monotonic()
                        for data, fmt in frames.feed(chunk):
                            image = decode(data, fmt)
                            if image is not None:
                                self.board_seen = None
                                self.frame = image
                                self.frame_count += 1
                        continue
                    frames = None
                    pending += chunk
                    if b"\n" in pending:
                        lines, pending = pending.rsplit(b"\n", 1)
                        for line in lines.split(b"\n"):
                            if not line.startswith(PREFIX):
                                self.new_line.emit(
                                    line.rstrip(b"\r").decode("utf8", "replace")
                                )
                    if pending and (
                        (not n and not pending.startswith(PREFIX))
                        or len(pending) > 16384
                    ):
                        self.new_line.emit(pending.decode("utf8", "replace"))
                        pending = b""
                if canvas is not None:
                    stop = b"display stop\n"
                    s.sendall(struct.pack(">I", len(stop)) + stop)
        except OSError:
            pass
        finally:
            self.running = False
            self.connected = False


class Scan(QThread):
    result = Signal(object)

    def run(self):
        try:
            self.result.emit(scan())
        except (OSError, ValueError):
            self.result.emit(None)
