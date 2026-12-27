"""Erase or install a bundled project on an unprotected ESP32-S3 in manual ROM download mode.
Espressif serial protocol: docs.espressif.com/projects/esptool/en/latest/esp32s3/advanced-topics/serial-protocol.html
"""

import zlib
import base64
import hashlib
import json
import operator
import struct
import types
from functools import reduce
from pathlib import Path
from time import monotonic
from PySide6.QtCore import QThread, Signal
from app import android_usb

try:
    from app import status_image
except ImportError:
    status_image = None

try:
    from app import stopwatch_image
except ImportError:
    stopwatch_image = None

DEMO = {
    "id": "wynonaha-usb-status-s3",
    "chip": "ESP32-S3",
    "name": "Wynonaha USB Status",
    "version": "1.0",
    "author": "Wynonaha",
    "flash_size": "8 MB",
    "form_factor": "DevKitC-1",
    "description": "ESP32-S3 DevKitC-1 · USB CDC · 115200",
}
STOPWATCH = dict(DEMO, id="wynonaha-stopwatch-s3", name="Wynonaha Stopwatch")
INVALID = "File verification failed. Nothing erased."
WRITE_FAILED = "Write not verified. Check power and try BOOT again."


def projects():
    return [
        (card, image)
        for card, image in ((DEMO, status_image), (STOPWATCH, stopwatch_image))
        if image is not None
    ]


def match(fw, library):
    if not fw:
        return None
    local = library.path(fw)
    for card, image in projects():
        if fw == card or (
            local
            and fw.get("sha256") == image.SHA256
            and fw.get("size") == image.SIZE
            and fw.get("merged")
            and fw.get("chip") == "ESP32-S3"
        ):
            return card
    if fw.get("chip") == "ESP32-S3" and fw.get("merged"):
        return dict(fw, custom=True, local=local)
    return None


def verified(card, local=None):
    image = next((image for project, image in projects() if project == card), None)
    if image is None:
        if not card.get("custom"):
            raise ValueError("project")
        if local is None:
            raise ValueError("image")
        with local.open("rb") as source:
            data = source.read()
        if not data:
            raise ValueError("image")
        img = types.SimpleNamespace(
            SIZE=len(data),
            SHA256=hashlib.sha256(data).hexdigest(),
            MD5=hashlib.md5(data).hexdigest(),
        )
        return img, data
    if local is None:
        data = zlib.decompress(base64.b64decode(image.DATA, validate=True))
    else:
        with local.open("rb") as source:
            data = source.read(image.SIZE + 1)
    if len(data) != image.SIZE or hashlib.sha256(data).hexdigest() != image.SHA256:
        raise ValueError("image")
    return image, data


BOOT = "Hold BOOT, tap RESET, release BOOT and reconnect USB."
REFUSED = "Expected an unprotected ESP32-S3 in ROM mode. Erase cancelled."
UNKNOWN = "Erase not confirmed. Check USB and board power."


def supported(d):
    return bool(d and d["driver"] and (d["vid"], d["pid"]) == (0x303A, 0x1001))


def exchange(s, data):
    s.sendall(struct.pack(">I", len(data)) + data)
    size = struct.unpack(">I", android_usb.read_exact(s, 4))[0]
    if size > 16384:
        raise OSError("USB")
    return android_usb.read_exact(s, size)


class S3Erase(QThread):
    stage = Signal(str)
    error = BOOT
    success = False

    def __init__(self, device, project=None, local=None):
        super().__init__()
        self.device = device
        self.project = project
        self.local = local
        self.buffer = bytearray()

    def run(self):
        try:
            with android_usb.channel() as s:
                s.sendall(b"M" + struct.pack(">ii", self.device, 115200))
                if android_usb.read_exact(s, 1) != b"\x01":
                    return
                self.erase(s)
                self.success = True
        except (OSError, ValueError, struct.error, zlib.error):
            return

    def erase(self, s):
        raw = Path(__file__).with_name("erase_s3.txt").read_bytes()
        if (
            hashlib.sha256(raw).hexdigest()
            != "c902e09674a228f64e0a0cb7f502ec1b4765b9808420fccc425a5c06290fc437"
        ):
            raise ValueError("stub")
        stub = json.loads(raw)
        self.s = s
        if self.project is not None:
            self.error = INVALID
            image, plain = verified(self.project, self.local)
            compressed = zlib.compress(plain, 6)
            self.error = BOOT
        self.command(8, b"\x07\x07\x12\x20" + b"U" * 32)
        self.error = REFUSED
        info = self.command(0x14)
        flags, crypt, chip = struct.unpack("<IB7xI4x", info)
        if chip != 9 or flags & 5 or crypt:
            raise ValueError("unsupported")
        self.error = BOOT
        for key in ("text", "data"):
            data = base64.b64decode(stub[key], validate=True)
            self.command(
                5,
                struct.pack(
                    "<4I",
                    len(data),
                    (len(data) + 1023) // 1024,
                    1024,
                    stub[key + "_start"],
                ),
            )
            for seq, i in enumerate(range(0, len(data), 1024)):
                block = data[i : i + 1024]
                self.command(
                    7,
                    struct.pack("<4I", len(block), seq, 0, 0) + block,
                    reduce(operator.xor, block, 0xEF),
                )
        self.command(6, struct.pack("<II", 0, stub["entry"]))
        self.error = UNKNOWN
        self.stage.emit("Erasing…")
        self.command(0xD0, timeout=120)
        if self.project is not None:
            self.error = WRITE_FAILED
            title = self.project["name"]
            self.stage.emit(title)
            count = (len(compressed) + 4095) // 4096
            self.command(
                0x10, struct.pack("<4I", image.SIZE, count, 4096, 0), timeout=10
            )
            for seq in range(count):
                chunk = compressed[4096 * seq : 4096 * (seq + 1)]
                self.command(
                    0x11,
                    struct.pack("<4I", len(chunk), seq, 0, 0) + chunk,
                    reduce(operator.xor, chunk, 0xEF),
                    timeout=10,
                )
                self.stage.emit(f"{title} · {(seq+1)*100//count}%")
            digest = self.command(
                0x13, struct.pack("<4I", 0, image.SIZE, 0, 0), timeout=20
            )
            if digest != image.MD5:
                raise ValueError("verification")

    def command(self, op, data=b"", checksum=0, timeout=3):
        packet = struct.pack("<BBHI", 0, op, len(data), checksum) + data
        wire = (
            b"\xc0"
            + packet.replace(b"\xdb", b"\xdb\xdd").replace(b"\xc0", b"\xdb\xdc")
            + b"\xc0"
        )
        end = monotonic() + timeout
        while monotonic() < end:
            self.buffer.extend(exchange(self.s, wire))
            wire = b""
            while b"\xc0" in self.buffer:
                i = self.buffer.index(192)
                reply = (
                    bytes(self.buffer[:i])
                    .replace(b"\xdb\xdc", b"\xc0")
                    .replace(b"\xdb\xdd", b"\xdb")
                )
                del self.buffer[: i + 1]
                if op == 6 and reply == b"OHAI":
                    return
                if len(reply) < 8 or reply[:2] != bytes((1, op)):
                    continue
                size = int.from_bytes(reply[2:4], "little")
                status = 2 if op in (0xD0, 0x10, 0x11, 0x13) else 4
                if (
                    len(reply) != size + 8
                    or size < status
                    or reply[-status:][:2] != b"\0\0"
                ):
                    raise ValueError("device response")
                if op != 6:
                    return reply[8:-status]
            if len(self.buffer) > 32768:
                raise ValueError("invalid stream")
        raise TimeoutError()
