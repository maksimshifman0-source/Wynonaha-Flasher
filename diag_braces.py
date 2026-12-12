import os, sys, traceback
os.environ["WYNONAHA_PHONE_PREVIEW"] = "1"
sys.path.insert(0, ".")
from PySide6.QtWidgets import QApplication, QWidget, QLabel, QPushButton
try:
    import app.main as m
except Exception:
    traceback.print_exc()
    sys.exit(1)
app = QApplication([])
win = m.MainWindow()
print("--- виджеты со скобками в тексте ---")
found = False
for c in win.findChildren(QWidget):
    t = None
    if isinstance(c, (QLabel, QPushButton)):
        t = c.text()
    if t and "{" in t:
        found = True
        print(type(c).__name__, "->", repr(t[:150]))
if not found:
    print("ни одного виджета со скобками не найдено")
print("--- конец ---")
