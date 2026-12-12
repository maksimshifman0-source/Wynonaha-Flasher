import pathlib, re, sys

p = pathlib.Path("app/main.py")
head = p.read_text()
src = head

if 'MOBILE_QSS = """' in src:
    print("уже пропатчено: константа MOBILE_QSS на месте")
else:
    mm = re.search(r"^THEMES\s*=\s*\{", src, re.M)
    if not mm:
        print("НЕ НАЙДЕН словарь THEMES")
        sys.exit(1)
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
    if end is None:
        print("НЕ НАЙДЕН конец словаря THEMES")
        sys.exit(1)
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
    p.write_text(src)
    print("patched: константа MOBILE_QSS вставлена")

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
