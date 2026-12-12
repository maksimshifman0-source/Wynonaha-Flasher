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

def replace_method(name, new_body, label):
    global src
    start = src.find("    def " + name + "(")
    if start == -1:
        print("НЕ НАЙДЕН метод:", name)
        fails.append(label)
        return
    nxt = src.find("\n    def ", start + 1)
    if nxt == -1:
        print("НЕ НАЙДЕН конец метода:", name)
        fails.append(label)
        return
    src = src[:start] + new_body.rstrip() + "\n\n" + src[nxt + 1:]
    print("patched:", label)

# 1) поиск убираем со страницы фильтров
sub(
    '''            _sec("Поиск")
            self.search_edit.setParent(None)
            self.search_edit.setPlaceholderText("Название прошивки...")
            _fil.addWidget(self.search_edit)''',
    '',
    "поиск убран из фильтров",
    marker='_sec("Раздел")',
)

# 2) на главной сверху: строка поиска + значок фильтра
sub(
    '''            self.input_field.setMaximumHeight(40)
            from PySide6.QtWidgets import QScrollArea, QFrame''',
    '''            self.input_field.setMaximumHeight(40)
            _toprow = QHBoxLayout()
            _toprow.setContentsMargins(8, 6, 8, 0)
            self.search_edit.setPlaceholderText("Поиск прошивки...")
            _toprow.addWidget(self.search_edit, 1)
            _btn_filter = QPushButton("☰ Фильтр")
            _btn_filter.setCursor(Qt.PointingHandCursor)
            _btn_filter.setStyleSheet("QPushButton { border-radius: 16px; padding: 8px 14px; font-weight: bold; }")
            _btn_filter.clicked.connect(lambda: self.mobile_nav("filters"))
            _toprow.addWidget(_btn_filter)
            layout.addLayout(_toprow)
            from PySide6.QtWidgets import QScrollArea, QFrame''',
    "поиск и фильтр на главной",
    marker="_btn_filter",
)

# 3) из нижней панели убираем «Фильтры»
sub(
    '''        _mk("Все прошивки", "catalog")
        _mk("Фильтры", "filters")
        _mk("Настройки", "settings")''',
    '''        _mk("Все прошивки", "catalog")
        _mk("Настройки", "settings")''',
    "фильтры убраны из нижней панели",
    marker="self._nav_btns[page] = b",
)

# 4) тема: текст статичен, меняется только фон окна
replace_method("apply_theme", '''
    def apply_theme(self, name):
        self.theme_name = name if name in THEMES else "dark"
        # виджеты и текст всегда в одних цветах — тема меняет только фон окна
        self.T = dict(THEMES.get("dark", {}))
        app = QApplication.instance()
        app.setStyle("Fusion")
        pal = app.palette()
        _dk = self.theme_name == "dark"
        pal.setColor(QPalette.Window, QColor(37, 37, 37) if _dk else QColor(62, 62, 62))
        pal.setColor(QPalette.Base, QColor(45, 45, 45) if _dk else QColor(70, 70, 70))
        pal.setColor(QPalette.AlternateBase, QColor(53, 53, 53) if _dk else QColor(78, 78, 78))
        pal.setColor(QPalette.Button, QColor(53, 53, 53) if _dk else QColor(78, 78, 78))
        pal.setColor(QPalette.ToolTipBase, QColor(60, 60, 60))
        pal.setColor(QPalette.Highlight, QColor(42, 130, 218))
        pal.setColor(QPalette.HighlightedText, QColor(255, 255, 255))
        for _role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText, QPalette.ToolTipText):
            pal.setColor(_role, QColor(222, 222, 222))
        app.setPalette(pal)
''', "тема: статичный текст")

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
