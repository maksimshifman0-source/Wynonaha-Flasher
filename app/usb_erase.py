"""One operation only: erase an unprotected ESP32-S3 in manual ROM download mode.
Espressif serial protocol: docs.espressif.com/projects/esptool/en/latest/esp32s3/advanced-topics/serial-protocol.html
"""

import base64
import hashlib
import json
import operator
import struct
from functools import reduce
from pathlib import Path
from time import monotonic
from PySide6.QtCore import QThread, Signal
from app import android_usb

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

    def __init__(self, device):
        super().__init__()
        self.device = device
        self.buffer = bytearray()

    def run(self):
        try:
            with android_usb.channel() as s:
                s.sendall(b"M" + struct.pack(">ii", self.device, 115200))
                if android_usb.read_exact(s, 1) != b"\x01":
                    return
                self.erase(s)
                self.success = True
        except (OSError, ValueError, struct.error):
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
                status = 2 if op == 0xD0 else 4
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
