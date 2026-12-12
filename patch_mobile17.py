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

# 1) дублирующая шестерёнка в topbar больше не нужна
sub(
    '''        _gear = QPushButton("⚙")
        _gear.setFixedSize(40, 36)
        _gear.setCursor(Qt.PointingHandCursor)
        _gear.setStyleSheet("QPushButton { border-radius: 18px; font-size: 17px; padding: 4px; }")
        _gear.clicked.connect(lambda: self.mobile_nav("settings"))
        _tl.addWidget(_gear)''',
    '',
    "шестерёнка из topbar убрана",
    marker="_back = QPushButton",
)

# 2) применяем мобильную тему: палитра + единый QSS
replace_method("apply_theme", '''
    def apply_theme(self, name):
        self.theme_name = name if name in THEMES else "dark"
        self.T = dict(THEMES.get("dark", {}))
        app = QApplication.instance()
        app.setStyle("Fusion")
        pal = app.palette()
        _dk = self.theme_name == "dark"
        pal.setColor(QPalette.Window, QColor(37, 37, 37) if _dk else QColor(62, 62, 62))
        pal.setColor(QPalette.Base, QColor(45, 45, 45) if _dk else QColor(70, 70, 70))
        pal.setColor(QPalette.AlternateBase, QColor(53, 53, 53) if _dk else QColor(78, 78, 78))
        pal.setColor(QPalette.Button, QColor(53, 53, 53) if _dk else QColor(78, 78, 78))
        pal.setColor(QPalette.ToolTipBase, QColor(60, 60, 60))
        pal.setColor(QPalette.Highlight, QColor(46, 204, 113))
        pal.setColor(QPalette.HighlightedText, QColor(255, 255, 255))
        for _role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText, QPalette.ToolTipText):
            pal.setColor(_role, QColor(222, 222, 222))
        app.setPalette(pal)
        app.setStyleSheet(MOBILE_QSS if IS_ANDROID else "")
''', "тема с мобильным QSS")

# 3) сам QSS — константой на уровне модуля, рядом с THEMES
if "MOBILE_QSS" not in src:
    anchor = "def apply_theme"
    m = src.find("\n\n    def ")
    # вставляем константу перед классом: найдём строку "THEMES = " и поставим после её закрывающей скобки
    import re as _re
    mm = _re.search(r"^THEMES\s*=\s*\{", src, _re.M)
    if mm:
        # найдём конец словаря THEMES
        idx = mm.start()
        depth = 0
        end = None
        for i in range(idx, len(src)):
            c = src[i]
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    end = i
                    break
        if end:
            const = '''

MOBILE_QSS = """
* { outline: none; }
QWidget { color: #e8e8ea; font-size: 15px; }
QLabel { background: transparent; }
QLineEdit, QComboBox {
    background-color: #1f2127;
    border: 1px solid #353945;
    border-radius: 12px;
    padding: 10px 12px;
    selection-background-color: #2ecc71;
}
QLineEdit:focus, QComboBox:focus { border-color: #2ecc71; }
QListWidget {
    background-color: #262930;
    border: 1px solid #353945;
    border-radius: 12px;
    padding: 6px;
}
QListWidget::item { padding: 12px 8px; border-radius: 8px; }
QListWidget::item:selected { background-color: #2ecc71; color: #101410; }
QPushButton {
    background-color: #2e323b;
    color: #e8e8ea;
    border: none;
    border-radius: 12px;
    padding: 10px 14px;
    font-weight: 600;
}
QPushButton:pressed { background-color: #3a3f4a; }
QPushButton:disabled { color: #6b707a; }
QPlainTextEdit, QTextEdit { border-radius: 12px; padding: 8px; }
QRadioButton { padding: 10px 4px; spacing: 10px; background: transparent; }
QRadioButton::indicator { width: 20px; height: 20px; border-radius: 10px; border: 2px solid #3a3f4a; background: #1f2127; }
QRadioButton::indicator:checked { border: 6px solid #2ecc71; background: #ffffff; }
QCheckBox { padding: 8px 4px; spacing: 10px; }
QTabWidget::pane { border: none; }
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { background: transparent; width: 4px; margin: 0; }
QScrollBar::handle:vertical { background: #3a3f4a; border-radius: 2px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical, QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { height: 0; background: transparent; }
QScrollBar:horizontal { background: transparent; height: 4px; }
QScrollBar::handle:horizontal { background: #3a3f4a; border-radius: 2px; min-width: 30px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal, QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { width: 0; background: transparent; }
QMessageBox { background-color: #262930; }
"""
'''
            src = src[:end + 1] + const + src[end + 1:]
            print("patched: константа MOBILE_QSS")
        else:
            print("НЕ НАЙДЕН конец словаря THEMES")
            fails.append("MOBILE_QSS")
    else:
        print("НЕ НАЙДЕН словарь THEMES")
        fails.append("MOBILE_QSS")
else:
    print("уже пропатчено: константа MOBILE_QSS")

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
