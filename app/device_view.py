"""Local board pages and passive image streams from a serial display."""

from ipaddress import IPv4Address, IPv4Network
import re
from urllib.parse import urlsplit

from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QImageReader

LAN = tuple(
    IPv4Network(s)
    for s in ("192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12", "169.254.0.0/16")
)


def board_url(value):
    value = value.strip()
    if not value.isascii() or any(ord(c) <= 32 or c in "@\\?#%" for c in value):
        raise ValueError
    parsed = urlsplit(value if "://" in value else "http://" + value)
    host = parsed.hostname or ""
    if parsed.scheme not in ("http", "https") or parsed.port == 0:
        raise ValueError
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.local", host):
        ip = IPv4Address(host)
        if not any(ip in block for block in LAN):
            raise ValueError
    if not re.fullmatch(r"[/a-zA-Z0-9_.~-]{0,256}", parsed.path):
        raise ValueError
    port = f":{parsed.port}" if parsed.port else ""
    return f"{parsed.scheme}://{host}{port}{parsed.path or '/'}"


class Frames:
    """Consume delimited JPEG/PNG bytes, including split headers and noise."""

    formats = (
        (b"\xff\xd8\xff", b"\xff\xd9", b"jpeg"),
        (b"\x89PNG\r\n\x1a\n", b"IEND\xaeB\x60\x82", b"png"),
    )

    def __init__(self):
        self.buf = bytearray()
        self.start = None
        self.offset = 0

    def feed(self, data):
        self.buf.extend(data)
        while self.buf:
            if self.start is None:
                candidates = [
                    (self.buf.find(sig), sig, end, fmt)
                    for sig, end, fmt in self.formats
                    if sig in self.buf
                ]
                if not candidates:
                    del self.buf[:-7]
                    return
                index, self.start, self.end, self.fmt = min(candidates)
                del self.buf[:index]
                self.offset = len(self.start)
            end = self.buf.find(self.end, self.offset)
            if end < 0:
                if len(self.buf) > 2 * 1024 * 1024:
                    self.start = None
                    del self.buf[:-7]
                self.offset = max(0, len(self.buf) - len(self.end) + 1)
                return
            size = end + len(self.end)
            yield bytes(self.buf[:size]), self.fmt
            del self.buf[:size]
            self.start = None


def decode(data, fmt):
    buffer = QBuffer()
    buffer.setData(QByteArray(data))
    buffer.open(QIODevice.ReadOnly)
    reader = QImageReader(buffer, fmt)
    size = reader.size()
    if size.isEmpty() or max(size.width(), size.height()) > 2048:
        return None
    image = reader.read()
    return None if image.isNull() else image
