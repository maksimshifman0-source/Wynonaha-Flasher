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

def replace_method(name, new_body, label):
    global src
    start = src.find("    def " + name + "(")
    if start == -1:
        print("НЕ НАЙДЕН метод:", name)
        fails.append(label)
        return
    nxt = src.find("\n    def ", start + 1)
    if nxt == -1:
        print("НЕ НАЙДЕН конец метода:", name)
        fails.append(label)
        return
    src = src[:start] + new_body.rstrip() + "\n\n" + src[nxt + 1:]
    print("patched:", label)

# 1) порт на Android: комбобокс и кнопка существуют, но спрятаны — код не ломается
sub(
    '''        if IS_ANDROID:
            port_row.addWidget(QLabel("Порт: USB"))
        else:
            port_row.addWidget(QLabel("Порт:"))
            self.port_combo = QComboBox()
            self.port_combo.currentIndexChanged.connect(self.on_port_combo_changed)
            port_row.addWidget(self.port_combo, 1)
            self.btn_refresh = QPushButton("Обновить")
            self.btn_refresh.clicked.connect(self.refresh_ports)
            port_row.addWidget(self.btn_refresh)''',
    '''        _pl = QLabel("Порт:")
        port_row.addWidget(_pl)
        self.port_combo = QComboBox()
        self.port_combo.currentIndexChanged.connect(self.on_port_combo_changed)
        port_row.addWidget(self.port_combo, 1)
        self.btn_refresh = QPushButton("Обновить")
        self.btn_refresh.clicked.connect(self.refresh_ports)
        port_row.addWidget(self.btn_refresh)
        if IS_ANDROID:
            _pl.setText("Порт: USB")
            self.port_combo.hide()
            self.btn_refresh.hide()''',
    "порт: прячу селектор на Android",
    marker='_pl.setText("Порт: USB")',
)

# 2) запоминаем карточку для перекраски при смене темы
sub(
    '        card_widget.setStyleSheet(f"background-color: {self.T[\'card_bg\']}; border-radius: 8px; padding: 10px;")',
    '        card_widget.setStyleSheet(f"background-color: {self.T[\'card_bg\']}; border-radius: 8px; padding: 10px;")\n        self._card_widget = card_widget',
    "ссылка на карточку",
    marker="self._card_widget = card_widget",
)

# 3) смена темы без перезапуска: палитра сразу + перекраска виджетов
replace_method("set_theme", '''
    def set_theme(self, name):
        self.settings["theme"] = name
        self.save_settings()
        self.apply_theme(name)
        self._retheme_widgets()
''', "set_theme без перезапуска")

if "    def _retheme_widgets(self" not in src:
    anchor = "    def closeEvent(self, event):"
    method = (
        '    def _retheme_widgets(self):\n'
        '        T = self.T\n'
        '        def _s(attr, style):\n'
        '            w = getattr(self, attr, None)\n'
        '            if w is not None:\n'
        '                w.setStyleSheet(style)\n'
        '        cw = getattr(self, "_card_widget", None)\n'
        '        if cw is not None:\n'
        '            cw.setStyleSheet(f"background-color: {T[\'card_bg\']}; border-radius: 8px; padding: 10px;")\n'
        '        _s("card_title", f"font-size: 16px; font-weight: bold; color: {T[\'title_fg\']};")\n'
        '        _s("card_desc", f"background-color: {T[\'card_bg\']}; color: {T[\'card_text\']}; border: none;")\n'
        '        _s("flash_log", f"background-color: {T[\'flashlog_bg\']}; color: {T[\'flashlog_fg\']};")\n'
        '        _s("chip_label", f"color: {T[\'muted\']}; font-size: 11px;")\n'
        '        _s("monitor_log", f"background-color: {T[\'monitor_bg\']}; color: {T[\'monitor_fg\']};")\n'
        '        _s("btn_erase", f"background-color: transparent; color: {T[\'muted\']}; border: 1px solid {T[\'border\']}; padding: 6px 12px; border-radius: 6px; font-size: 12px;")\n\n'
    )
    if anchor in src:
        src = src.replace(anchor, method + anchor, 1)
        print("patched: метод _retheme_widgets")
    else:
        print("НЕ НАЙДЕН якорь: closeEvent")
        fails.append("_retheme_widgets")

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
