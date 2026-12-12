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

# на Android вместо селектора порта — короткая строка
sub(
    '''        port_row.addWidget(QLabel("Порт:"))
        self.port_combo = QComboBox()
        self.port_combo.currentIndexChanged.connect(self.on_port_combo_changed)
        port_row.addWidget(self.port_combo, 1)
        self.btn_refresh = QPushButton("Обновить")
        self.btn_refresh.clicked.connect(self.refresh_ports)
        port_row.addWidget(self.btn_refresh)''',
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
    "порт: только строка на Android",
    marker='port_row.addWidget(QLabel("Порт: USB"))',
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
