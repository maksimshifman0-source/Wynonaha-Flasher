import pathlib, sys

p = pathlib.Path("app/main.py")
head = p.read_text()
lines = head.split("\n")

idx = next((i for i, l in enumerate(lines) if l.strip() == "def _num_add(item):"), None)
if idx is None:
    print("НЕ НАЙДЕН def _num_add(item):")
    sys.exit(1)
indent = lines[idx][:len(lines[idx]) - len(lines[idx].lstrip())]

end = next((i for i in range(idx, min(idx + 10, len(lines))) if '_orig_add(f"' in lines[i]), None)
if end is None:
    print("НЕ НАЙДЕН конец старой обёртки рядом со строкой", idx + 1)
    sys.exit(1)

new_block = [
    indent + "def _num_add(item):",
    indent + "    _num_state[\"n\"] += 1",
    indent + "    _txt = item.text() if hasattr(item, \"text\") else str(item)",
    indent + "    _orig_add(f\"{_num_state['n']}. {_txt}\")",
]
lines[idx:end + 1] = new_block
src = "\n".join(lines)
p.write_text(src)
print("patched: обёртка нумерации переписана (строки", idx + 1, "-", end + 1, ")")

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
