"""Read-only TFT drawing stream. Wire reference: BruceDevices/App SerialFramer and ScreenMirror."""

import struct
from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPolygon


def rgb(v):
    return QColor(
        (v >> 11) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31
    )


class Canvas:
    def __init__(self):
        self.buffer = bytearray()
        self.resize(240, 135)
        self.count = 0

    def resize(self, w, h):
        self.image = QImage(w, h, QImage.Format_RGB32)
        self.image.fill(Qt.black)

    def feed(self, chunk):
        self.buffer.extend(chunk)
        before = self.count
        b = self.buffer
        while b:
            pos = b.find(b"\xaa")
            if pos < 0:
                b.clear()
                break
            del b[:pos]
            if len(b) < 2:
                break
            size = b[1]
            if size < 3:
                del b[0]
                continue
            if len(b) < size:
                break
            op, data = b[2], bytes(b[3:size])
            del b[:size]
            if op == 99 and len(data) >= 4:
                w, h = struct.unpack_from(">HH", data)
                if (
                    0 < w <= 1024
                    and 0 < h <= 1024
                    and (w, h) != (self.image.width(), self.image.height())
                ):
                    self.resize(w, h)
            elif op < 22 and self.draw(op, data):
                self.count += 1
        if before != self.count:
            return QImage(self.image)

    def draw(self, op, data):
        n = (1, 5, 5, 6, 6, 4, 4, 7, 7, 5, 5, 5, 7, 6, 5, 5, 5, 5, 2, 3, 4, 4)[op]
        if len(data) < 2 * n:
            return False
        a = struct.unpack_from(">" + str(n) + "H", data)
        color = rgb(a[-1])
        if op == 0:
            self.image.fill(color)
            return True
        x, y = a[:2]
        with QPainter(self.image) as p:
            p.setPen(color)
            if op in (2, 4, 6, 8, 10):
                p.setPen(Qt.NoPen)
                p.setBrush(color)
            if op in (1, 2, 3, 4):
                radius = a[4] if op >= 3 else 0
                p.drawRoundedRect(
                    QRectF(x, y, a[2], a[3]), radius, radius, Qt.AbsoluteSize
                )
            elif op in (5, 6, 9, 10):
                p.drawEllipse(QPoint(x, y), a[2], a[2] if op <= 6 else a[3])
            elif op in (7, 8):
                p.drawPolygon(QPolygon([QPoint(*a[i : i + 2]) for i in (0, 2, 4)]))
            elif op in (11, 13):
                if op == 13:
                    p.setPen(QPen(color, max(1, min(128, a[4]))))
                p.drawLine(x, y, a[2], a[3])
            elif op == 12:
                r = (a[2] + a[3]) / 2
                span = a[5] - a[4]
                p.setPen(QPen(color, min(128, max(1, abs(a[2] - a[3])))))
                p.drawArc(
                    QRectF(x - r, y - r, 2 * r, 2 * r),
                    -16 * (90 + a[4]),
                    -16 * (span if span >= 0 else span % 360),
                )
            elif 14 <= op <= 17:
                text = data[10:].decode("utf8", "replace").rstrip("\x00\r\n ")
                font = QFont("monospace")
                font.setPixelSize(8 * min(16, max(1, a[2])))
                p.setFont(font)
                metrics = p.fontMetrics()
                w = metrics.horizontalAdvance(text)
                x -= w // 2 if op == 14 else w if op == 15 else 0
                if a[3] != a[4]:
                    p.fillRect(x, y, w, metrics.height(), color)
                p.setPen(rgb(a[3]))
                p.drawText(x, y + metrics.ascent(), text)
            elif op == 18:
                # The protocol references an image resident on the board.
                p.fillRect(x, y, 32, 32, QColor("#303642"))
            elif op == 19:
                p.drawPoint(x, y)
            elif op == 20:
                p.fillRect(x, y, 1, a[2], color)
            elif op == 21:
                p.fillRect(x, y, a[2], 1, color)
        return True
