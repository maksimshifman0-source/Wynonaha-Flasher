import os, sys
os.environ["WYNONAHA_PHONE_PREVIEW"] = "1"
sys.path.insert(0, ".")
from PySide6.QtWidgets import QApplication
import app.main as m

app = QApplication([])
win = m.MainWindow()
win.show()
for _ in range(5):
    app.processEvents()

lst = win.catalog_list
print("элементов в списке:", lst.count())
for i in range(min(lst.count(), 6)):
    print("  ", i, repr(lst.item(i).text()))

if lst.count():
    lst.setCurrentRow(0)
    for _ in range(5):
        app.processEvents()
    print("--- после выбора первого элемента ---")
    for name in ("card_title", "card_author", "btn_fav", "btn_edit_selected", "btn_to_draft", "btn_del_selected"):
        w = getattr(win, name, None)
        if w is None:
            print(name, "-> атрибута нет")
        else:
            t = w.text()[:50] if hasattr(w, "text") and callable(w.text) else ""
            print(f"{name:18} visible={w.isVisible()} text={t!r}")
    print("--- видимые дети карточки ---")
    for c in win._card_widget.findChildren(type(win.card_title)):
        if c.isVisible():
            print(type(c).__name__, str(c.geometry()), repr(c.text()[:60]))
else:
    print("СПИСОК ПУСТ — прошивки не загрузились, проблема в каталоге, а не в карточке")
app.quit()
