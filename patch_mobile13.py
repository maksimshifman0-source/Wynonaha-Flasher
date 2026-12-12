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

# 1) шестерёнка в правом верхнем углу верхней панели
sub(
    '''        self._page_title.setStyleSheet("font-size: 17px; font-weight: bold;")
        _tl.addWidget(self._page_title, 1)''',
    '''        self._page_title.setStyleSheet("font-size: 17px; font-weight: bold;")
        _tl.addWidget(self._page_title, 1)
        _gear = QPushButton("⚙")
        _gear.setFixedSize(40, 36)
        _gear.setCursor(Qt.PointingHandCursor)
        _gear.setStyleSheet("QPushButton { border-radius: 18px; font-size: 17px; padding: 4px; }")
        _gear.clicked.connect(lambda: self.mobile_nav("settings"))
        _tl.addWidget(_gear)''',
    "шестерёнка в topbar",
    marker="_gear = QPushButton",
)

# 2) запоминаем кнопку «назад» — на главном она не нужна
sub(
    '''        _back.clicked.connect(lambda: self.mobile_nav("main"))''',
    '''        _back.clicked.connect(lambda: self.mobile_nav("main"))
        self._back_btn = _back''',
    "кнопка назад сохранена",
    marker="self._back_btn = _back",
)

# 3) из нижней панели убираем «Настройки»
sub(
    '''        _mk("Все прошивки", "catalog")
        _mk("Настройки", "settings")''',
    '''        _mk("Все прошивки", "catalog")''',
    "настройки убраны из нижней панели",
)

# 4) мобильная логика: topbar виден всегда, назад/заголовок — только не на главном
replace_method("mobile_nav", '''
    def mobile_nav(self, page):
        _names = {"main": "Прошивки", "catalog": "Каталог", "filters": "Фильтры", "settings": "Настройки"}
        _titles = {"main": "", "catalog": "Все прошивки", "filters": "Фильтры поиска", "settings": "Настройки"}
        _topbar = getattr(self, "_topbar", None)
        if _topbar is not None:
            _topbar.setVisible(True)
        _back = getattr(self, "_back_btn", None)
        if _back is not None:
            _back.setVisible(page != "main")
        _pt = getattr(self, "_page_title", None)
        if _pt is not None:
            _pt.setText(_titles.get(page, ""))
        for _name, _b in getattr(self, "_nav_btns", {}).items():
            _b.setChecked(_name == page)
        _target = _names.get(page)
        if _target is None:
            return
        _idx = next((i for i in range(self.tabs.count()) if self.tabs.tabText(i) == _target), None)
        if _idx is None or _idx == self.tabs.currentIndex():
            return
        try:
            from PySide6.QtWidgets import QGraphicsOpacityEffect
            from PySide6.QtCore import QPropertyAnimation, QEasingCurve
            _eff = QGraphicsOpacityEffect(self.tabs)
            self.tabs.setGraphicsEffect(_eff)
            _out = QPropertyAnimation(_eff, b"opacity", self.tabs)
            _out.setDuration(110)
            _out.setStartValue(1.0)
            _out.setEndValue(0.0)
            def _swap():
                self.tabs.setCurrentIndex(_idx)
                _in = QPropertyAnimation(_eff, b"opacity", self.tabs)
                _in.setDuration(170)
                _in.setStartValue(0.0)
                _in.setEndValue(1.0)
                _in.setEasingCurve(QEasingCurve.OutCubic)
                _in.finished.connect(lambda: self.tabs.setGraphicsEffect(None))
                _in.start()
            _out.finished.connect(_swap)
            _out.start()
        except Exception:
            self.tabs.setCurrentIndex(_idx)
''', "логика навигации с шестерёнкой")

# 5) полоса «Все прошивки» между строкой ввода и описанием
sub(
    '''            _il.addWidget(right_panel)
            _il.addWidget(card_widget, 1)''',
    '''            _il.addWidget(right_panel)
            _fw_bar = QPushButton("Все прошивки  ▾")
            _fw_bar.setCursor(Qt.PointingHandCursor)
            _fw_bar.setStyleSheet(
                "QPushButton { border-radius: 14px; padding: 10px; font-size: 14px; font-weight: bold; }"
            )
            _fw_bar.clicked.connect(lambda: self.mobile_nav("catalog"))
            _il.addWidget(_fw_bar)
            _il.addWidget(card_widget, 1)''',
    "полоса «Все прошивки» на главном",
    marker="_fw_bar = QPushButton",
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
