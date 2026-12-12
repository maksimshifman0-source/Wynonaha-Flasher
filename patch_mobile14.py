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

# нижнюю панель не добавляем: контент растягивается на весь экран
sub(
    '''        _cl.addWidget(_topbar)
        _cl.addWidget(self.tabs, 1)
        _cl.addWidget(_nav)
        self.setCentralWidget(_central)''',
    '''        _cl.addWidget(_topbar)
        _cl.addWidget(self.tabs, 1)
        self.setCentralWidget(_central)''',
    "нижняя панель убрана",
    marker="self.setCentralWidget(_central)\n        self.tabs.tabBar().hide()",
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
