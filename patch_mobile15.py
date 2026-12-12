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

# 1) шестерёнка в строке порта (на главном)
sub(
    '''        if IS_ANDROID:
            _pl.setText("Порт: USB")
            self.port_combo.hide()
            self.btn_refresh.hide()''',
    '''        self._gear_btn = QPushButton("⚙")
        self._gear_btn.setFixedSize(38, 32)
        self._gear_btn.setCursor(Qt.PointingHandCursor)
        self._gear_btn.setStyleSheet("QPushButton { border-radius: 16px; font-size: 16px; padding: 2px; }")
        self._gear_btn.clicked.connect(lambda: self.mobile_nav("settings"))
        port_row.addWidget(self._gear_btn)
        if IS_ANDROID:
            _pl.setText("Порт: USB")
            self.port_combo.hide()
            self.btn_refresh.hide()''',
    "шестерёнка в строке порта",
    marker="self._gear_btn = QPushButton",
)

# 2) на главном topbar не показываем — там шестерёнка уже в строке порта
sub(
    '''        _topbar = getattr(self, "_topbar", None)
        if _topbar is not None:
            _topbar.setVisible(True)''',
    '''        _topbar = getattr(self, "_topbar", None)
        if _topbar is not None:
            _topbar.setVisible(page != "main")''',
    "topbar скрыт на главном",
    marker='_topbar.setVisible(page != "main")',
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
