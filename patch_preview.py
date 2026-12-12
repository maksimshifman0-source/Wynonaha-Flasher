import pathlib

p = pathlib.Path("app/main.py")
src = p.read_text()

# 1) расширяем флаг: IS_ANDROID теперь включает и режим превью на десктопе
old = 'IS_ANDROID = bool(os.environ.get("ANDROID_ARGUMENT"))'
new = (
    'ANDROID_REAL = bool(os.environ.get("ANDROID_ARGUMENT"))\n'
    'IS_ANDROID = ANDROID_REAL or os.environ.get("WYNONAHA_PHONE_PREVIEW") == "1"\n'
    'PHONE_PREVIEW = IS_ANDROID and not ANDROID_REAL'
)
if old in src:
    src = src.replace(old, new, 1)
    print("patched: флаг платформы с режимом превью")
elif "PHONE_PREVIEW" in src:
    print("уже пропатчено")
else:
    raise SystemExit("якорь IS_ANDROID не найден")

# 2) в режиме превью окно получает размер телефона 360x780 и центруется
anchor = "else:\n            self.setMinimumSize(360, 480)"
if anchor in src and "PHONE_PREVIEW" not in src.split(anchor)[0][-200:]:
    src = src.replace(
        anchor,
        anchor
        + "\n        if PHONE_PREVIEW:"
        + "\n            _scr = QApplication.primaryScreen().availableGeometry()"
        + "\n            self.resize(360, min(780, _scr.height() - 40))",
        1,
    )
    print("patched: превью-окно 360x780")
else:
    print("якорь превью не найден — проверим вручную")

p.write_text(src)
print("готово:", p)
