import pathlib, sys

p = pathlib.Path("app/main.py")
head = p.read_text()
src = head

grad_self = 'background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2ecc71, stop:0.012 #2ecc71, stop:0.02 {self.T[\'card_bg\']}, stop:1 {self.T[\'card_bg\']}); border-radius: 8px; padding: 10px;'
grad_T    = 'background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2ecc71, stop:0.012 #2ecc71, stop:0.02 {T[\'card_bg\']}, stop:1 {T[\'card_bg\']}); border-radius: 8px; padding: 10px;'
plain_self = 'background-color: {self.T[\'card_bg\']}; border-radius: 8px; padding: 10px;'
plain_T    = 'background-color: {T[\'card_bg\']}; border-radius: 8px; padding: 10px;'

ok = 0
for old, new in ((grad_self, plain_self), (grad_T, plain_T)):
    c = src.count(old)
    if c:
        src = src.replace(old, new)
        ok += c
print("заменено на чистый фон:", ok)
if ok == 0:
    print("градиент не найден — файл уже чист?")
    sys.exit(1)
p.write_text(src)

import py_compile
try:
    py_compile.compile(str(p), doraise=True)
    print("СИНТАКСИС OK")
except py_compile.PyCompileError as e:
    print("ОШИБКА СИНТАКСИСА, откатываю:")
    print(e)
    p.write_text(head)
    sys.exit(1)
print("готово:", p)
