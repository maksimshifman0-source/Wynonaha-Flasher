import pathlib

p = pathlib.Path("app/main.py")
src = p.read_text()

old = "        h_split = QSplitter(Qt.Horizontal)"
new = "        h_split = QSplitter(Qt.Vertical if IS_ANDROID else Qt.Horizontal)"
if old in src:
    src = src.replace(old, new, 1)
    print("patched: главный сплиттер вертикальный на Android")
elif new in src:
    print("уже пропатчено")
else:
    raise SystemExit("якорь h_split не найден")

p.write_text(src)
print("готово:", p)
