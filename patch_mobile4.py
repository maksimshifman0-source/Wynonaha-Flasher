import pathlib, sys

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

# 1) минимальные ширины карточки и монитора — только десктоп
sub(
    "        card_widget.setMinimumWidth(430)",
    "        if not IS_ANDROID:\n            card_widget.setMinimumWidth(430)",
    "мин. ширина карточки",
)
sub(
    "        self.monitor_log.setMinimumWidth(380)",
    "        if not IS_ANDROID:\n            self.monitor_log.setMinimumWidth(380)",
    "мин. ширина монитора",
)

# 2) восстановление сохранённых пропорций — только десктоп
sub(
    """        try:
            _saved = self._settings.value("left/sizes")
            if _saved:
                left_split.setSizes([int(s) for s in _saved])
        except (AttributeError, TypeError, ValueError):
            pass""",
    """        if not IS_ANDROID:
            try:
                _saved = self._settings.value("left/sizes")
                if _saved:
                    left_split.setSizes([int(s) for s in _saved])
            except (AttributeError, TypeError, ValueError):
                pass""",
    "пропорции left_split только для десктопа",
)

# 3) порядок блоков: на Android каталог -> карточка -> монитор
old_order = """        left_split.addWidget(right_panel)
        left_split.addWidget(card_widget)
        left_split.setSizes([400, 340])
        h_split.addWidget(left_split)
        h_split.addWidget(top_left)"""
new_order = """        if IS_ANDROID:
            left_split.addWidget(card_widget)
            left_split.addWidget(right_panel)
            left_split.setSizes([420, 380])
            h_split.addWidget(top_left)
            h_split.addWidget(left_split)
            h_split.setSizes([380, 620])
        else:
            left_split.addWidget(right_panel)
            left_split.addWidget(card_widget)
            left_split.setSizes([400, 340])
            h_split.addWidget(left_split)
            h_split.addWidget(top_left)"""
sub(old_order, new_order, "порядок блоков на Android")

if fails:
    print("НЕ НАЙДЕНЫ якоря:", fails)
    sys.exit(1)

p.write_text(src)
print("готово:", p)
