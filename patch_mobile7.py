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

# 1) монитор не наезжает: ужимаем высоту и снимаем десктопный минимум
sub(
    "            self.monitor_log.setMaximumHeight(130)",
    "            self.monitor_log.setMinimumHeight(60)\n"
    "            self.monitor_log.setMaximumHeight(120)",
    "высота монитора",
    marker="self.monitor_log.setMinimumHeight(60)",
)

# 2) новая _build_mobile_nav: верхняя панель со стрелкой назад + скруглённые кнопки
replace_method("_build_mobile_nav", '''
    def _build_mobile_nav(self):
        if not IS_ANDROID or getattr(self, "_nav_built", False):
            return
        self._nav_built = True
        _topbar = QWidget()
        _tl = QHBoxLayout(_topbar)
        _tl.setContentsMargins(8, 4, 8, 4)
        _back = QPushButton("←")
        _back.setFixedSize(44, 36)
        _back.setCursor(Qt.PointingHandCursor)
        _back.setStyleSheet("QPushButton { border-radius: 18px; font-size: 16px; font-weight: bold; padding: 4px; }")
        _back.clicked.connect(lambda: self.mobile_nav("main"))
        _tl.addWidget(_back)
        _tl.addSpacing(10)
        self._page_title = QLabel("")
        self._page_title.setStyleSheet("font-size: 17px; font-weight: bold;")
        _tl.addWidget(self._page_title, 1)
        _nav = QWidget()
        _nl = QHBoxLayout(_nav)
        _nl.setContentsMargins(10, 6, 10, 10)
        _nl.setSpacing(8)
        self._nav_btns = {}
        _nav_style = (
            "QPushButton { border-radius: 18px; padding: 10px 6px; font-size: 14px; font-weight: bold; }"
            "QPushButton:checked { border: 2px solid #27ae60; }"
        )
        def _mk(text, page):
            b = QPushButton(text)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(_nav_style)
            b.clicked.connect(lambda _c=False, pg=page: self.mobile_nav(pg))
            _nl.addWidget(b, 1)
            self._nav_btns[page] = b
        _mk("Все прошивки", "catalog")
        _mk("Фильтры", "filters")
        _mk("Настройки", "settings")
        _central = QWidget()
        _cl = QVBoxLayout(_central)
        _cl.setContentsMargins(0, 0, 0, 0)
        _cl.setSpacing(0)
        _cl.addWidget(_topbar)
        _cl.addWidget(self.tabs, 1)
        _cl.addWidget(_nav)
        self.setCentralWidget(_central)
        self.tabs.tabBar().hide()
        self._topbar = _topbar
        _topbar.hide()
        self.mobile_nav("main")
''', "сборка навигации с верхней панелью")

# 3) новый mobile_nav: заголовок, видимость стрелки, плавное затухание страниц
replace_method("mobile_nav", '''
    def mobile_nav(self, page):
        _names = {"main": "Прошивки", "catalog": "Каталог", "filters": "Фильтры", "settings": "Настройки"}
        _titles = {"main": "Wynonaha", "catalog": "Все прошивки", "filters": "Фильтры поиска", "settings": "Настройки"}
        _topbar = getattr(self, "_topbar", None)
        if _topbar is not None:
            _topbar.setVisible(page != "main")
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
''', "переключение страниц с анимацией")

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
