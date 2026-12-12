import sys
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QLineEdit,
    QListWidget, QPlainTextEdit, QPushButton, QStackedWidget, QButtonGroup, QFrame, QMessageBox,
)

BOARDS = [
    {"name": "ESP32 DevKit V1", "chip": "ESP32", "fw": "wynonaha-0.3.1", "online": True},
    {"name": "ESP32-C3 SuperMini", "chip": "ESP32-C3", "fw": "-", "online": False},
    {"name": "ESP8266 NodeMCU", "chip": "ESP8266", "fw": "blink-1.0", "online": False},
]
FIRMWARES = [
    {"name": "wynonaha-0.3.1", "chip": "ESP32", "desc": "Стабильная сборка с монитором"},
    {"name": "wynonaha-0.3.2-beta", "chip": "ESP32", "desc": "Бета: новый веб-интерфейс"},
    {"name": "blink-1.0", "chip": "ESP8266", "desc": "Тестовый блинк"},
    {"name": "c3-test-2", "chip": "ESP32-C3", "desc": "Проверка GPIO"},
]

QSS = """
#root, #page { background: #17212b; }
QLabel { color: #e8edf2; }
#title { font-size: 20px; font-weight: bold; }
#sub { color: #7d8e98; font-size: 12px; }
QLineEdit {
    background: #232e3c; color: #e8edf2; border: none;
    border-radius: 18px; padding: 10px 16px; font-size: 15px;
}
QPlainTextEdit {
    background: #0e1621; color: #c7d5e0; border: none; border-radius: 12px;
    padding: 8px; font-family: monospace;
}
QListWidget { background: #17212b; border: none; outline: none; }
QListWidget::item { padding: 6px; }
QListWidget::item:selected { background: #2b5278; border-radius: 10px; }
QPushButton {
    background: #232e3c; color: #e8edf2; border: none;
    border-radius: 14px; padding: 12px 16px; font-size: 15px;
}
QPushButton:pressed, QPushButton:checked { background: #2b5278; }
#accent { background: #2b5278; font-weight: bold; }
#danger { background: #8b3a3a; }
#tabbar QPushButton { border-radius: 10px; padding: 10px; color: #7d8e98; }
#tabbar QPushButton:checked { color: #e8edf2; background: #232e3c; }
#chip { border-radius: 14px; padding: 6px 14px; font-size: 13px; }
"""


def hline():
    f = QFrame()
    f.setFixedHeight(1)
    f.setStyleSheet("background: #101921; border: none;")
    return f


class ChatList(QWidget):
    def __init__(self, open_board):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 12, 16, 0)
        v.setSpacing(8)
        head = QLabel("Wynonaha Flasher")
        head.setObjectName("title")
        v.addWidget(head)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск плат")
        self.search.textChanged.connect(self.refill)
        v.addWidget(self.search)
        self.list = QListWidget()
        self.list.itemClicked.connect(lambda it: open_board(BOARDS[it.row()]))
        v.addWidget(self.list, 1)
        self.refill()

    def refill(self):
        text = self.search.text().lower()
        self.list.clear()
        for b in BOARDS:
            if text in b["name"].lower():
                self.list.addItem(f"{b['name']}   |   {b['fw']}")


class BoardPage(QWidget):
    def __init__(self, go_back, go_firmware):
        super().__init__()
        self.board = None
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 12, 16, 0)
        v.setSpacing(8)
        head = QHBoxLayout()
        back = QPushButton("<-")
        back.setFixedWidth(48)
        back.clicked.connect(go_back)
        head.addWidget(back)
        self.name = QLabel("-")
        self.name.setObjectName("title")
        head.addWidget(self.name)
        head.addStretch(1)
        v.addLayout(head)
        v.addWidget(hline())
        self.monitor = QPlainTextEdit()
        self.monitor.setReadOnly(True)
        self.monitor.setPlaceholderText("Монитор: лог появится здесь")
        v.addWidget(self.monitor, 1)
        send = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Команда в монитор")
        send.addWidget(self.input, 1)
        snd = QPushButton(">")
        snd.setFixedWidth(48)
        snd.setObjectName("accent")
        snd.clicked.connect(self.send)
        send.addWidget(snd)
        v.addLayout(send)
        self.info = QLabel("Используется: -")
        self.info.setObjectName("sub")
        v.addWidget(self.info)
        actions = QHBoxLayout()
        flash = QPushButton("Прошить")
        flash.setObjectName("accent")
        flash.clicked.connect(go_firmware)
        erase = QPushButton("Стереть")
        erase.setObjectName("danger")
        actions.addWidget(flash, 1)
        actions.addWidget(erase, 1)
        v.addLayout(actions)

    def set_board(self, board):
        self.board = board
        self.name.setText(board["name"])
        self.info.setText(f"Используется: {board['fw']}")
        self.monitor.appendPlainText(f"[подключено] {board['name']} ({board['chip']})")

    def send(self):
        cmd = self.input.text().strip()
        if cmd:
            self.monitor.appendPlainText(f"> {cmd}")
            self.monitor.appendPlainText("[ответ появится здесь — заглушка]")
            self.input.clear()


class FirmwarePage(QWidget):
    def __init__(self, go_back):
        super().__init__()
        self.board_chip = None
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 12, 16, 0)
        v.setSpacing(8)
        head = QHBoxLayout()
        back = QPushButton("<-")
        back.setFixedWidth(48)
        back.clicked.connect(go_back)
        head.addWidget(back)
        t = QLabel("Прошивки")
        t.setObjectName("title")
        head.addWidget(t)
        head.addStretch(1)
        v.addLayout(head)
        chips = QHBoxLayout()
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        for chip_name in ["Все", "ESP32", "ESP32-C3", "ESP8266"]:
            b = QPushButton(chip_name)
            b.setObjectName("chip")
            b.setCheckable(True)
            if chip_name == "Все":
                b.setChecked(True)
            b.clicked.connect(lambda _, n=chip_name: self.refill(n))
            self.group.addButton(b)
            chips.addWidget(b)
        chips.addStretch(1)
        v.addLayout(chips)
        self.list = QListWidget()
        v.addWidget(self.list, 1)
        self.refill("Все")

    def filter_for(self, chip):
        self.board_chip = chip
        if chip:
            for b in self.group.buttons():
                b.setChecked(b.text() == chip)

    def refill(self, chip_name):
        self.list.clear()
        for f in FIRMWARES:
            if chip_name == "Все" or f["chip"] == chip_name or f["chip"] == self.board_chip:
                self.list.addItem(f"{f['name']}   |   {f['chip']}\n{f['desc']}")


class MainWindow(QWidget):
    PAGES = [0, 2, None]

    def __init__(self):
        super().__init__()
        self.setObjectName("root")
        self.setWindowTitle("Wynonaha Flasher")
        self.resize(420, 760)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        self.boards = ChatList(self.open_board)
        self.board_page = BoardPage(self.show_boards, self.show_firmware)
        self.fw_page = FirmwarePage(self.show_boards)
        for w in (self.boards, self.board_page, self.fw_page):
            w.setObjectName("page")
            self.stack.addWidget(w)
        root.addWidget(self.stack, 1)
        bar = QWidget()
        bar.setObjectName("tabbar")
        hb = QHBoxLayout(bar)
        hb.setContentsMargins(12, 6, 12, 6)
        self.tabs = []
        for i, name in enumerate(("Платы", "Прошивки", "Настройки")):
            b = QPushButton(name)
            b.setCheckable(True)
            b.setChecked(i == 0)
            b.clicked.connect(lambda _, p=self.PAGES[i]: self.goto(p))
            self.tabs.append(b)
            hb.addWidget(b, 1)
        root.addWidget(bar)
        self.show_boards()

    def goto(self, page):
        if page is None:
            return
        for i, b in enumerate(self.tabs):
            b.setChecked(self.PAGES[i] == page)
        self.stack.setCurrentIndex(page)

    def show_boards(self):
        self.stack.setCurrentIndex(0)

    def open_board(self, board):
        self.board_page.set_board(board)
        self.stack.setCurrentIndex(1)

    def show_firmware(self):
        if self.board_page.board:
            self.fw_page.filter_for(self.board_page.board["chip"])
        self.stack.setCurrentIndex(2)


def run():
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS)
    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    try:
        run()
    except Exception:
        import traceback
        err = traceback.format_exc()
        app = QApplication.instance() or QApplication(sys.argv)
        box = QMessageBox()
        box.setWindowTitle("Ошибка запуска")
        box.setText(err)
        box.exec()
