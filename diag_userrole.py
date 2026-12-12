import os, sys
os.environ["WYNONAHA_PHONE_PREVIEW"] = "1"
sys.path.insert(0, ".")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
import app.main as m

app = QApplication([])
win = m.MainWindow()
win.show()
for _ in range(5):
    app.processEvents()

lst = win.catalog_list
for i in range(min(lst.count(), 5)):
    it = lst.item(i)
    fw = it.data(Qt.UserRole)
    print(i, "UserRole:", "ЕСТЬ" if fw else "НЕТ", "|", repr(it.text()[:50]))

lst.setCurrentRow(0)
for _ in range(5):
    app.processEvents()

cur = lst.currentItem()
fw = cur.data(Qt.UserRole) if cur else None
print("после выбора: UserRole =", type(fw).__name__ if fw else fw)
print("card_title теперь:", repr(win.card_title.text()))
if not fw:
    print("ВОТ ВИНОВНИК: у пунктов списка нет UserRole — обработчик выходит молча")
app.quit()
