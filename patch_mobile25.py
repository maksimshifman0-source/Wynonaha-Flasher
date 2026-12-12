import pathlib, sys

p = pathlib.Path("app/main.py")
head = p.read_text()
src = head

old = '''            def _num_add(item):
                _num_state["n"] += 1
                _txt = item.text() if hasattr(item, "text") else str(item)
                _orig_add(f"{_num_state['n']}. {_txt}")'''

new = '''            def _num_add(item):
                _num_state["n"] += 1
                if hasattr(item, "setText"):
                    item.setText(f"{_num_state['n']}. {item.text()}")
                    _orig_add(item)
                else:
                    _orig_add(f"{_num_state['n']}. {item}")'''

c = src.count(old)
print("найдено блоков нумерации:", c)
if c != 1:
    print("ожидался один блок — правлю по вхождению, найдено:", c)
    if c == 0:
        sys.exit(1)
src = src.replace(old, new)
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
