import sys

P = "app/main.py"
s = open(P, encoding="utf-8").read()

if "def fw_face_pixmap" in s:
    print("FIX: уже применено, ничего не делаю")
    sys.exit(0)

A = "    def draw_face_pixmap("
n = s.count(A)
if n != 1:
    print("ОШИБКА: якорь draw_face_pixmap найден", n, "раз(а), ничего не меняю")
    sys.exit(1)

NEW = """    FW_EMOTION_MAP = {
        "Нейтрально": "idle",
        "Радость": "happy",
        "Смех": "laugh",
        "Грусть": "sad",
        "Плач": "cry",
        "Сон": "sleep",
        "Удивление": "surprise",
        "Пение": "sing",
    }

    def fw_face_pixmap(self, *a, **kw):
        w = a[0] if len(a) > 0 else kw.get("w", 160)
        h = a[1] if len(a) > 1 else kw.get("h", 120)
        mono = a[2] if len(a) > 2 else kw.get("mono", False)
        emotion = a[3] if len(a) > 3 else kw.get("emotion", "")
        tick = a[4] if len(a) > 4 else kw.get("tick", 0)
        state = self.FW_EMOTION_MAP.get(emotion)
        if state is None:
            return None
        import math
        from PySide6.QtGui import QPixmap, QPainter, QColor, QPen, QPainterPath, QRectF
        from PySide6.QtCore import Qt
        bgc = QColor("#000000") if mono else QColor("#14141c")
        fgc = QColor("#ffffff") if mono else QColor("#3dff6e")
        pup = QColor("#000000") if mono else QColor("#0d0d12")
        pm = QPixmap(128, 64)
        pm.fill(bgc)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, False)
        pen = QPen(fgc, 1)
        p.setPen(pen)
        cycle = tick % 90
        blink = (cycle - 85) if cycle >= 85 else -1
        gazes = [(0, 0), (-3, -2), (3, 1), (0, 2), (-2, 0)]
        gx, gy = gazes[(tick // 40) % 5]

        def eyes(c1, c2, cy, ew, eh, gx2, gy2, bl):
            hh = max(1, eh - bl * (eh // 4)) if bl >= 0 else eh
            for cx in (c1, c2):
                path = QPainterPath()
                path.addRoundedRect(QRectF(cx - ew / 2, cy - hh / 2, ew, hh), 4, 4)
                p.fillPath(path, fgc)
            if hh > 6:
                for cx in (c1, c2):
                    p.fillRect(cx - 3 + gx2, cy - 3 + gy2, 6, 6, pup)

        def caret_eyes():
            p.drawLine(34, 30, 44, 22)
            p.drawLine(44, 22, 54, 30)
            p.drawLine(74, 30, 84, 22)
            p.drawLine(84, 22, 94, 30)

        def smile(y0, amp, invert=False):
            for x in range(48, 81):
                v = math.sin((x - 48) * math.pi / 32)
                y = y0 - amp * v if invert else y0 + amp * v
                p.fillRect(x, int(round(y)), 1, 1, fgc)

        def draw_z(x, y):
            p.fillRect(x, y, 6, 1, fgc)
            p.fillRect(x, y + 5, 6, 1, fgc)
            for i in range(5):
                p.fillRect(x + 5 - i, y + 1 + i, 1, 1, fgc)

        if state == "idle":
            eyes(44, 84, 28, 26, 30, gx, gy, blink)
            p.fillRect(54, 50, 20, 1, fgc)
        elif state == "happy":
            caret_eyes()
            smile(48, 8)
        elif state == "laugh":
            caret_eyes()
            for x in range(48, 81):
                yy = 48 + int(round(8 * math.sin((x - 48) * math.pi / 32)))
                p.fillRect(x, 46, 1, yy - 44, fgc)
        elif state == "sad":
            eyes(44, 84, 28, 22, 22, 0, 2, -1)
            smile(54, 6, invert=True)
        elif state == "cry":
            p.fillRect(34, 28, 20, 1, fgc)
            p.fillRect(74, 28, 20, 1, fgc)
            smile(54, 6, invert=True)
            ty = (tick * 2) % 22
            for cx in (44, 84):
                p.fillRect(cx - 1, 36 + ty, 2, 5, fgc)
        elif state == "sleep":
            p.fillRect(32, 30, 24, 1, fgc)
            p.fillRect(72, 30, 24, 1, fgc)
            zz = (tick // 15) % 3
            draw_z(96, 18 - zz * 4)
        elif state == "surprise":
            p.drawEllipse(31, 15, 26, 26)
            p.drawEllipse(71, 15, 26, 26)
            p.setBrush(fgc)
            p.drawEllipse(58, 46, 12, 12)
            p.setBrush(Qt.NoBrush)
        elif state == "sing":
            eyes(44, 84, 26, 26, 28, 0, 0, blink)
            mh = 3 + ((tick * 12) % 255) * 14 // 255
            path = QPainterPath()
            path.addRoundedRect(QRectF(54, 50 - mh / 2, 20, mh), 3, 3)
            p.fillPath(path, fgc)
        p.end()

        out = QPixmap(max(int(w), 1), max(int(h), 1))
        out.fill(bgc)
        p2 = QPainter(out)
        sc = min(out.width() / 128.0, out.height() / 64.0)
        pw = int(128 * sc)
        ph = int(64 * sc)
        p2.drawPixmap((out.width() - pw) // 2, (out.height() - ph) // 2, pw, ph, pm)
        p2.end()
        return out

    def draw_face_pixmap(self, *a, **kw):
        pm = self.fw_face_pixmap(*a, **kw)
        if pm is not None:
            return pm
        return self.draw_face_pixmap_legacy(*a, **kw)

"""

s = s.replace(A, NEW + "    def draw_face_pixmap_legacy(", 1)
try:
    compile(s, P, "exec")
except SyntaxError as e:
    print("ОШИБКА СИНТАКСИСА, файл не записан:", e)
    sys.exit(1)
open(P, "w", encoding="utf-8").write(s)
print("OK: fw-рендер вставлен, старая отрисовка сохранена как draw_face_pixmap_legacy")
