"""Frame format of the bundled 128x64 BoardStatus demo only."""

from binascii import unhexlify, Error
from PySide6.QtGui import QImage

KEYS = ("UP", "DOWN", "LEFT", "RIGHT", "OK", "BACK")
PREFIX = b"@BS1:"


def display_image(line):
    if len(line) != 2057 or not line.startswith(PREFIX):
        return None
    try:
        pixels = unhexlify(line[5:-4])
        checksum = int.from_bytes(unhexlify(line[-4:]), "big")
    except Error:
        return None
    if sum(pixels) & 65535 != checksum:
        return None
    # Each SSD1306 byte is a column of eight pixels, low bit on top.
    rows = bytearray(128 * 64)
    for page in range(8):
        columns = pixels[page * 128 : (page + 1) * 128]
        for bit in range(8):
            start = (page * 8 + bit) * 128
            rows[start : start + 128] = bytes(
                255 if b & (1 << bit) else 0 for b in columns
            )
    return QImage(rows, 128, 64, 128, QImage.Format_Grayscale8).copy()


class DisplayStream:
    def __init__(self):
        self.data = bytearray()

    def feed(self, block):
        self.data.extend(block)
        while b"\n" in self.data:
            end = self.data.index(10)
            start = self.data.rfind(PREFIX, 0, end)
            if start >= 0:
                image = display_image(bytes(self.data[start:end]).rstrip(b"\r"))
                if image is not None:
                    yield image
            del self.data[: end + 1]
        if len(self.data) > 2058:
            del self.data[:-2058]
