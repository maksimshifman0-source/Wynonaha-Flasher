import pathlib, sys

p = pathlib.Path("app/main.py")
src = p.read_text()

# 1) превью-окно в пропорциях vivo X300 (450x1010 логических)
old_prev = "self.resize(360, min(780, _scr.height() - 40))"
if old_prev in src:
    src = src.replace(old_prev, "self.resize(450, min(1010, _scr.height() - 40))", 1)
    print("patched: превью под пропорции X300 (450x1010)")
elif "450, min(1010" in src:
    print("уже пропатчено: превью")
else:
    print("якорь превью не найден")

# 2) перенос слов для всех лейблов приложения
anchor = "        self.create_custom_tab()\n        self.create_settings_tab()"
if "findChildren(QLabel)" in src:
    print("уже пропатчено: перенос слов")
elif anchor in src:
    src = src.replace(
        anchor,
        anchor
        + "\n        for _l in self.findChildren(QLabel):"
        + "\n            _l.setWordWrap(True)",
        1,
    )
    print("patched: перенос слов для всех QLabel")
else:
    print("якорь create_*_tab не найден")
    sys.exit(1)

p.write_text(src)
print("готово:", p)
