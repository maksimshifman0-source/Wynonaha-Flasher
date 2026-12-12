import os, sys
os.environ["WYNONAHA_PHONE_PREVIEW"] = "1"
sys.path.insert(0, ".")
from PySide6.QtWidgets import QApplication, QWidget, QLabel, QPushButton, QListWidget
import app.main as m
app = QApplication([])
win = m.MainWindow()
found = False
for c in win.findChildren(QWidget):
    texts = []
    if isinstance(c, (QLabel, QPushButton)):
        texts.append(c.text())
    if isinstance(c, QListWidget):
        texts += [c.item(i).text() for i in range(c.count())]
    texts.append(c.toolTip())
    for t in texts:
        if t and "{" in t:
            found = True
            print(type(c).__name__, "->", repr(t[:150]))
if not found:
    print("чисто: ни одного виджета со скобками")
