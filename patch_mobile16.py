import pathlib, sys

p = pathlib.Path("app/main.py")
head = p.read_text()
src = head
fails = []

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

replace_method("mobile_nav", '''
    def mobile_nav(self, page):
        _names = {"main": "Прошивки", "catalog": "Каталог", "filters": "Фильтры", "settings": "Настройки"}
        _titles = {"main": "", "catalog": "Все прошивки", "filters": "Фильтры поиска", "settings": "Настройки"}
        _topbar = getattr(self, "_topbar", None)
        if _topbar is not None:
            _topbar.setVisible(page != "main")
        _back = getattr(self, "_back_btn", None)
        if _back is not None:
            _back.setVisible(page != "main")
        _pt = getattr(self, "_page_title", None)
        if _pt is not None:
            _pt.setText(_titles.get(page, ""))
        self._nav_page = page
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
''', "mobile_nav без мёртвых кнопок")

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
