import pathlib, re, sys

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

# 1) минимальные ширины — только десктоп (иначе горизонтальный скролл)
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

# 2) каталог и фильтры — отдельные страницы мобильной навигации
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

# 3) метка лога — даём ей имя, чтобы спрятать на телефоне
sub(
    '        card_layout.addWidget(QLabel("Лог прошивки:"))',
    '        _log_label = QLabel("Лог прошивки:")\n        card_layout.addWidget(_log_label)',
    "метка лога",
    marker="_log_label = QLabel",
)

# 4) мобильный порядок: монитор сверху, карточка снизу; каталог и фильтры — в страницы
sub(
    '''        left_split.addWidget(right_panel)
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
        self.tabs.addTab(tab, "Прошивки")''',
    '''        if IS_ANDROID:
            _log_label.hide()
            self.flash_log.hide()
            self.monitor_log.setMaximumHeight(130)
            layout.addWidget(right_panel)
            layout.addWidget(card_widget, 1)
            self.tabs.addTab(tab, "Прошивки")
            self.tabs.addTab(self.page_catalog, "Каталог")
            self.tabs.addTab(self.page_filters, "Фильтры")
            return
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
        self.tabs.addTab(tab, "Прошивки")''',
    "мобильный порядок блоков",
    marker="self.monitor_log.setMaximumHeight(130)",
)

# 5) метод переключения страниц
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
        print("НЕ НАЙДЕН якорь: create_admin_tab (для метода mobile_nav)")
        fails.append("create_admin_tab")

# 6) нижняя панель навигации — находим, куда вставить
def nav_body(container):
    L = [
        "            self.tabs.tabBar().hide()",
        "            from PySide6.QtCore import QTimer as _QT",
        "            def _build_mobile_nav():",
        "                for i in reversed(range(self.tabs.count())):",
        '                    if self.tabs.tabText(i) == "Конструктор":',
        "                        self.tabs.removeTab(i)",
        "                _nav = QWidget()",
        "                _nl = QHBoxLayout(_nav)",
        "                _nl.setContentsMargins(8, 6, 8, 6)",
        "                self._nav_btns = {}",
        "                def _mk(text, page):",
        "                    b = QPushButton(text)",
        "                    b.setCheckable(True)",
        "                    b.clicked.connect(lambda _c=False, pg=page: self.mobile_nav(pg))",
        "                    _nl.addWidget(b, 1)",
        "                    self._nav_btns[page] = b",
        '                _mk("Все прошивки", "catalog")',
        '                _mk("Фильтры", "filters")',
        '                _mk("Настройки", "settings")',
        "                " + container,
        '                self.mobile_nav("main")',
        "            _QT.singleShot(0, _build_mobile_nav)",
    ]
    return "\n".join(L)

if "_build_mobile_nav" in src:
    print("уже пропатчено: навигация")
else:
    m2 = re.search(r"^(\s*)self\.setCentralWidget\(self\.tabs\)\s*$", src, re.M)
    if m2:
        body = (
            "        if IS_ANDROID:\n"
            "            _central = QWidget()\n"
            "            _cl = QVBoxLayout(_central)\n"
            "            _cl.setContentsMargins(0, 0, 0, 0)\n"
            "            _cl.addWidget(self.tabs, 1)\n"
            + nav_body("_cl.addWidget(_nav)") + "\n"
            "            self.setCentralWidget(_central)\n"
            "        else:\n"
            "            self.setCentralWidget(self.tabs)"
        )
        src = src[:m2.start()] + body + src[m2.end():]
        print("patched: нижняя навигация (setCentralWidget)")
    else:
        ms = list(re.finditer(r"^(\s*)(\w+)\.addWidget\(self\.tabs[^\n]*$", src, re.M))
        if len(ms) == 1:
            m = ms[0]
            body = m.group(0) + "\n        if IS_ANDROID:\n" + nav_body(f"{m.group(2)}.addWidget(_nav)")
            src = src[:m.start()] + body + src[m.end():]
            print("patched: нижняя навигация (addWidget)")
        elif len(ms) > 1:
            print("НЕ ОДНОЗНАЧНО: несколько мест добавления self.tabs:")
            for m in ms:
                print("   строка ~", src[:m.start()].count("\n") + 1, ":", m.group(0).strip())
        else:
            print("НЕ НАЙДЕНО место добавления self.tabs — пришли вывод:")
            print("   grep -n 'setCentralWidget\\|addWidget(self.tabs\\|QTabWidget' app/main.py")

if fails:
    print("ТРЕБУЮТ ВНИМАНИЯ:", fails)
    sys.exit(1)
p.write_text(src)
print("готово:", p)
