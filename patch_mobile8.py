import pathlib, sys

p = pathlib.Path("app/main.py")
head = p.read_text()
src = head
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

# 1) фильтры: заголовки, кружки, прокрутка
sub(
    '''        if IS_ANDROID:
            self.page_filters = QWidget()
            _fl = QVBoxLayout(self.page_filters)
            _fl.setContentsMargins(8, 8, 8, 8)
            _fl.addLayout(grid)
            _btn_apply = QPushButton("Показать результаты")
            _btn_apply.clicked.connect(lambda: self.mobile_nav("catalog"))
            _fl.addWidget(_btn_apply)''',
    '''        if IS_ANDROID:
            from PySide6.QtWidgets import QScrollArea, QFrame, QRadioButton
            self.page_filters = QWidget()
            _fl = QVBoxLayout(self.page_filters)
            _fl.setContentsMargins(0, 0, 0, 0)
            _fl.setSpacing(0)
            _scf = QScrollArea()
            _scf.setWidgetResizable(True)
            _scf.setFrameShape(QFrame.NoFrame)
            _finner = QWidget()
            _fil = QVBoxLayout(_finner)
            _fil.setContentsMargins(14, 8, 14, 8)
            _fil.setSpacing(4)

            def _sec(title):
                _h = QLabel(title)
                _h.setStyleSheet("font-size: 15px; font-weight: bold; margin-top: 10px;")
                _fil.addWidget(_h)

            _sec("Поиск")
            self.search_edit.setParent(None)
            self.search_edit.setPlaceholderText("Название прошивки...")
            _fil.addWidget(self.search_edit)

            def _radio_group(combo):
                for _i in range(combo.count()):
                    _rb = QRadioButton(combo.itemText(_i))
                    _rb.setChecked(_i == combo.currentIndex())
                    _rb.setStyleSheet("QRadioButton { padding: 6px 2px; }")
                    _rb.toggled.connect(
                        lambda _c, idx=_i, cb=combo: cb.setCurrentIndex(idx) if _c else None
                    )
                    _fil.addWidget(_rb)

            _sec("Раздел")
            _radio_group(self.section_filter)
            _sec("Тип")
            _radio_group(self.type_filter)
            _sec("Чип")
            _radio_group(self.chip_filter)
            _sec("Форма")
            _radio_group(self.form_filter)
            _sec("PSRAM")
            _radio_group(self.psram_filter)
            _fil.addStretch(1)
            _scf.setWidget(_finner)
            _fl.addWidget(_scf, 1)
            _btn_apply = QPushButton("Показать результаты")
            _btn_apply.setStyleSheet(
                "QPushButton { border-radius: 18px; padding: 12px; font-size: 15px; font-weight: bold; }"
            )
            _btn_apply.clicked.connect(lambda: self.mobile_nav("catalog"))
            _fl.addWidget(_btn_apply)''',
    "фильтры: секции и кружки",
    marker="_radio_group(self.section_filter)",
)

# 2) главный экран: прокрутка, чтобы ничего не обрезалось
sub(
    '''            layout.addWidget(right_panel)
            layout.addWidget(card_widget, 1)''',
    '''            from PySide6.QtWidgets import QScrollArea, QFrame
            _sc = QScrollArea()
            _sc.setWidgetResizable(True)
            _sc.setFrameShape(QFrame.NoFrame)
            _inner = QWidget()
            _il = QVBoxLayout(_inner)
            _il.setContentsMargins(0, 0, 0, 0)
            _il.setSpacing(6)
            _il.addWidget(right_panel)
            _il.addWidget(card_widget, 1)
            _il.addStretch(1)
            _sc.setWidget(_inner)
            layout.addWidget(_sc, 1)''',
    "прокрутка главного экрана",
    marker="_sc = QScrollArea()",
)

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
