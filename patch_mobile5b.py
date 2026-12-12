import pathlib, sys

p = pathlib.Path("app/main.py")
src = p.read_text()
fails = []

def sub(old, new, label, marker=None):
    global src
    if old in src:
        src = src.replace(old, new, 1)
        print("patched:", label)
    elif (marker or new) in src:
        print("уже пропатчено:", label)
    else:
        print("НЕ НАЙДЕН якорь:", label)
        fails.append(label)

sub(
    "        self.monitor_log.setMinimumWidth(380)",
    "        if not IS_ANDROID:\n            self.monitor_log.setMinimumWidth(380)",
    "мин. ширина монитора",
)
sub(
    "        card_widget.setMinimumWidth(430)",
    "        if not IS_ANDROID:\n            card_widget.setMinimumWidth(430)",
    "мин. ширина карточки",
)

sub(
    '''        tl.addLayout(grid)
        self.catalog_caption = QLabel("Доступные прошивки:")
        tl.addWidget(self.catalog_caption)
        self.catalog_list = QListWidget()
        self.catalog_list.currentItemChanged.connect(self.on_firmware_selected)
        tl.addWidget(self.catalog_list, 1)''',
    '''        if IS_ANDROID:
            self.page_filters = QWidget()
            _fl = QVBoxLayout(self.page_filters)
            _fl.setContentsMargins(8, 8, 8, 8)
            _fl.addLayout(grid)
            _btn_apply = QPushButton("Показать результаты")
            _btn_apply.clicked.connect(lambda: self.mobile_nav("catalog"))
            _fl.addWidget(_btn_apply)

            self.page_catalog = QWidget()
            _cl = QVBoxLayout(self.page_catalog)
            _cl.setContentsMargins(0, 0, 0, 0)
            self.catalog_caption = QLabel("Все прошивки:")
            _cl.addWidget(self.catalog_caption)
            self.catalog_list = QListWidget()
            self.catalog_list.currentItemChanged.connect(self.on_firmware_selected)
            self.catalog_list.itemClicked.connect(lambda _i: self.mobile_nav("main"))
            _cl.addWidget(self.catalog_list, 1)
        else:
            tl.addLayout(grid)
            self.catalog_caption = QLabel("Доступные прошивки:")
            tl.addWidget(self.catalog_caption)
            self.catalog_list = QListWidget()
            self.catalog_list.currentItemChanged.connect(self.on_firmware_selected)
            tl.addWidget(self.catalog_list, 1)''',
    "каталог и фильтры как страницы",
    marker="self.page_filters = QWidget()",
)

sub(
    '        card_layout.addWidget(QLabel("Лог прошивки:"))',
    '        _log_label = QLabel("Лог прошивки:")\n        card_layout.addWidget(_log_label)',
    "метка лога",
    marker="_log_label = QLabel",
)

# порядок блоков: ищем регион по позициям, не по дословному тексту
if "self.monitor_log.setMaximumHeight(130)" in src:
    print("уже пропатчено: порядок блоков")
else:
    start = src.find("        left_split.addWidget(right_panel)")
    em = '        self.tabs.addTab(tab, "Прошивки")'
    end = src.find(em, start) if start != -1 else -1
    if end != -1:
        end += len(em)
        new_block = """        if IS_ANDROID:
            _log_label.hide()
            self.flash_log.hide()
            self.monitor_log.setMaximumHeight(130)
            layout.addWidget(right_panel)
            layout.addWidget(card_widget, 1)
            self.tabs.addTab(tab, "Прошивки")
        else:
            left_split.addWidget(right_panel)
            left_split.addWidget(card_widget)
            left_split.setSizes([400, 340])
            h_split.addWidget(left_split)
            h_split.addWidget(top_left)
            h_split.setStretchFactor(0, 1)
            h_split.setStretchFactor(1, 1)
            h_split.setSizes([560, 560])
            layout.addWidget(h_split, 1)
            from PySide6.QtCore import QTimer
            def _center_split():
                w = h_split.width()
                h_split.setSizes([w // 2, w - w // 2])
            QTimer.singleShot(300, _center_split)
            self.tabs.addTab(tab, "Прошивки")"""
        src = src[:start] + new_block + src[end:]
        print("patched: порядок блоков")
    else:
        print("НЕ НАЙДЕН регион порядка блоков")
        fails.append("порядок блоков")

if "    def mobile_nav(self" not in src:
    anchor = "    def create_admin_tab(self):"
    if anchor in src:
        method = (
            '    def mobile_nav(self, page):\n'
            '        _names = {"main": "Прошивки", "catalog": "Каталог", "filters": "Фильтры", "settings": "Настройки"}\n'
            '        _target = _names.get(page)\n'
            '        for _i in range(self.tabs.count()):\n'
            '            if self.tabs.tabText(_i) == _target:\n'
            '                self.tabs.setCurrentIndex(_i)\n'
            '                break\n'
            '        for _name, _b in getattr(self, "_nav_btns", {}).items():\n'
            '            _b.setChecked(_name == page)\n\n'
        )
        src = src.replace(anchor, method + anchor, 1)
        print("patched: метод mobile_nav")
    else:
        print("НЕ НАЙДЕН якорь: create_admin_tab")
        fails.append("create_admin_tab")
else:
    print("уже пропатчено: метод mobile_nav")

if "_build_mobile_nav" in src:
    print("уже пропатчено: навигация")
else:
    import re as _re
    m2 = _re.search(r"^(\s*)self\.setCentralWidget\(self\.tabs\)\s*$", src, _re.M)
    if m2:
        body = (
            "        if IS_ANDROID:\n"
            "            _central = QWidget()\n"
            "            _cl = QVBoxLayout(_central)\n"
            "            _cl.setContentsMargins(0, 0, 0, 0)\n"
            "            _cl.addWidget(self.tabs, 1)\n"
            "            _nav = QWidget()\n"
            "            _nl = QHBoxLayout(_nav)\n"
            "            _nl.setContentsMargins(8, 6, 8, 6)\n"
            "            self._nav_btns = {}\n"
            "            def _mk(text, page):\n"
            "                b = QPushButton(text)\n"
            "                b.setCheckable(True)\n"
            "                b.clicked.connect(lambda _c=False, pg=page: self.mobile_nav(pg))\n"
            "                _nl.addWidget(b, 1)\n"
            "                self._nav_btns[page] = b\n"
            '            _mk("Все прошивки", "catalog")\n'
            '            _mk("Фильтры", "filters")\n'
            '            _mk("Настройки", "settings")\n'
            "            _cl.addWidget(_nav)\n"
            '            self.tabs.tabBar().hide()\n'
            '            self.mobile_nav("main")\n'
            "            self.setCentralWidget(_central)\n"
            "        else:\n"
            "            self.setCentralWidget(self.tabs)"
        )
        src = src[:m2.start()] + body + src[m2.end():]
        print("patched: нижняя навигация (setCentralWidget)")
    else:
        ms = list(_re.finditer(r"^(\s*)(\w+)\.addWidget\(self\.tabs[^\n]*$", src, _re.M))
        if len(ms) == 1:
            m = ms[0]
            tail = m.group(0) + "\n        if IS_ANDROID:\n"
            tail += (
                "            _nav = QWidget()\n"
                "            _nl = QHBoxLayout(_nav)\n"
                "            _nl.setContentsMargins(8, 6, 8, 6)\n"
                "            self._nav_btns = {}\n"
                "            def _mk(text, page):\n"
                "                b = QPushButton(text)\n"
                "                b.setCheckable(True)\n"
                "                b.clicked.connect(lambda _c=False, pg=page: self.mobile_nav(pg))\n"
                "                _nl.addWidget(b, 1)\n"
                "                self._nav_btns[page] = b\n"
                '            _mk("Все прошивки", "catalog")\n'
                '            _mk("Фильтры", "filters")\n'
                '            _mk("Настройки", "settings")\n'
                f"            {m.group(2)}.addWidget(_nav)\n"
                '            self.tabs.tabBar().hide()\n'
                '            self.mobile_nav("main")\n'
            )
            src = src[:m.start()] + tail + src[m.end():]
            print("patched: нижняя навигация (addWidget)")
        else:
            print("НЕ ОДНОЗНАЧНО место добавления self.tabs")
            fails.append("нижняя навигация")

if fails:
    print("ТРЕБУЮТ ВНИМАНИЯ:", fails)
    sys.exit(1)
p.write_text(src)
print("готово:", p)
