import pathlib, re, sys

p = pathlib.Path("app/main.py")
head = p.read_text()
src = head

# старая сломанная обёртка (любой отступ)
pat = re.compile(
    r"def _num_add\(item\):\n"
    r"[ \t]+_num_state\[\"n\"\] \+= 1\n"
    r"[ \t]+_orig_add\(f\"\{_num_state\['n'\]\}\. \{item\}\"\)\n"
)
fixed_body = (
    "def _num_add(item):\n"
    "{i}    _num_state[\"n\"] += 1\n"
    "{i}    try:\n"
    "{i}        item.setText(f\"{{_num_state['n']}}. {{item.text()}}\")\n"
    "{i}        _orig_add(item)\n"
    "{i}    except Exception:\n"
    "{i}        _orig_add(f\"{{_num_state['n']}}. {{item}}\")\n"
)
mm = pat.search(src)
if not mm:
    if "item.setText(f\"{_num_state['n']}. {item.text()}\")" in src:
        print("уже пропатчено: обёртка на месте")
        sys.exit(0)
    print("НЕ НАЙДЕНА старая обёртка _num_add")
    sys.exit(1)
# отступ перед "def _num_add"
line_start = src.rfind("\n", 0, mm.start()) + 1
indent = re.match(r"[ \t]*", src[line_start:]).group(0)
new_block = fixed_body.format(i=indent)
src = src[:mm.start()] + new_block.rstrip("\n") + src[mm.end():]
p.write_text(src)
print("patched: обёртка теперь берёт .text() у QListWidgetItem")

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
