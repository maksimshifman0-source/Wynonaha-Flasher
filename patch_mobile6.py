import pathlib, re, sys

p = pathlib.Path("app/main.py")
head = p.read_text()
src = head
fails = []

# диагностика на память
for pat in ["setCentralWidget", "_nav_btns", "tabBar().hide()", "addWidget(self.tabs", "def mobile_nav"]:
    nums = [i + 1 for i, l in enumerate(src.splitlines()) if pat in l]
    print("диагностика:", pat, "->", nums)

# 1) удалить старый блок навигации, если он затесался не туда
def remove_old_nav(src):
    lines = src.split("\n")
    idx = next((i for i, l in enumerate(lines) if "_nav = QWidget()" in l), None)
    if idx is None:
        return src, False, "нет старого блока"
    i0 = None
    for i in range(idx, max(-1, idx - 30), -1):
        if lines[i].strip() == "if IS_ANDROID:":
            i0 = i
            break
    if i0 is None:
        return src, False, "не найдено начало блока"
    i1 = next((j for j in range(i0, min(i0 + 45, len(lines))) if 'self.mobile_nav("main")' in lines[j]), None)
    if i1 is None:
        return src, False, "не найден конец блока"
    k = i1 + 1
    while k < len(lines) and not lines[k].strip():
        k += 1
    if k < len(lines) and "setCentralWidget(_central)" in lines[k]:
        i1 = k
        k += 1
        while k < len(lines) and not lines[k].strip():
            k += 1
        if k < len(lines) and lines[k].strip() == "else:":
            k2 = k + 1
            while k2 < len(lines) and not lines[k2].strip():
                k2 += 1
            if k2 < len(lines) and "setCentralWidget(self.tabs)" in lines[k2]:
                i1 = k2
    del lines[i0:i1 + 1]
    return "\n".join(lines), True, f"удалены строки {i0 + 1}-{i1 + 1}"

if "_nav = QWidget()" in src:
    src, ok, msg = remove_old_nav(src)
    print("старая навигация:", msg)
    if not ok:
        fails.append("удаление старой навигации")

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

# 2) страницы Каталог и Фильтры — теперь реально во вкладки
sub(
    '''            layout.addWidget(right_panel)
            layout.addWidget(card_widget, 1)
            self.tabs.addTab(tab, "Прошивки")''',
    '''            layout.addWidget(right_panel)
            layout.addWidget(card_widget, 1)
            self.tabs.addTab(tab, "Прошивки")
            self.tabs.addTab(self.page_catalog, "Каталог")
            self.tabs.addTab(self.page_filters, "Фильтры")''',
    "вкладки Каталог и Фильтры",
    marker='self.tabs.addTab(self.page_catalog',
)

# 3) строка ввода монитора — тоньше на телефоне
sub(
    '''            layout.addWidget(right_panel)''',
    '''            self.input_field.setMaximumHeight(40)
            layout.addWidget(right_panel)''',
    "тонкая строка ввода",
    marker="self.input_field.setMaximumHeight(40)",
)

# 4) метод сборки нижней навигации — вызовется, когда все вкладки уже созданы
if "def _build_mobile_nav" in src:
    print("уже пропатчено: метод _build_mobile_nav")
else:
    anchor = "    def create_admin_tab(self):"
    if anchor in src:
        method = (
            '    def _build_mobile_nav(self):\n'
            '        if not IS_ANDROID or getattr(self, "_nav_built", False):\n'
            '            return\n'
            '        self._nav_built = True\n'
            '        _nav = QWidget()\n'
            '        _nl = QHBoxLayout(_nav)\n'
            '        _nl.setContentsMargins(8, 6, 8, 6)\n'
            '        self._nav_btns = {}\n'
            '        def _mk(text, page):\n'
            '            b = QPushButton(text)\n'
            '            b.setCheckable(True)\n'
            '            b.clicked.connect(lambda _c=False, pg=page: self.mobile_nav(pg))\n'
            '            _nl.addWidget(b, 1)\n'
            '            self._nav_btns[page] = b\n'
            '        _mk("Все прошивки", "catalog")\n'
            '        _mk("Фильтры", "filters")\n'
            '        _mk("Настройки", "settings")\n'
            '        _central = QWidget()\n'
            '        _cl = QVBoxLayout(_central)\n'
            '        _cl.setContentsMargins(0, 0, 0, 0)\n'
            '        _cl.addWidget(self.tabs, 1)\n'
            '        _cl.addWidget(_nav)\n'
            '        self.setCentralWidget(_central)\n'
            '        self.tabs.tabBar().hide()\n'
            '        self.mobile_nav("main")\n\n'
        )
        src = src.replace(anchor, method + anchor, 1)
        print("patched: метод _build_mobile_nav")
    else:
        print("НЕ НАЙДЕН якорь: create_admin_tab")
        fails.append("create_admin_tab")

# 5) отложенный вызов навигации в конце __init__
calls = list(re.finditer(r"^([ \t]+)self\.create_settings_tab\(\)[ \t]*$", src, re.M))
if "_QTimerNav" in src:
    print("уже пропатчено: вызов навигации")
elif len(calls) == 1:
    m = calls[0]
    ins = (
        m.group(0) + "\n"
        + m.group(1) + "if IS_ANDROID:\n"
        + m.group(1) + "    from PySide6.QtCore import QTimer as _QTimerNav\n"
        + m.group(1) + "    _QTimerNav.singleShot(0, self._build_mobile_nav)"
    )
    src = src[:m.start()] + ins + src[m.end():]
    print("patched: вызов навигации")
else:
    print("НЕ ОДНОЗНАЧНО вызов create_settings_tab, совпадений:", len(calls))
    fails.append("вызов навигации")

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
