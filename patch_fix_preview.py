import os, re

PROJ = os.path.expanduser("~/Desktop/wynonaha-for-windows")
MAIN = os.path.join(PROJ, "app", "main.py")
src = open(MAIN, encoding="utf-8").read()

OLD = """        mw = self.preview_label.width() or 260
        mh = self.preview_label.height() or 260
        movie.setScaledSize(QSize(min(mw, mh), min(mw, mh)))"""

NEW = """        pm0 = movie.currentPixmap()
        sw, sh = (pm0.width(), pm0.height()) if not pm0.isNull() else (160, 128)
        k = 240.0 / max(sw, sh)
        movie.setScaledSize(QSize(int(sw * k), int(sh * k)))"""

if OLD in src:
    src = src.replace(OLD, NEW, 1)
    open(MAIN, "w", encoding="utf-8").write(src)
    print("патч применён: размер гифки фиксированный (240 по большей стороне)")
elif NEW in src:
    print("[!] уже пропатчено")
else:
    print("[!] блок не найден — пришли вывод sed вокруг _start_preview_movie")
