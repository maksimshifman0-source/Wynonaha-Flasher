import os, sys
os.environ["WYNONAHA_PHONE_PREVIEW"] = "1"
sys.path.insert(0, ".")
from PySide6.QtWidgets import QApplication, QWidget
import app.main as m
app = QApplication([])
win = m.MainWindow()
win.show()
app.processEvents()
print("--- виджеты главного экрана с нулевым/подозрительным размером ---")
for c in win.findChildren(QWidget):
    if not c.isVisible():
        continue
    g = c.geometry()
    name = c.objectName() or type(c).__name__
    if g.width() == 0 or g.height() == 0:
        print("НУЛЕВОЙ:", name, g)
print("--- таблица вкладок ---")
for i in range(win.tabs.count()):
    w = win.tabs.widget(i)
    print(win.tabs.tabText(i), w.size(), "visible:", w.isVisible())
app.quit()
