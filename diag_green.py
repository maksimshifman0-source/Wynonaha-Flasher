import os, sys
os.environ["WYNONAHA_PHONE_PREVIEW"] = "1"
sys.path.insert(0, ".")
from PySide6.QtWidgets import QApplication, QWidget
import app.main as m

app = QApplication([])
win = m.MainWindow()
win.show()
app.processEvents()

print("--- все виджеты с #2ecc71 в stylesheet ---")
for c in win.findChildren(QWidget):
    ss = c.styleSheet() or ""
    if "2ecc71" in ss:
        name = c.objectName() or type(c).__name__
        txt = ""
        if hasattr(c, "text") and callable(c.text):
            txt = c.text()[:60]
        print(f"{type(c).__name__:15} | {name:20} | geom={c.geometry()} | text={txt!r}")

shot = win.grab()
shot.save("diag_shot.png")
print("скриншот сохранён: diag_shot.png", shot.size())
app.quit()
