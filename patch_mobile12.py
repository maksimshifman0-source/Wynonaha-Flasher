import pathlib, sys

p = pathlib.Path("app/main.py")
head = p.read_text()
src = head
fails = []

def sub(old, new, label, marker=None):
    global src
    if old in src:
        src = src.replace(old, new, 1)
        print("patched:", label)
    elif (marker or new) in src:
        print("уже пропатчено:", label)
    else:
        print("НЕ НАЙДЕН якорь:", label)
        fails.append(label)

# 1) убираем поиск и фильтр с главного экрана
sub(
    '''            _toprow = QHBoxLayout()
            _toprow.setContentsMargins(8, 6, 8, 0)
            self.search_edit.setPlaceholderText("Поиск прошивки...")
            _toprow.addWidget(self.search_edit, 1)
            _btn_filter = QPushButton("☰ Фильтр")
            _btn_filter.setCursor(Qt.PointingHandCursor)
            _btn_filter.setStyleSheet("QPushButton { border-radius: 16px; padding: 8px 14px; font-weight: bold; }")
            _btn_filter.clicked.connect(lambda: self.mobile_nav("filters"))
            _toprow.addWidget(_btn_filter)
            layout.addLayout(_toprow)
''',
    '',
    "поиск и фильтр убраны с главного",
)

# 2) ставим их наверх страницы «Все прошивки»
sub(
    '''            self.page_catalog = QWidget()
            _cl = QVBoxLayout(self.page_catalog)
            _cl.setContentsMargins(0, 0, 0, 0)
            self.catalog_caption = QLabel("Все прошивки:")
            _cl.addWidget(self.catalog_caption)''',
    '''            self.page_catalog = QWidget()
            _cl = QVBoxLayout(self.page_catalog)
            _cl.setContentsMargins(0, 0, 0, 0)
            _crow = QHBoxLayout()
            _crow.setContentsMargins(8, 6, 8, 4)
            self.search_edit.setParent(None)
            self.search_edit.setPlaceholderText("Поиск прошивки...")
            _crow.addWidget(self.search_edit, 1)
            _btn_filter = QPushButton("☰ Фильтр")
            _btn_filter.setCursor(Qt.PointingHandCursor)
            _btn_filter.setStyleSheet("QPushButton { border-radius: 16px; padding: 8px 14px; font-weight: bold; }")
            _btn_filter.clicked.connect(lambda: self.mobile_nav("filters"))
            _crow.addWidget(_btn_filter)
            _cl.addLayout(_crow)
            self.catalog_caption = QLabel("Все прошивки:")
            _cl.addWidget(self.catalog_caption)''',
    "поиск и фильтр на странице каталога",
    marker="_crow = QHBoxLayout()",
)

if fails:
    print("ТРЕБУЮТ ВНИМАНИЯ:", fails)
    sys.exit(1)
p.write_text(src)

import py_compile
try:
    py_compile.compile(str(p), doraise=True)
    print("СИНТАКСИС OK")
except py_compile.PyCompileError as e:
    print("ОШИБКА СИНТАКСИСА, откатываю файл:")
    print(e)
    p.write_text(head)
    sys.exit(1)
print("готово:", p)
