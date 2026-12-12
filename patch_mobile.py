import pathlib, sys, re

p = pathlib.Path("app/main.py")
src = p.read_text()
fails = []

def sub(old, new, label):
    global src
    if old not in src:
        fails.append(label)
        return
    src = src.replace(old, new, 1)
    print("patched:", label)

# 1) флаг платформы на уровне модуля
if "IS_ANDROID" not in src:
    m = re.search(r"^class ", src, flags=re.M)
    assert m, "не найдено место для вставки IS_ANDROID"
    src = src[:m.start()] + (
        "IS_ANDROID = bool(os.environ.get(\"ANDROID_ARGUMENT\"))\n\n\n"
    ) + src[m.start():]
    print("patched: IS_ANDROID")

# 2) окно с pixmap: геометрия только для десктопа
sub(
    """        self.setMinimumSize(1000, 640)
        self._settings = QSettings("Wynonaha", "Flasher")
        _scr = QApplication.primaryScreen().availableGeometry()
        _geom = self._settings.value("win/geom")
        if _geom is not None:
            self.restoreGeometry(_geom)
        else:
            self.resize(min(1200, _scr.width() - 40), min(760, _scr.height() - 40))
        self.resize(1075, 700)""",
    """        if not IS_ANDROID:
            self.setMinimumSize(1000, 640)
        self._settings = QSettings("Wynonaha", "Flasher")
        if not IS_ANDROID:
            _scr = QApplication.primaryScreen().availableGeometry()
            _geom = self._settings.value("win/geom")
            if _geom is not None:
                self.restoreGeometry(_geom)
            else:
                self.resize(min(1200, _scr.width() - 40), min(760, _scr.height() - 40))
            self.resize(1075, 700)""",
    "окно-1: геометрия только для десктопа",
)

# 3) главное окно: минимум 1289 только для десктопа
sub(
    """        self.resize(1289, 800)
        self.setMinimumWidth(1289)""",
    """        if not IS_ANDROID:
            self.resize(1289, 800)
            self.setMinimumWidth(1289)
        else:
            self.setMinimumSize(360, 480)""",
    "главное окно: минимум 1289 только для десктопа",
)

# 4) главное окно: не восстанавливать десктопную геометрию на Android
sub(
    """        geo = self.settings.get("window_geometry")
        if geo:""",
    """        geo = self.settings.get("window_geometry")
        if geo and not IS_ANDROID:""",
    "главное окно: пропустить restoreGeometry на Android",
)

# 5) прогресс-бар
sub(
    """        self.progress_bar.setFixedWidth(300)""",
    """        if not IS_ANDROID:
            self.progress_bar.setFixedWidth(300)""",
    "прогресс-бар: адаптивная ширина",
)

# 6) плитки галереи: гибкий поиск по регулярке, не завися от отступов
lines = src.splitlines()
out = []
for i, ln in enumerate(lines):
    m = re.search(r"^(\s*)btn\.setFixedSize\(120, 120\)", ln)
    if m:
        ind = m.group(1)
        out.append(f"{ind}_tile = 96 if IS_ANDROID else 120")
        out.append(f"{ind}btn.setFixedSize(_tile, _tile)")
        if i + 1 < len(lines) and "setIconSize" in lines[i + 1]:
            out.append(f"{ind}btn.setIconSize(QSize(_tile - 10, _tile - 10))")
            lines[i + 1] = ""
        print("patched: плитки галереи: адаптивный размер")
    else:
        out.append(ln)
src = "\n".join(out)

if fails:
    print("НЕ НАЙДЕНЫ якоря:", fails)

p.write_text(src)
print("готово:", p)
