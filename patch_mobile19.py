import pathlib, re, sys

p = pathlib.Path("app/main.py")
head = p.read_text()
src = head
fails = []

# 1) находим виджет списка каталога
pos = src.find("self.page_catalog = QWidget()")
if pos == -1:
    print("НЕ НАЙДЕН page_catalog")
    sys.exit(1)
seg = src[pos:pos + 6000]
mm = re.search(r"((?:self\.)?\w+)\s*=\s*QListWidget\(\)", seg)
if not mm:
    print("НЕ НАЙДЕН QListWidget рядом с page_catalog. Диагностика:")
    for i, line in enumerate(seg.splitlines()):
        if "QListWidget" in line:
            print("  ", line)
    sys.exit(1)
fullname = mm.group(1)
assign_pos = pos + mm.start()
line_end = src.find("\n", assign_pos)
indent = re.match(r"[ \t]*", src[assign_pos:]).group(0)
if "QTableWidgetItem" in seg:
    print("ВНИМАНИЕ: рядом с каталогом используется QTableWidgetItem — обёртка нумерации может сломать тип. Прекращаю без правок.")
    sys.exit(1)

print("найден список каталога:", fullname)

numbering = (
    indent + "_num_state = {\"n\": 0}\n"
    + indent + "_orig_add = " + fullname + ".addItem\n"
    + indent + "def _num_add(item):\n"
    + indent + "    _num_state[\"n\"] += 1\n"
    + indent + "    _orig_add(f\"{_num_state['n']}. {item}\")\n"
    + indent + fullname + ".addItem = _num_add\n"
    + indent + "_orig_clear = " + fullname + ".clear\n"
    + indent + "def _num_clear():\n"
    + indent + "    _num_state[\"n\"] = 0\n"
    + indent + "    _orig_clear()\n"
    + indent + fullname + ".clear = _num_clear\n"
)
src = src[:line_end + 1] + numbering + src[line_end + 1:]
print("patched: нумерация прошивок в каталоге")

# 2) зелёная грань у карточки прошивки (оба места стиля: создание + перекраска)
old_style = 'border-radius: 8px; padding: 10px;")'
new_style = 'border-radius: 8px; padding: 10px; border-left: 3px solid #2ecc71;")'
n = src.count(old_style)
src = src.replace(old_style, new_style)
print("patched: полоска-акцент карточки, мест:", n)

# 3) название прошивки — акцентный зелёный и чуть крупнее
a1 = 'self.card_title.setStyleSheet(f"font-size: 16px; font-weight: bold; color: {self.T[\'title_fg\']};")'
b1 = 'self.card_title.setStyleSheet("font-size: 17px; font-weight: bold; color: #2ecc71;")'
if a1 in src:
    src = src.replace(a1, b1)
    print("patched: заголовок карточки (создание)")
elif b1 in src:
    print("уже пропатчено: заголовок карточки (создание)")
else:
    fails.append("card_title создание")

a2 = '_s("card_title", f"font-size: 16px; font-weight: bold; color: {T[\'title_fg\']};")'
b2 = '_s("card_title", "font-size: 17px; font-weight: bold; color: #2ecc71;")'
if a2 in src:
    src = src.replace(a2, b2)
    print("patched: заголовок карточки (перекраска)")
elif b2 in src:
    print("уже пропатчено: заголовок карточки (перекраска)")
else:
    fails.append("card_title перекраска")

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
