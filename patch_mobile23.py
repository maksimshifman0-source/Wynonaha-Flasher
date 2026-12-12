import pathlib, sys

p = pathlib.Path("app/main.py")
head = p.read_text()
src = head

def grad(var):
    return ("background: qlineargradient(x1:0, y1:0, x2:1, y2:0, "
            "stop:0 #2ecc71, stop:0.012 #2ecc71, stop:0.02 {" + var + "}, stop:1 {" + var + "}); "
            "border-radius: 8px; padding: 10px;")

pairs = [
    ('f"background-color: {self.T[\'card_bg\']}; border-radius: 8px; padding: 10px; border-left: 3px solid #2ecc71;"',
     'f"' + grad("self.T['card_bg']") + '"'),
    ('f"background-color: {T[\'card_bg\']}; border-radius: 8px; padding: 10px; border-left: 3px solid #2ecc71;"',
     'f"' + grad("T['card_bg']") + '"'),
]
ok = 0
for old, new in pairs:
    c = src.count(old)
    if c:
        src = src.replace(old, new)
        ok += c
print("заменено стилей карточек:", ok)
if ok == 0:
    if "border-left" in src:
        print("остались border-left в строках:",
              [i + 1 for i, l in enumerate(src.splitlines()) if "border-left" in l])
        sys.exit(1)
    print("border-left уже нет")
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
