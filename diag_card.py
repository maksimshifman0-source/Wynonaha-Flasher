import os, sys
os.environ["WYNONAHA_PHONE_PREVIEW"] = "1"
sys.path.insert(0, ".")
from PySide6.QtWidgets import QApplication, QWidget
import app.main as m

app = QApplication([])
win = m.MainWindow()
win.show()
app.processEvents()

card = win._card_widget
print("--- stylesheet карточки ---")
print(card.styleSheet())
print("--- дети карточки ---")
for c in card.findChildren(QWidget):
    ss = (c.styleSheet() or "").replace("\n", " ")
    name = c.objectName() or type(c).__name__
    txt = c.text()[:40] if hasattr(c, "text") and callable(c.text) else ""
    vis = "V" if c.isVisible() else "H"
    print(f"{vis} | {type(c).__name__:14} | {str(c.geometry()):34} | {ss[:90]} | {txt!r}")

shot = win.grab()
shot.save("diag_shot.png")
print("скриншот сохранён: diag_shot.png", shot.size())
app.quit()
