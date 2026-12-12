import os, sys
os.environ["WYNONAHA_PHONE_PREVIEW"] = "1"
sys.path.insert(0, ".")
from PySide6.QtWidgets import QApplication, QWidget
import app.main as m

app = QApplication([])
win = m.MainWindow()
win.show()
app.processEvents()

img = win.grab().toImage()
W, H = img.width(), img.height()

# 1) все зелёные пиксели
pts = []
for y in range(H):
    for x in range(W):
        c = img.pixelColor(x, y)
        if c.green() > 140 and c.red() < 110 and c.blue() < 160 and c.green() - max(c.red(), c.blue()) > 40:
            pts.append((x, y))
print(f"зелёных пикселей: {len(pts)}")

# 2) кластеризация по столбцам x
cols = {}
for x, y in pts:
    cols.setdefault(x, []).append(y)
# сгруппировать соседние x в вертикальные полосы
xs = sorted(cols)
bands = []
for x in xs:
    if bands and x - bands[-1]["x2"] <= 2:
        bands[-1]["x2"] = x
        bands[-1]["ys"] += cols[x]
    else:
        bands.append({"x1": x, "x2": x, "ys": cols[x]})

def widget_path(p):
    chain = []
    w = win.childAt(p)
    while w is not None:
        chain.append(f"{type(w).__name__}@{w.geometry().getRect()}")
        w = w.parentWidget()
        if w is win:
            chain.append("MainWindow")
            break
    return " -> ".join(chain[:6])

print("--- вертикальные зелёные полосы ---")
for b in bands:
    ys = b["ys"]
    print(f"x: {b['x1']}-{b['x2']}, y: {min(ys)}-{max(ys)}, пикселей: {len(ys)}")
    for yy in (min(ys) + (max(ys) - min(ys)) // 2, min(ys)):
        p = (b["x1"] + (b["x2"] - b["x1"]) // 2, yy)
        print("   в точке", p, "->", widget_path(p))

shot = win.grab()
shot.save("diag_shot.png")
print("скриншот сохранён: diag_shot.png", shot.size())
app.quit()
