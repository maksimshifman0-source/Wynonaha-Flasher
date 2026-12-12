import os, sys
os.environ["WYNONAHA_PHONE_PREVIEW"] = "1"
sys.path.insert(0, ".")
from PySide6.QtWidgets import QApplication, QWidget
import app.main as m

app = QApplication([])
win = m.MainWindow()
win.show()
app.processEvents()

print("--- узкие вертикальные виджеты (шир<=15, выс>=8) ---")
for c in win.findChildren(QWidget):
    if not c.isVisible():
        continue
    g = c.geometry()
    if g.width() <= 15 and g.height() >= 8:
        chain = []
        p = c.parentWidget()
        while p is not None and len(chain) < 5:
            chain.append(p.objectName() or type(p).__name__)
            p = p.parentWidget()
        ss = (c.styleSheet() or "").replace("\n", " ")
        print(f"{type(c).__name__:14} | {str(g):32} | {ss[:80]} | путь: {' > '.join(chain)}")

print("--- все стили с зелёными оттенками ---")
for c in win.findChildren(QWidget):
    ss = c.styleSheet() or ""
    if any(h in ss for h in ("2ecc71", "27ae60", "#2e", "qlineargradient")):
        print(type(c).__name__, "|", ss[:120].replace("\n", " "))

shot = win.grab()
shot.save("diag_shot.png")
print("скриншот сохранён: diag_shot.png", shot.size())
app.quit()
