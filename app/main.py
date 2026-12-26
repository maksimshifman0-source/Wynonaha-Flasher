import sys
import os

# --- WYNONAHA_TOUCH_SCROLL_PATCH ---
# На Android включаем именно сенсорный Flick/Drag-жест. Режим мыши
# оставляем только для настольной версии и предпросмотра на ПК.
from PySide6.QtWidgets import QScroller as _QScroller
from PySide6.QtWidgets import (
    QScrollArea as _QScrollArea,
    QListWidget as _QListWidget,
    QTreeWidget as _QTreeWidget,
    QAbstractItemView as _QAIV,
)

_ANDROID_TOUCH_SCROLL = bool(
    os.environ.get("ANDROID_ARGUMENT") or hasattr(sys, "getandroidapilevel")
    or os.environ.get("WYNONAHA_PHONE_PREVIEW") == "1"
)

def _grab_touch_scroll(w):
    try:
        gesture = (
            _QScroller.TouchGesture
            if _ANDROID_TOUCH_SCROLL
            else _QScroller.LeftMouseButtonGesture
        )
        _QScroller.grabGesture(w.viewport(), gesture)
    except Exception:
        # Если конкретный Qt-платформенный backend не поддерживает QScroller,
        # не мешаем штатной прокрутке Qt.
        pass

def _set_pixel_scroll(w):
    try:
        w.setVerticalScrollMode(_QAIV.ScrollPerPixel)
    except Exception:
        pass

_orig_sa_init = _QScrollArea.__init__
def _sa_init(self, *a, **k):
    _orig_sa_init(self, *a, **k)
    _grab_touch_scroll(self)
_QScrollArea.__init__ = _sa_init

_orig_lw_init = _QListWidget.__init__
def _lw_init(self, *a, **k):
    _orig_lw_init(self, *a, **k)
    _set_pixel_scroll(self)
    _grab_touch_scroll(self)
_QListWidget.__init__ = _lw_init

_orig_tw_init = _QTreeWidget.__init__
def _tw_init(self, *a, **k):
    _orig_tw_init(self, *a, **k)
    _set_pixel_scroll(self)
    _grab_touch_scroll(self)
_QTreeWidget.__init__ = _tw_init
# --- END PATCH ---
import json
import math
import re
import time
import subprocess
import urllib.request
import urllib.error
import serial
import serial.tools.list_ports

from PySide6.QtWidgets import (
    QApplication,
    QApplication, QGridLayout, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QPushButton, QListWidget, QLabel, QListWidgetItem,
    QSplitter, QTextEdit, QMessageBox, QProgressBar,
    QDialog, QScrollArea, QFrame, QToolButton, QTabWidget, QComboBox,
    QFileDialog, QInputDialog, QLineEdit, QTreeWidget, QTreeWidgetItem,
    QCheckBox, QSizePolicy,
)
from PySide6.QtCore import QObject, QEvent, Qt, QThread, Signal, QSize, QByteArray, QTimer, QPointF, QRectF, QSettings, QEvent
from PySide6.QtCore import QSettings
from PySide6.QtCore import QSettings
from PySide6.QtGui import QPixmap, QFont, QIcon, QShortcut, QKeySequence, QColor, QPalette, QPainter, QPen, QBrush, QPainterPath, QPolygonF

from PySide6.QtCore import QObject as _QObject, QEvent as _QEvent, Qt as _Qt

class _BackFilter(_QObject):
    """Единая точка обработки системного Back на Android."""
    def eventFilter(self, obj, ev):
        if ev.type() == _QEvent.KeyPress and ev.key() == _Qt.Key_Back:
            try:
                # Диалоги и другие модальные окна закрываются штатно.
                if QApplication.activeModalWidget() is not None:
                    return False
                for w in QApplication.topLevelWidgets():
                    if isinstance(w, MainWindow) and w.handle_back_key():
                        ev.accept()
                        return True
            except Exception:
                # Не блокируем системное поведение, если обработчик недоступен.
                return False
        # Не перехватываем QEvent.Close: иначе глобальный фильтр мешает
        # закрываться диалогам и штатному завершению приложения.
        return False

_back_filter = _BackFilter()

try:
    RES_ROOT = __import__('sys')._MEIPASS
except AttributeError:
    _here = os.path.dirname(os.path.abspath(__file__))
    RES_ROOT = os.path.join(_here, "res")
    if not os.path.isdir(RES_ROOT):
        RES_ROOT = os.path.join(os.path.dirname(_here), "res")
from app.generator import AddFirmwareDialog
from app import catalog_info

os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
import multiprocessing
multiprocessing.freeze_support()

# Все пути — от папки приложения (в сборке это папка бинарника)
if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = RES_ROOT
_APP_DIR = os.path.dirname(os.path.abspath(__file__))
_FIRMWARE_CANDIDATES = [os.path.join(RES_ROOT, "firmware")]
if not getattr(sys, "frozen", False):
    _FIRMWARE_CANDIDATES.append(os.path.join(os.path.dirname(_APP_DIR), "firmware"))
FIRMWARE_DIR = _FIRMWARE_CANDIDATES[0]
for _cand in _FIRMWARE_CANDIDATES:
    if os.path.isfile(os.path.join(_cand, "catalog.json")):
        FIRMWARE_DIR = _cand
        break


if _ANDROID_TOUCH_SCROLL:
    # В APK папка приложения read-only — настройки и админ-флаг храним в домашней папке
    SETTINGS_FILE = os.path.join(os.path.expanduser("~"), "settings.json")
    ADMIN_FLAG_FILE = os.path.join(os.path.expanduser("~"), "admin_mode.txt")
else:
    SETTINGS_FILE = os.path.join(BASE_DIR, "settings.json")
    ADMIN_FLAG_FILE = os.path.join(BASE_DIR, "admin_mode.txt")

# --- GitHub ---
# Значения по умолчанию; их можно менять на вкладке "Настройки"
PRIVATE_REPO_DEFAULT = ""   # приватный репо с бинами, напр. "user/wynonaha-bins"
PUBLIC_REPO_DEFAULT = ""    # публичный репо-конструктор, напр. "user/wynonaha-firmware"

# В собранной версии esptool зовём через свой бинарник-воркер
if getattr(sys, "frozen", False):
    ESPTOOL_CMD = [sys.executable, "--esptool-worker"]
else:
    ESPTOOL_CMD = [sys.executable, "-m", "esptool"]

# --- ТЕМЫ ---
THEMES = {
    "dark": {
        "window_bg": "#111318", "panel_bg": "#191d24", "card_bg": "#202630",
        "card_text": "#e7eaf0", "text": "#edf0f5", "title_fg": "#55d68b",
        "muted": "#9aa4b2", "border": "#343c49", "input_bg": "#171b22",
        "button_bg": "#29313d", "button_hover": "#354153", "nav_bg": "#171c24",
        "nav_active_bg": "#214b39", "nav_active_fg": "#a5f3c5",
        "accent": "#36c982", "selection": "#246b4a",
        "monitor_bg": "#0d1117", "monitor_fg": "#8ee6a8",
        "flashlog_bg": "#111720", "flashlog_fg": "#cbd5e1",
        "tooltip_bg": "#252d39",
    },
    "light": {
        "window_bg": "#f3f6fa", "panel_bg": "#ffffff", "card_bg": "#ffffff",
        "card_text": "#202938", "text": "#202938", "title_fg": "#18794e",
        "muted": "#687386", "border": "#d8e0ea", "input_bg": "#ffffff",
        "button_bg": "#eaf0f6", "button_hover": "#dce7f1", "nav_bg": "#ffffff",
        "nav_active_bg": "#dff5e9", "nav_active_fg": "#12633d",
        "accent": "#168653", "selection": "#ccebd9",
        "monitor_bg": "#17212b", "monitor_fg": "#a8f0bc",
        "flashlog_bg": "#eef2f7", "flashlog_fg": "#253247",
        "tooltip_bg": "#ffffff",
    },
}


def _build_theme_qss(theme):
    """Единый стиль для desktop и Android; цвета берутся только из активной темы."""
    t = theme
    return f"""
* {{ outline: none; }}
QWidget {{ color: {t['text']}; font-size: 14px; }}
QMainWindow, QDialog, QWidget#qt_scrollarea_viewport {{ background: {t['window_bg']}; }}
QLabel {{ background: transparent; }}
QFrame, QGroupBox {{ border-color: {t['border']}; }}
QGroupBox {{ border: 1px solid {t['border']}; border-radius: 12px; margin-top: 12px; padding: 12px 8px 8px; font-weight: 600; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 5px; }}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QTimeEdit {{ background: {t['input_bg']}; color: {t['text']}; border: 1px solid {t['border']}; border-radius: 10px; padding: 8px 10px; selection-background-color: {t['accent']}; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{ border: 1px solid {t['accent']}; }}
QComboBox QAbstractItemView {{ background: {t['panel_bg']}; color: {t['text']}; selection-background-color: {t['selection']}; border: 1px solid {t['border']}; }}
QPushButton, QToolButton {{ background: {t['button_bg']}; color: {t['text']}; border: 1px solid {t['border']}; border-radius: 10px; padding: 8px 12px; font-weight: 600; }}
QPushButton:hover, QToolButton:hover {{ background: {t['button_hover']}; }}
QPushButton:pressed, QToolButton:pressed {{ background: {t['selection']}; }}
QPushButton:checked {{ background: {t['nav_active_bg']}; color: {t['nav_active_fg']}; border-color: {t['accent']}; }}
QPushButton:disabled {{ color: {t['muted']}; background: {t['panel_bg']}; border-color: {t['border']}; }}
QListWidget, QTreeWidget, QTableWidget, QTableView {{ background: {t['panel_bg']}; alternate-background-color: {t['window_bg']}; color: {t['text']}; border: 1px solid {t['border']}; border-radius: 12px; padding: 5px; gridline-color: {t['border']}; }}
QListWidget::item, QTreeWidget::item {{ padding: 7px; border-radius: 6px; }}
QListWidget::item:selected, QTreeWidget::item:selected, QTableView::item:selected {{ background: {t['selection']}; color: {t['text']}; }}
QHeaderView::section {{ background: {t['panel_bg']}; color: {t['text']}; border: 0; border-bottom: 1px solid {t['border']}; padding: 7px; font-weight: 600; }}
QPlainTextEdit, QTextEdit {{ background: {t['input_bg']}; color: {t['text']}; border: 1px solid {t['border']}; border-radius: 10px; padding: 8px; selection-background-color: {t['accent']}; }}
QCheckBox, QRadioButton {{ spacing: 8px; padding: 4px; }}
QTabWidget::pane {{ border: 1px solid {t['border']}; border-radius: 10px; background: {t['panel_bg']}; }}
QTabBar::tab {{ background: {t['button_bg']}; color: {t['muted']}; border: 1px solid {t['border']}; padding: 9px 14px; margin: 2px; border-radius: 8px; }}
QTabBar::tab:selected {{ color: {t['text']}; background: {t['nav_active_bg']}; border-color: {t['accent']}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 7px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t['border']}; border-radius: 3px; min-height: 28px; }}
QScrollBar:horizontal {{ background: transparent; height: 7px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {t['border']}; border-radius: 3px; min-width: 28px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; border: none; }}
QProgressBar {{ background: {t['button_bg']}; color: {t['text']}; border: 1px solid {t['border']}; border-radius: 7px; text-align: center; min-height: 12px; }}
QProgressBar::chunk {{ background: {t['accent']}; border-radius: 6px; }}
QToolTip {{ background: {t['tooltip_bg']}; color: {t['text']}; border: 1px solid {t['border']}; padding: 5px; }}
QMessageBox, QInputDialog {{ background: {t['panel_bg']}; }}
"""

CUSTOM_SCREENS = {
    "Без экрана": None,
    "ILI9341 2.8\" (320x240)": (320, 240, False),
    "ST7789 1.72\" (320x240)": (320, 240, False),
    "ST7789 1.54\" (240x240)": (240, 240, False),
    "ST7789 1.47\" (172x320, вытянутый)": (172, 320, False),
    "ST7789 0.96\" (160x80)": (160, 80, False),
    "ST7735 1.8\" (160x128)": (160, 128, False),
    "GC9A01 круглый 1.28\" (240x240)": (240, 240, False),
    "SSD1306 OLED 0.96\" (128x64)": (128, 64, True),
    "SSD1306 OLED 0.91\" (128x32)": (128, 32, True),
    "SSD1306 OLED 1.3\" (128x64)": (128, 64, True),
    "SH1106 OLED 1.3\" (128x64)": (128, 64, True),
    "SH1106 OLED 0.96\" (128x64)": (128, 64, True),
    "SSD1306 OLED 0.49\" (64x32)": (64, 32, True),
    "SSD1306 OLED 0.42\" (72x40)": (72, 40, True),
}
CUSTOM_EMOTIONS = ["Нейтрально", "Радость", "Радость 2", "Смех", "Грусть", "Плач", "Плач 2", "Злость", "Злость 2", "Злость 3", "Сон", "Дремота", "Удивление", "Влюблённость", "Влюблённость 2", "Подмигивание", "Смущение", "Скука", "Головокружение", "Пение", "Улыбка", "Сакура", "Пчёлка", "Полиция", "Дождь", "UwU"]
CUSTOM_MODULES = {
    "Wi-Fi": "Подключение к точке доступа, обновления по воздуху",
    "Bluetooth": "BLE-соединение со смартфоном",
    "NRF24L01": "Радиомодуль 2.4 ГГц: связь с устройствами и сниффинг",
    "PN532 (NFC)": "NFC/RFID: чтение меток и эмуляция",
    "CC1101": "Суб-ГГц радиомодуль: 315/433/868 МГц, приём и передача",
    "LED": "RGB-индикация статуса (WS2812 или простой светодиод)",
    "ИК (IR)": "ИК-приёмник и передатчик: пульты и команды",
    "Кнопки": "Физические кнопки на корпусе",
    "Датчики": "Температура, влажность, освещённость",
    "Динамик": "Звуки и голосовые реакции",
}

CUSTOM_KINDS = {
    "Компаньон (базовая)": "Эмоции, экран, монитор — твой робот-компаньон",
    "Брюс": "Мультитул: радио 2.4 ГГц, NFC, ИК, Wi-Fi — швейцарский нож",
    "Медиостанция": "Плеер, экран-статус, управление медиа",
}

KIND_MODULES = {
    "Компаньон (базовая)": ["Wi-Fi", "Bluetooth", "Кнопки", "Датчики", "Динамик", "LED"],
    "Брюс": ["Wi-Fi", "Bluetooth", "NRF24L01", "PN532 (NFC)", "CC1101", "ИК (IR)", "LED", "Кнопки"],
    "Медиостанция": ["Wi-Fi", "Bluetooth", "Динамик", "LED", "Кнопки"],
}
CUSTOM_FEATURES = {
    "Анимации (GIF)": "80+ анимаций: интро, случайные эмоции, мигание глаз",
    "Часы и погода": "Время, дата, погода и батарея на экране",
    "Уведомления (Chronos)": "Звонки, SMS и приложения с телефона по BLE",
    "Навигация (Google Maps)": "Повороты и расстояние на экране",
    "Сенсор касаний": "Реакции на тап и свайп",
    "Звуки (buzzer)": "Мелодии интро, уведомлений и касаний",
    "Интро при загрузке": "Стартовая анимация при включении",
    "Музыка + GIF": "Плеер с анимацией под трек",
    "Панель управления (веб)": "Настройка через браузер: Wi-Fi, звуки, пины",
}
KIND_FEATURES = {
    "Компаньон (базовая)": list(CUSTOM_FEATURES),
    "Брюс": ["Интро при загрузке", "Звуки (buzzer)", "Панель управления (веб)"],
    "Медиостанция": ["Музыка + GIF", "Часы и погода", "Звуки (buzzer)", "Панель управления (веб)"],
}

# --- Встроенный каталог (подборка Danutz-DIY): шьётся прямо с GitHub-релизов ---
def _fw_type(fw):
    t = (fw.get("type") or "").strip()
    if t:
        return t
    name = (fw.get("name") or "").lower()
    for key, label in (("bruce", "Bruce"), ("marauder", "Marauder"), ("компаньон", "Компаньон"), ("медиостанция", "Медиостанция")):
        if key in name:
            return label
    return "Прочее"

DANUTZ_FIRMWARES = [
    {"id": "bruce_cyd_2432s028", "name": "Bruce · CYD 2432S028 (классика)", "version": "1.17",
     "author": "Danutz-DIY / Bruce", "type": "Bruce", "chip": "ESP32 (CYD)", "form_factor": "Обычная", "psram": "Без PSRAM",
     "bin_url": "latest:BruceDevices/firmware:Bruce-CYD-2432S028.bin", "status": "published",
     "description": "Мультитул: Wi-Fi, Bluetooth, радио 2.4 ГГц, NFC/RFID, ИК, BadUSB. Классический CYD с одним micro-USB."},
    {"id": "bruce_cyd_2usb", "name": "Bruce · CYD 2USB", "version": "1.17",
     "author": "Danutz-DIY / Bruce", "type": "Bruce", "chip": "ESP32 (CYD)", "form_factor": "Обычная", "psram": "Без PSRAM",
     "bin_url": "latest:BruceDevices/firmware:Bruce-CYD-2USB.bin", "status": "published",
     "description": "Bruce для варианта CYD с двумя портами (micro-USB + USB-C)."},
    {"id": "bruce_cyd_328c", "name": "Bruce · CYD 2432W328C (тач)", "version": "1.17",
     "author": "Danutz-DIY / Bruce", "type": "Bruce", "chip": "ESP32 (CYD)", "form_factor": "Обычная", "psram": "Без PSRAM",
     "bin_url": "latest:BruceDevices/firmware:Bruce-CYD-2432W328C.bin", "status": "published",
     "description": "Bruce для CYD с ёмкостным тачскрином (W328C)."},
    {"id": "bruce_cyd_328r", "name": "Bruce · CYD 2432W328R / S024R", "version": "1.17",
     "author": "Danutz-DIY / Bruce", "type": "Bruce", "chip": "ESP32 (CYD)", "form_factor": "Обычная", "psram": "Без PSRAM",
     "bin_url": "latest:BruceDevices/firmware:Bruce-CYD-2432W328R-or-S024R.bin", "status": "published",
     "description": "Bruce для CYD с резистивным тачскрином (W328R / S024R)."},
    {"id": "bruce_cyd_3248c", "name": "Bruce · CYD 3.5\" 3248S035C", "version": "1.17",
     "author": "Danutz-DIY / Bruce", "type": "Bruce", "chip": "ESP32 (CYD)", "form_factor": "Обычная", "psram": "Без PSRAM",
     "bin_url": "latest:BruceDevices/firmware:Bruce-CYD-3248S035C.bin", "status": "published",
     "description": "Bruce для CYD 3.5 дюйма с ёмкостным экраном."},
    {"id": "bruce_cyd_3248r", "name": "Bruce · CYD 3.5\" 3248S035R", "version": "1.17",
     "author": "Danutz-DIY / Bruce", "type": "Bruce", "chip": "ESP32 (CYD)", "form_factor": "Обычная", "psram": "Без PSRAM",
     "bin_url": "latest:BruceDevices/firmware:Bruce-CYD-3248S035R.bin", "status": "published",
     "description": "Bruce для CYD 3.5 дюйма с резистивным экраном."},
    {"id": "marauder_cyd_2432s028", "name": "Marauder · CYD 2432S028", "version": "1.21.0",
     "author": "Danutz-DIY / Marauder", "type": "Marauder", "chip": "ESP32 (CYD)", "form_factor": "Обычная", "psram": "Без PSRAM",
     "bin_url": "latest:justcallmekoko/ESP32Marauder:cyd_2432S028.bin", "status": "published",
     "description": "Анализатор Wi-Fi/BLE: скан точек доступа, клиентов, сниффинг. Только для тестирования собственных сетей."},
    {"id": "marauder_cyd_2usb", "name": "Marauder · CYD 2432S028 (2 USB)", "version": "1.21.0",
     "author": "Danutz-DIY / Marauder", "type": "Marauder", "chip": "ESP32 (CYD)", "form_factor": "Обычная", "psram": "Без PSRAM",
     "bin_url": "latest:justcallmekoko/ESP32Marauder:cyd_2432S028_2usb.bin", "status": "published",
     "description": "Marauder для варианта CYD с двумя портами."},
    {"id": "marauder_cyd_guition", "name": "Marauder · CYD 2432S024 (Guition)", "version": "1.21.0",
     "author": "Danutz-DIY / Marauder", "type": "Marauder", "chip": "ESP32 (CYD)", "form_factor": "Обычная", "psram": "Без PSRAM",
     "bin_url": "latest:justcallmekoko/ESP32Marauder:cyd_2432S024_guition.bin", "status": "published",
     "description": "Marauder для CYD 2432S024 (Guition / RL Phantom)."},
    {"id": "mochi_c3_supermini", "name": "Mochi · Компаньон ESP32-C3 SuperMini", "version": "1.0",
     "author": "DasaiMochi (MazBayID)", "type": "Компаньон", "chip": "ESP32-C3", "form_factor": "SuperMini", "psram": "Без PSRAM",
     "bin_url": "ziplatest:MazBayID/Dasai-Mochi-Bot-firmware-for-ESP32-C3-Super-Mini:DasaiMochi-SuperMini-merged.bin", "status": "published",
     "description": "Компаньон в стиле Dasai Mochi: живые глаза на OLED, реакции на касания, настройка через точку DasaiMochi-Setup. Merged-бин шьётся на 0x0 — подходит для первой прошивки платы."},
    {"id": "marauder_cyd_3_5", "name": "Marauder · CYD 3.5\"", "version": "1.21.0",
     "author": "Danutz-DIY / Marauder", "type": "Marauder", "chip": "ESP32 (CYD)", "form_factor": "Обычная", "psram": "Без PSRAM",
     "bin_url": "latest:justcallmekoko/ESP32Marauder:cyd_3_5_inch.bin", "status": "published",
     "description": "Marauder для CYD 3.5 дюйма."},
]

# --- Распиновка модулей по чипам (для итога сборки) ---
MODULE_PINS = {
    "ESP32-S3": {
        "Экран (SPI)": "SCK=12, MOSI=11, CS=10, DC=8, RST=9, BL=14",
        "Экран (I2C OLED)": "SDA=1, SCL=2",
        "Wi-Fi": "встроенный, пины не нужны",
        "Bluetooth": "встроенный, пины не нужны",
        "Кнопки": "BOOT=0, кнопка 2=47",
        "Датчики": "I2C (общая с PN532): SDA=41, SCL=40",
        "Динамик": "I2S: BCLK=15, LRCLK=16, DOUT=17",
        "LED": "WS2812=48 (или обычный LED=46)",
        "NRF24L01": "CE=38, CSN=39, SCK=21, MOSI=45, MISO=42",
        "PN532 (NFC)": "I2C (общая с датчиками): SDA=41, SCL=40",
        "CC1101": "SPI общий с NRF24 (SCK=21, MOSI=45, MISO=42), CS=6, GDO0=7",
        "ИК (IR)": "приём=4, передача=5",
    },
    "ESP32-C3": {
        "Экран (SPI)": "SCK=4, MOSI=5, CS=6, DC=7, RST=10",
        "Экран (I2C OLED)": "SDA=0, SCL=1",
        "Wi-Fi": "встроенный, пины не нужны",
        "Bluetooth": "встроенный, пины не нужны",
        "Кнопки": "BOOT=9 (одна кнопка — пинов мало)",
        "Датчики": "I2C (общая с OLED): SDA=0, SCL=1",
        "Динамик": "пьезо/buzzer=2",
        "LED": "WS2812=3",
        "NRF24L01": "CE=20, CSN=21, SCK=4, MOSI=5, MISO=8",
        "PN532 (NFC)": "I2C (общая с OLED): SDA=0, SCL=1",
        "CC1101": "SPI (SCK=4, MOSI=5, MISO=8), CS=6",
        "ИК (IR)": "приём=2, передача=10",
    },
}

# Для юзер-версии: значения зашиваются в код на этапе сборки
CATALOG_URL_DEFAULT = ""
GITHUB_TOKEN_DEFAULT = ""

# --- 1. КЛАСС ДЛЯ ОПРЕДЕЛЕНИЯ ЧИПА ---
ANDROID_REAL = bool(os.environ.get("ANDROID_ARGUMENT") or hasattr(sys, "getandroidapilevel"))
IS_ANDROID = ANDROID_REAL or os.environ.get("WYNONAHA_PHONE_PREVIEW") == "1"
PHONE_PREVIEW = IS_ANDROID and not ANDROID_REAL

# Android: persistent writable catalog. Keep any existing local edits/drafts.
if ANDROID_REAL:
    try:
        import shutil
        _bundled_fw = FIRMWARE_DIR
        _home_fw = os.path.join(os.path.expanduser("~"), "firmware")
        os.makedirs(_home_fw, exist_ok=True)
        _out = os.path.join(_home_fw, "catalog.json")
        if not os.path.isfile(_out):
            _source = os.path.join(_bundled_fw, "catalog.json")
            if os.path.isfile(_source) and os.path.abspath(_source) != os.path.abspath(_out):
                shutil.copytree(_bundled_fw, _home_fw, dirs_exist_ok=True)
            else:
                from app.catalog_data import CATALOG_JSON
                with open(_out, "w", encoding="utf-8") as f:
                    f.write(CATALOG_JSON)
        # Buildozer extracts packaged files under the application root.
        # Preserve user edits when upgrading an existing installation.
        _bins = os.path.join(os.path.dirname(_APP_DIR), "firmware", "bin", "merged")
        _dest = os.path.join(_home_fw, "bin", "merged")
        if os.path.isdir(_bins):
            os.makedirs(_dest, exist_ok=True)
            for _file in os.listdir(_bins):
                _target = os.path.join(_dest, _file)
                if _file.endswith(".bin") and not os.path.exists(_target):
                    shutil.copyfile(os.path.join(_bins, _file), _target)
        FIRMWARE_DIR = _home_fw
    except Exception as _e:
        print("Не удалось подготовить каталог:", _e)
elif IS_ANDROID and not os.path.isfile(os.path.join(FIRMWARE_DIR, "catalog.json")):
    try:
        from app.catalog_data import CATALOG_JSON
        _home_fw = os.path.join(os.path.expanduser("~"), "firmware")
        os.makedirs(_home_fw, exist_ok=True)
        _out = os.path.join(_home_fw, "catalog.json")
        if not os.path.isfile(_out):
            with open(_out, "w", encoding="utf-8") as f:
                f.write(CATALOG_JSON)
        FIRMWARE_DIR = _home_fw
    except Exception as _e:
        print("Не удалось восстановить каталог:", _e)


class ChipDetector(QThread):
    result_ready = Signal(str, str, bool)
    def __init__(self, port, description):
        super().__init__()
        self.port = port
        self.description = description
    def run(self):
        known_chips = ["CH340", "CH343", "CP210", "USB-SERIAL", "USB Enhanced", "USB JTAG", "USB Serial", "USB UART", "ESP32"]
        if not any(c in self.description for c in known_chips):
            self.result_ready.emit(self.port, "", False)
            return
        try:
            result = subprocess.run(
                ESPTOOL_CMD + ["--port", self.port, "flash-id"],
                capture_output=True, text=True, timeout=25
            )
            out = (result.stdout or "") + (result.stderr or "")
            chip = ""
            flash = ""
            for line in out.splitlines():
                if "Chip type:" in line:
                    chip = line.split("Chip type:")[-1].strip()
                elif "Chip is " in line:
                    chip = line.split("Chip is")[-1].strip()
                elif "Detected flash size:" in line:
                    flash = line.split("Detected flash size:")[-1].strip()
            if chip:
                chip = chip.split("(")[0].strip()
                text = chip + (" | Flash: " + flash if flash else "")
                self.result_ready.emit(self.port, text, True)
            else:
                print("Нет ответа от чипа на порту", self.port)
                self.result_ready.emit(self.port, "", False)
        except Exception as e:
            print("Ошибка детекта", self.port, ":", e)
            self.result_ready.emit(self.port, "", False)

class FlashWorker(QThread):
    progress = Signal(str, int)
    log_line = Signal(str)
    finished = Signal(bool)

    def __init__(self, port, bin_path, chip_type, erase_only=False, bin_url=None, remote_token=None):
        super().__init__()
        self.port = port
        self.bin_path = bin_path
        self.chip_type = chip_type or ""
        self.erase_only = erase_only
        self.bin_url = bin_url
        self.remote_token = remote_token
        self.expected_c3_size = None
        self.personal_digest = None

    def run_esptool(self, args, baud=None):
        cmd = ESPTOOL_CMD + ["--port", self.port]
        if baud:
            cmd += ["--baud", str(baud)]
        cmd += args
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in proc.stdout:
            self.log_line.emit(line.rstrip("\n"))
            if not self.erase_only and "%" in line and "(" in line:
                try:
                    pct = int(line.split("(")[-1].split("%")[0].strip())
                    self.progress.emit(f"Запись ({pct}%)...", 10 + int((pct / 100) * 85))
                except: pass
        proc.wait()
        return proc.returncode

    def run(self):
        self.log_line.emit("=== Начало операции ===")
        try:
            if "S3" in self.chip_type: self.chip_val = "esp32s3"
            elif "C3" in self.chip_type: self.chip_val = "esp32c3"
            elif "C5" in self.chip_type: self.chip_val = "esp32c5"
            elif "P4" in self.chip_type: self.chip_val = "esp32p4"
            elif "C3" in self.chip_type: self.chip_val = "esp32c3"
            elif "CYD" in self.chip_type: self.chip_val = "esp32"
            else: self.chip_val = "esp32s3"

            if self.erase_only:
                self.progress.emit("Стирание...", 5)
                rc = self.run_esptool(["erase-flash"])
                self.log_line.emit(f"Код завершения: {rc}")
                self.progress.emit("Готово!" if rc == 0 else "Ошибка стирания", 100 if rc == 0 else 0)
                self.finished.emit(rc == 0)
                return

            if self.personal_digest:
                import hashlib
                with open(self.bin_path, "rb") as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
                if digest != self.personal_digest:
                    raise ValueError("Local BIN checksum mismatch")
            if self.expected_c3_size:
                from pathlib import Path
                path = Path(self.bin_path)
                if path.is_file():
                    catalog_info.validate_c3(path.read_bytes(), self.expected_c3_size)
                else:
                    self.progress.emit("Скачивание прошивки...", 2)
                    with urllib.request.urlopen(self.bin_url, timeout=45) as response:
                        if not response.geturl().startswith("https://"):
                            raise ValueError("HTTPS required")
                        data = response.read(self.expected_c3_size + 1)
                    catalog_info.validate_c3(data, self.expected_c3_size)
                    temp = path.with_suffix(".part")
                    temp.write_bytes(data)
                    temp.replace(path)
            if not os.path.exists(self.bin_path):
                if self.bin_url:
                    self.progress.emit("Скачивание прошивки...", 2)
                    zip_inner = None
                    if self.bin_url.startswith("ziplatest:"):
                        repo, zip_inner = self.bin_url[len("ziplatest:"):].split(":", 1)
                        api = f"https://api.github.com/repos/{repo}/releases/latest"
                        self.log_line.emit(f"Ищу свежий релиз: {api}")
                        with urllib.request.urlopen(api, timeout=60) as r:
                            rel = json.loads(r.read().decode("utf-8"))
                        pick = next((a for a in rel.get("assets", []) if a.get("name", "").lower().endswith(".zip")), None)
                        if not pick:
                            self.log_line.emit(f"zip не найден в релизе {rel.get('tag_name')}")
                            self.progress.emit("Архив не найден", 0); self.finished.emit(False); return
                        url = pick["browser_download_url"]
                        self.log_line.emit(f"Найдено: {pick['name']} ({rel.get('tag_name')})")
                    elif self.bin_url.startswith("latest:"):
                        repo, suffix = self.bin_url[len("latest:"):].split(":", 1)
                        api = f"https://api.github.com/repos/{repo}/releases/latest"
                        self.log_line.emit(f"Ищу свежий релиз: {api}")
                        with urllib.request.urlopen(api, timeout=60) as r:
                            rel = json.loads(r.read().decode("utf-8"))
                        pick = next((a for a in rel.get("assets", [])
                                     if a.get("name", "").endswith(suffix)), None)
                        if not pick:
                            self.log_line.emit(f"Файл на суффикс {suffix} не найден в релизе {rel.get('tag_name')}")
                            self.progress.emit("Файл прошивки не найден в релизе", 0)
                            self.finished.emit(False)
                            return
                        url = pick["browser_download_url"]
                        self.log_line.emit(f"Найдено: {pick['name']} ({rel.get('tag_name')})")
                    else:
                        url = self.bin_url
                    self.log_line.emit(f"Скачиваю: {url}")
                    req = urllib.request.Request(url)
                    if self.remote_token:
                        req.add_header("Authorization", f"Bearer {self.remote_token}")
                    with urllib.request.urlopen(req, timeout=180) as r:
                        data = r.read()
                    if zip_inner:
                        import zipfile, io
                        with zipfile.ZipFile(io.BytesIO(data)) as z:
                            member = next((n for n in z.namelist() if n.endswith(zip_inner)), None)
                            if not member:
                                self.log_line.emit(f"Внутри архива нет {zip_inner}: {z.namelist()}")
                                self.progress.emit("Файл не найден в архиве", 0); self.finished.emit(False); return
                            with open(self.bin_path, "wb") as f:
                                f.write(z.read(member))
                        self.log_line.emit(f"Распаковано: {member}")
                    else:
                        with open(self.bin_path, "wb") as f:
                            f.write(data)
                    self.log_line.emit(f"Скачано: {len(data)} байт")
                else:
                    self.log_line.emit("Файл прошивки не найден и сетевой каталог не задан")
                    self.progress.emit("Файл прошивки не найден", 0)
                    self.finished.emit(False)
                    return

            self.progress.emit("Стирание...", 5)
            rc = self.run_esptool(["erase-flash"])
            self.log_line.emit(f"Стирание: код {rc}")
            if rc != 0:
                self.progress.emit("Ошибка стирания", 0)
                self.finished.emit(False)
                return
            self.progress.emit("Запись (0%)...", 10)
            ok = False
            for baud in (460800, 115200):
                if baud != 460800:
                    self.log_line.emit("460800 не сработала, пробую 115200...")
                rc = self.run_esptool(["write-flash", "0x0", self.bin_path], baud=baud)
                self.log_line.emit(f"Запись на {baud}: код {rc}")
                if rc == 0:
                    ok = True
                    break
            if ok:
                self.progress.emit("Готово!", 100)
                self.finished.emit(True)
            else:
                self.progress.emit("Ошибка (см. лог ниже)", 0)
                self.finished.emit(False)
        except Exception as e:
            self.log_line.emit(f"Исключение: {e}")
            self.progress.emit(f"Ошибка: {e}", 0)
            self.finished.emit(False)

class CatalogLoader(QThread):
    done = Signal(object)
    status = Signal(str)
    def __init__(self, url, token):
        super().__init__()
        self.url = url
        self.token = token
    def run(self):
        try:
            req = urllib.request.Request(self.url)
            if self.token:
                req.add_header("Authorization", f"Bearer {self.token}")
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))
            self.done.emit(data.get("firmwares", []))
        except Exception as e:
            self.status.emit(f"Сетевой каталог: {e}")
            self.done.emit(None)

# --- 3. МОНИТОР ---
class MonitorWorker(QThread):
    new_line = Signal(str)
    def __init__(self, port, baud):
        super().__init__()
        self.port = port
        self.baud = baud
        self.running = True
        self.ser = None
    def run(self):
        opened = False
        while self.running and not opened:
            try:
                self.ser = serial.Serial(self.port, self.baud, timeout=0.1)
                opened = True
                self.new_line.emit(f"{self.port} · {self.baud}")
            except Exception as exc:
                self.new_line.emit(f"Не удалось открыть порт: {exc}")
                self.running = False
                return
        if not self.running:
            return
        errors_in_a_row = 0
        while self.running:
            try:
                data = self.ser.readline()
                errors_in_a_row = 0
                if data:
                    try:
                        text = data.decode('utf-8', errors='replace').strip()
                        if text: self.new_line.emit(text)
                    except: pass
            except Exception:
                errors_in_a_row += 1
                if errors_in_a_row >= 20:
                    self.new_line.emit("!!! Порт недоступен. Переподключаюсь, если плата вернётся...")
                    errors_in_a_row = 0
                try:
                    self.ser.close()
                except: pass
                self.msleep(500)
                reopened = False
                while self.running and not reopened:
                    try:
                        self.ser = serial.Serial(self.port, self.baud, timeout=0.1)
                        reopened = True
                    except Exception:
                        self.msleep(300)
        try:
            self.ser.close()
        except: pass
    def send(self, text):
        if self.ser and self.ser.is_open:
            try: self.ser.write((text + "\n").encode('utf-8'))
            except: pass
    def stop(self):
        self.running = False

# --- 4. ПРОСМОТР КАРТИНОК ---
class ImageViewer(QDialog):
    def __init__(self, image_path, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Просмотр схемы")
        if not IS_ANDROID:
            self.setMinimumSize(1000, 640)
        self._settings = QSettings("Wynonaha", "Flasher")
        if not IS_ANDROID:
            _scr = QApplication.primaryScreen().availableGeometry()
            _geom = self._settings.value("win/geom")
            if _geom is not None:
                self.restoreGeometry(_geom)
            else:
                self.resize(min(1200, _scr.width() - 40), min(760, _scr.height() - 40))
            self.resize(1075, 700)
        self.scale_factor = 1.0
        self.last_pos = None

        layout = QVBoxLayout(self)
        self.label = QLabel()
        self.label.setAlignment(Qt.AlignCenter)
        self.pixmap = QPixmap(image_path)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(False)
        self.scroll.setStyleSheet("border: none; background: transparent;")
        self.scroll.setWidget(self.label)
        self.scroll.viewport().installEventFilter(self)
        layout.addWidget(self.scroll)

        btn_row = QHBoxLayout()
        btn_zoom_in = QPushButton("Увеличить (+)")
        btn_zoom_in.clicked.connect(lambda: self.zoom(1.2))
        btn_zoom_out = QPushButton("Уменьшить (-)")
        btn_zoom_out.clicked.connect(lambda: self.zoom(0.8))
        btn_reset = QPushButton("Сбросить")
        btn_reset.clicked.connect(self.reset_zoom)
        btn_row.addWidget(btn_zoom_in)
        btn_row.addWidget(btn_zoom_out)
        btn_row.addWidget(btn_reset)
        layout.addLayout(btn_row)

        self.reset_zoom()

    def reset_zoom(self):
        if not self.pixmap.isNull():
            self.scale_factor = 1.0
            self.scaled_pixmap = self.pixmap.scaled(self.scroll.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.label.setPixmap(self.scaled_pixmap)
            self.label.resize(self.scaled_pixmap.size())
            self.scale_factor = self.scaled_pixmap.width() / self.pixmap.width()

    def zoom(self, factor):
        self.scale_factor *= factor
        if self.scale_factor < 0.1: self.scale_factor = 0.1
        if self.scale_factor > 5.0: self.scale_factor = 5.0

        new_size = self.pixmap.size() * self.scale_factor
        self.scaled_pixmap = self.pixmap.scaled(new_size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.label.setPixmap(self.scaled_pixmap)
        self.label.resize(self.scaled_pixmap.size())

    def eventFilter(self, obj, event):
        if obj is self.scroll.viewport():
            if event.type() == event.Type.Wheel:
                if event.angleDelta().y() > 0: self.zoom(1.1)
                else: self.zoom(0.9)
                return True
            elif event.type() == event.Type.MouseButtonPress and event.button() == Qt.LeftButton:
                self.last_pos = event.pos()
                self.scroll.viewport().setCursor(Qt.ClosedHandCursor)
                return True
            elif event.type() == event.Type.MouseMove and self.last_pos is not None:
                delta = event.pos() - self.last_pos
                self.scroll.horizontalScrollBar().setValue(self.scroll.horizontalScrollBar().value() - delta.x())
                self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().value() - delta.y())
                self.last_pos = event.pos()
                return True
            elif event.type() == event.Type.MouseButtonRelease and event.button() == Qt.LeftButton:
                self.last_pos = None
                self.scroll.viewport().setCursor(Qt.ArrowCursor)
                return True
        return super().eventFilter(obj, event)

# --- 5. ГЛАВНОЕ ОКНО ---
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.lang = self.load_settings().get("lang", "ru")
        QApplication.instance().installEventFilter(self)
        self.setWindowTitle("Wynonaha Flasher")
        _logo = os.path.join(RES_ROOT, "assets", "logo.png")
        if not os.path.exists(_logo):
            for _root in (RES_ROOT, os.path.dirname(RES_ROOT), os.path.dirname(os.path.abspath(__file__))):
                try:
                    for _dirpath, _dirnames, _filenames in os.walk(_root):
                        if "logo.png" in _filenames:
                            _logo = os.path.join(_dirpath, "logo.png")
                            break
                    if os.path.exists(_logo):
                        break
                except Exception:
                    pass
        if os.path.exists(_logo):
            self.setWindowIcon(QIcon(_logo))
        if not IS_ANDROID:
            self.resize(1289, 800)
            self.setMinimumWidth(1289)
        else:
            self.setMinimumSize(320, 420)
        if PHONE_PREVIEW:
            _scr = QApplication.primaryScreen().availableGeometry()
            self.resize(450, min(1010, _scr.height() - 40))
        self.settings = self.load_settings()
        self.apply_theme(self.settings.get("theme", "dark"))
        geo = self.settings.get("window_geometry")
        if geo and not IS_ANDROID:
            try:
                self.restoreGeometry(QByteArray.fromHex(geo.encode()))
            except Exception:
                pass
        self.selected_port = self.settings.get("last_port", None)
        self.selected_fw_id = self.settings.get("last_fw_id", None)
        self.selected_fw = None
        self.admin_selected_fw = None
        self.favorites = self.settings.get("favorites", [])
        self.monitor_was_on = False
        self.is_dev = os.path.exists(ADMIN_FLAG_FILE)
        self.private_repo = self.settings.get("private_repo", PRIVATE_REPO_DEFAULT)
        self.public_repo = self.settings.get("public_repo", PUBLIC_REPO_DEFAULT)
        self.catalog_url = self.settings.get("catalog_url", CATALOG_URL_DEFAULT)
        self.github_token = self.settings.get("github_token", GITHUB_TOKEN_DEFAULT)

        if IS_ANDROID:
            self.build_phone()
        else:
            central = QWidget(self)
            layout = QVBoxLayout(central)

            self.title_label = QLabel("Wynonaha Flasher")
            self.title_label.setAlignment(Qt.AlignCenter)
            self.title_label.setStyleSheet("font-size: 20px; font-weight: bold; padding: 10px;")

            header = QHBoxLayout()
            header.addStretch(1)
            _logo_path = _logo
            if os.path.exists(_logo_path):
                self.logo_label = QLabel()
                self.logo_label.setPixmap(QPixmap(_logo_path).scaledToHeight(36, Qt.SmoothTransformation))
                header.addWidget(self.logo_label)
            header.addWidget(self.title_label)
            header.addStretch(1)
            layout.addLayout(header)

            self.tabs = QTabWidget()
            if IS_ANDROID:
                self.tabs.setStyleSheet("QTabWidget::pane { border: 0; background: transparent; }")
            layout.addWidget(self.tabs)
            self.tabs.currentChanged.connect(self.on_tab_changed)

            self.create_flash_tab()

            if self.is_dev:
                self.create_admin_tab()
                self.tabs.setTabText(0, "Прошивки (Все)")

            self.create_custom_tab()
            self.create_settings_tab()
            if IS_ANDROID:
                from PySide6.QtCore import QTimer as _QTimerNav
                _QTimerNav.singleShot(0, self._build_mobile_nav)
            for _l in self.findChildren(QLabel):
                _l.setWordWrap(True)

            status_layout = QHBoxLayout()
            self.status_label = QLabel("Готово.")
            self.progress_bar = QProgressBar()
            self.progress_bar.setValue(0)
            if not IS_ANDROID:
                self.progress_bar.setFixedWidth(300)
            self.progress_bar.hide()
            status_layout.addWidget(self.status_label)
            status_layout.addStretch()
            reload_btn = QPushButton("Обновить (F5)")
            reload_btn.setToolTip("Полный перезапуск приложения: перечитает код, каталог и настройки")
            reload_btn.clicked.connect(self.full_reload)
            status_layout.addWidget(reload_btn)
            status_layout.addWidget(self.progress_bar)
            QShortcut(QKeySequence("F5"), self, activated=self.full_reload)
            layout.addLayout(status_layout)

            self.setCentralWidget(central)
        self.detectors = []
        self.monitor_worker = None
        self.custom_monitor = None
        self.detected_chips = {}
        self.remote_firmwares = []
        self.net_loader = None
        if self.is_dev:
            self.catalog_url = self.settings.get("catalog_url", "")
            self.github_token = self.settings.get("github_token", "")
        else:
            self.catalog_url = self.settings.get("catalog_url", CATALOG_URL_DEFAULT)
            self.github_token = self.settings.get("github_token", GITHUB_TOKEN_DEFAULT)

        if self.catalog_url:
            self.load_remote_cache()
            self.refresh_remote_catalog()

        self.shortcut_refresh = QShortcut(QKeySequence("F5"), self)
        self.shortcut_refresh.activated.connect(self.refresh_ports)

        self.load_catalog()
        self.refresh_ports()
        self._auto_scan_timer = QTimer(self)
        self._auto_scan_timer.setInterval(2000)
        self._auto_scan_timer.timeout.connect(self.auto_scan_ports)
        self._auto_scan_timer.start()

    # ---------- Тема ----------


    def apply_theme(self, name):
        self.theme_name = name if name in THEMES else "dark"
        self.T = dict(THEMES[self.theme_name])
        app = QApplication.instance()
        app.setStyle("Fusion")
        t = self.T
        pal = app.palette()
        pal.setColor(QPalette.Window, QColor(t["window_bg"]))
        pal.setColor(QPalette.WindowText, QColor(t["text"]))
        pal.setColor(QPalette.Base, QColor(t["input_bg"]))
        pal.setColor(QPalette.AlternateBase, QColor(t["panel_bg"]))
        pal.setColor(QPalette.ToolTipBase, QColor(t["tooltip_bg"]))
        pal.setColor(QPalette.ToolTipText, QColor(t["text"]))
        pal.setColor(QPalette.Text, QColor(t["text"]))
        pal.setColor(QPalette.Button, QColor(t["button_bg"]))
        pal.setColor(QPalette.ButtonText, QColor(t["text"]))
        pal.setColor(QPalette.Highlight, QColor(t["accent"]))
        pal.setColor(QPalette.HighlightedText, QColor("#ffffff" if self.theme_name == "dark" else "#10251a"))
        app.setPalette(pal)
        app.setStyleSheet(_build_theme_qss(t))
        if hasattr(self, "_mobile_nav_bar"):
            self._mobile_nav_bar.setStyleSheet(
                f"background: {t['nav_bg']}; border-top: 1px solid {t['border']};"
            )
        if hasattr(self, "_quick_guide"):
            self._quick_guide.setStyleSheet(
                f"background: {t['nav_active_bg']}; color: {t['text']}; "
                f"border: 1px solid {t['border']}; border-left: 4px solid {t['accent']}; "
                "border-radius: 10px; padding: 10px 12px; font-size: 13px;"
            )

    def set_theme(self, name):
        self.settings["theme"] = name
        self.save_settings()
        self.apply_theme(name)
        self._retheme_widgets()
        self._update_theme_buttons()

    def _update_theme_buttons(self):
        if hasattr(self, "_b_dark"):
            self._b_dark.setChecked(self.theme_name == "dark")
        if hasattr(self, "_b_light"):
            self._b_light.setChecked(self.theme_name == "light")

    def _retheme_widgets(self):
        T = self.T
        def _s(attr, style):
            w = getattr(self, attr, None)
            if w is not None:
                w.setStyleSheet(style)
        cw = getattr(self, "_card_widget", None)
        if cw is not None:
            cw.setStyleSheet(f"QWidget#firmwareCard {{ background-color: {T['card_bg']}; border: 1px solid {T['border']}; border-radius: 14px; }}")
        _s("card_title", f"font-size: 17px; font-weight: bold; color: {T['title_fg']};")
        _s("card_desc", f"background-color: {T['card_bg']}; color: {T['card_text']}; border: none;")
        _s("chip_label", f"color: {T['muted']}; font-size: 11px;")
        if IS_ANDROID:
            _s("status_label", f"color: {T['muted']}; font-size: 11px;")
        _s("monitor_log", f"background-color: {T['monitor_bg']}; color: {T['monitor_fg']}; border: 1px solid {T['border']}; border-radius: 10px;")
        _s("custom_log", f"background-color: {T['monitor_bg']}; color: {T['monitor_fg']}; border: 1px solid {T['border']}; border-radius: 10px;")
        _s("flash_log", f"background-color: {T['flashlog_bg']}; color: {T['flashlog_fg']}; border: 1px solid {T['border']};")
        _s("btn_erase", f"background-color: transparent; color: {T['muted']}; border: 1px solid {T['border']}; padding: 6px 12px; border-radius: 8px; font-size: 12px;")
        if hasattr(self, "_mobile_nav_bar"):
            self._mobile_nav_bar.setStyleSheet(f"background: {T['nav_bg']}; border-top: 1px solid {T['border']};")
        if hasattr(self, "_nav_btns"):
            self._refresh_mobile_nav_buttons()

    def handle_back_key(self):
        """Android Back: пройти назад по мобильной истории; на главной — двойное нажатие для выхода."""
        if not IS_ANDROID:
            return False
        if QApplication.activeModalWidget() is not None:
            return False

        history = getattr(self, "_nav_history", [])
        available_pages = set(self._mobile_nav_pages())
        while history:
            previous_page = history.pop()
            if previous_page in available_pages:
                self.mobile_nav(previous_page, _record_history=False)
                return True

        page = getattr(self, "_nav_page", "main")
        if page != "main":
            self.mobile_nav("main", _record_history=False)
            return True

        # На главной не отправляем Activity в фон через moveTaskToBack.
        # Первое нажатие показывает подсказку, второе за 2 секунды закрывает приложение.
        if getattr(self, "_back_exit_pending", False):
            self._back_exit_pending = False
            self.close()
            return True

        self._back_exit_pending = True
        prompt = "Нажмите «Назад» ещё раз, чтобы выйти"
        status = getattr(self, "status_label", None)
        if status is not None:
            self._back_exit_previous_status = status.text()
            status.setText(prompt)
        QTimer.singleShot(2000, self._reset_back_exit_prompt)
        return True

    def _reset_back_exit_prompt(self):
        self._back_exit_pending = False
        status = getattr(self, "status_label", None)
        if status is not None and status.text() == "Нажмите «Назад» ещё раз, чтобы выйти":
            status.setText(getattr(self, "_back_exit_previous_status", "Готово."))

    def eventFilter(self, obj, event):
        ci = getattr(self, "custom_input", None)
        if ci is not None and obj is ci and event.type() == event.Type.KeyPress \
                and event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.send_custom_command()
            return True
        inp = getattr(self, "input_field", None)
        if inp is not None and obj is inp and event.type() == event.Type.KeyPress \
                and event.key() in (Qt.Key_Return, Qt.Key_Enter) \
                and not (event.modifiers() & Qt.ShiftModifier):
            self.send_command()
            return True
        return super().eventFilter(obj, event)

    def closeEvent(self, event):
        try:
            self.settings["lang"] = getattr(self, "lang", "ru")
            self.save_settings()
        except Exception:
            pass
        # Останавливаем монитор
        self.stop_monitor()
        self.stop_custom_monitor()
        # Останавливаем прошивку, если идёт
        fw = getattr(self, "flash_worker", None)
        if fw is not None and fw.isRunning():
            try:
                fw.wait(3000)
            except Exception:
                pass
        # Останавливаем детекторы портов
        for d in self.detectors:
            try:
                d.wait(2000)
            except Exception:
                pass
        try:
            self.settings["window_geometry"] = bytes(self.saveGeometry().toHex()).decode()
            self.save_settings()
        except Exception:
            pass
        super().closeEvent(event)

    def create_flash_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        h_split = QSplitter(Qt.Vertical if IS_ANDROID else Qt.Horizontal)

        # ЛЕВАЯ ПОЛОВИНА: сверху прошивки с фильтрами, снизу карточка
        left_split = QSplitter(Qt.Vertical)
        top_left = QWidget()
        tl = QVBoxLayout(top_left)
        tl.setContentsMargins(0, 0, 0, 0)
        grid = QGridLayout()
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(4)

        def rlabel(text):
            lbl = QLabel(text)
            lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            return lbl

        self.section_filter = QComboBox()
        self.section_filter.addItems(["Базовые", "Мои прошивки", "Избранное"])
        self.section_filter.currentTextChanged.connect(self.on_filter_changed)
        self.section_filter.setMinimumWidth(60)
        self.type_filter = QComboBox()
        self.type_filter.addItems(["Все", "Bruce", "Marauder", "Компаньон", "Медиостанция"])
        self.type_filter.currentTextChanged.connect(self.on_filter_changed)
        self.type_filter.setMinimumWidth(60)
        self.chip_filter = QComboBox()
        self.chip_filter.addItems(["Все", "ESP32 (CYD)", "ESP32-S3", "ESP32-C3"])
        self.chip_filter.currentTextChanged.connect(self.on_filter_changed)
        self.chip_filter.setMinimumWidth(60)
        self.form_filter = QComboBox()
        self.form_filter.addItems(["Все", "Обычная", "SuperMini"])
        self.form_filter.currentTextChanged.connect(self.on_filter_changed)
        self.form_filter.setMinimumWidth(60)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск по названию...")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self.on_filter_changed)

        grid.addWidget(rlabel("Раздел:"), 0, 0)
        grid.addWidget(self.section_filter, 0, 1)
        grid.addWidget(rlabel("Тип:"), 0, 2)
        grid.addWidget(self.type_filter, 0, 3)
        grid.addWidget(rlabel("Чип:"), 0, 4)
        grid.addWidget(self.chip_filter, 0, 5)
        grid.addWidget(rlabel("Форма:"), 1, 0)
        grid.addWidget(self.form_filter, 1, 1)
        grid.addWidget(self.search_edit, 1, 2, 1, 4)
        grid.setColumnStretch(5, 1)
        if IS_ANDROID:
            from PySide6.QtWidgets import QScrollArea, QFrame, QRadioButton
            self.page_filters = QWidget()
            _fl = QVBoxLayout(self.page_filters)
            _fl.setContentsMargins(12, 4, 12, 12)
            _fl.setSpacing(0)
            _scf = QScrollArea()
            _scf.setWidgetResizable(True)
            _scf.setFrameShape(QFrame.NoFrame)
            _finner = QWidget()
            _fil = QVBoxLayout(_finner)
            _fil.setContentsMargins(14, 8, 14, 8)
            _fil.setSpacing(10)

            for title, combo in (
                ("Раздел", self.section_filter),
                ("Тип прошивки", self.type_filter),
                ("Чип", self.chip_filter),
                ("Форм-фактор", self.form_filter),
            ):
                grid.removeWidget(combo)
                label = QLabel(title)
                label.setStyleSheet("font-weight: 600; padding-top: 8px;")
                _fil.addWidget(label)
                combo.setMinimumHeight(44)
                _fil.addWidget(combo)
            reset = QPushButton("Сбросить фильтры")
            def _reset():
                for combo in (self.section_filter, self.type_filter, self.chip_filter, self.form_filter):
                    combo.setCurrentIndex(0)
                self.search_edit.clear()
            reset.clicked.connect(_reset)
            _fil.addWidget(reset)
            _fil.addStretch(1)
            _scf.setWidget(_finner)
            _fl.addWidget(_scf, 1)
            _btn_apply = QPushButton("Показать результаты")
            _btn_apply.setStyleSheet(
                "QPushButton { border-radius: 18px; padding: 12px; font-size: 15px; font-weight: bold; }"
            )
            _btn_apply.clicked.connect(lambda: self.mobile_nav("catalog"))
            _fl.addWidget(_btn_apply)

            self.page_catalog = QWidget()
            _cl = QVBoxLayout(self.page_catalog)
            _cl.setContentsMargins(12, 8, 12, 12)
            _cl.setSpacing(8)
            _crow = QHBoxLayout()
            _crow.setContentsMargins(8, 6, 8, 4)
            self.search_edit.setParent(None)
            self.search_edit.setPlaceholderText("Поиск прошивки...")
            _crow.addWidget(self.search_edit, 1)
            _btn_filter = QPushButton("Фильтр")
            _btn_filter.setCursor(Qt.PointingHandCursor)
            _btn_filter.setStyleSheet("QPushButton { border-radius: 16px; padding: 8px 14px; font-weight: bold; }")
            _btn_filter.clicked.connect(lambda: self.mobile_nav("filters"))
            self._filter_btn = _btn_filter
            _crow.addWidget(_btn_filter)
            _cl.addLayout(_crow)
            self.catalog_caption = QLabel("Все прошивки:")
            _cl.addWidget(self.catalog_caption)
            self.catalog_list = QListWidget()
            self.catalog_list.setWordWrap(True)
            self.catalog_list.setTextElideMode(Qt.ElideNone)
            self.catalog_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self.catalog_list.setSpacing(3)
            self.catalog_list.currentItemChanged.connect(self.on_firmware_selected)
            self.catalog_list.itemClicked.connect(lambda _i: self.mobile_nav("main"))
            _cl.addWidget(self.catalog_list, 1)
        else:
            tl.addLayout(grid)
            self.catalog_caption = QLabel("Доступные прошивки:")
            tl.addWidget(self.catalog_caption)
            self.catalog_list = QListWidget()
            self.catalog_list.currentItemChanged.connect(self.on_firmware_selected)
            tl.addWidget(self.catalog_list, 1)

        # КАРТОЧКА: описание, кнопки, лог
        card_widget = QWidget()
        card_layout = QVBoxLayout(card_widget)
        card_widget.setObjectName("firmwareCard")
        card_widget.setStyleSheet(f"QWidget#firmwareCard {{ background-color: {self.T['card_bg']}; border: 1px solid {self.T['border']}; border-radius: 14px; }}")
        card_layout.setContentsMargins(12, 12, 12, 12)
        card_layout.setSpacing(8)
        self._card_widget = card_widget
        header_layout = QVBoxLayout()
        header_layout.setSpacing(4)
        self.card_title = QLabel("Выбери прошивку")
        self.card_title.setWordWrap(True)
        self.card_title.setStyleSheet(f"font-size: 17px; font-weight: bold; color: {self.T['title_fg']};")
        header_layout.addWidget(self.card_title)
        self.btn_edit_selected = QPushButton("Изменить")
        self.btn_edit_selected.setStyleSheet("background-color: #d35400; color: white; font-weight: bold; padding: 6px 10px;")
        self.btn_edit_selected.setMinimumHeight(36)
        self.btn_edit_selected.hide()
        self.btn_edit_selected.clicked.connect(self.edit_current_fw)
        self.btn_to_draft = QPushButton("В черновики")
        self.btn_to_draft.setStyleSheet("background-color: #8e7a1e; color: white; font-weight: bold; padding: 6px 10px;")
        self.btn_to_draft.setMinimumHeight(36)
        self.btn_to_draft.hide()
        self.btn_to_draft.clicked.connect(self.to_draft_current)
        self.btn_del_selected = QPushButton("Удалить")
        self.btn_del_selected.setStyleSheet("background-color: #c0392b; color: white; font-weight: bold; padding: 6px 10px;")
        self.btn_del_selected.setMinimumHeight(36)
        self.btn_del_selected.hide()
        self.btn_del_selected.clicked.connect(self.delete_current_fw)
        self.btn_fav = QPushButton("В избранное")
        self.btn_fav.setStyleSheet("background-color: #b8860b; color: white; font-weight: bold; padding: 6px 10px;")
        self.btn_fav.setMinimumHeight(36)
        self.btn_fav.hide()
        self.btn_fav.clicked.connect(self.toggle_favorite)
        self.btn_del_user = QPushButton("Удалить сборку")
        self.btn_del_user.setStyleSheet("background-color: #c0392b; color: white; font-weight: bold; padding: 6px 10px;")
        self.btn_del_user.setMinimumHeight(36)
        self.btn_del_user.hide()
        self.btn_del_user.clicked.connect(self.delete_user_fw)
        _btns = (self.btn_edit_selected, self.btn_to_draft, self.btn_del_selected, self.btn_fav, self.btn_del_user)
        if IS_ANDROID:
            _grid = QGridLayout()
            _grid.setHorizontalSpacing(6)
            _grid.setVerticalSpacing(6)
            for _i, _b in enumerate(_btns):
                _grid.addWidget(_b, _i // 2, _i % 2)
            _grid.setColumnStretch(0, 1)
            _grid.setColumnStretch(1, 1)
            header_layout.addLayout(_grid)
        else:
            _row = QHBoxLayout()
            _row.setSpacing(6)
            for _b in _btns:
                _row.addWidget(_b)
            _row.addStretch()
            header_layout.addLayout(_row)
        card_layout.addLayout(header_layout)
        self.card_author = QLabel("")
        card_layout.addWidget(self.card_author)
        self.card_modules = QLabel("")
        self.card_modules.setWordWrap(True)
        card_layout.addWidget(self.card_modules)
        self.card_desc = QTextEdit()
        self.card_desc.setReadOnly(True)
        self.card_desc.setMaximumHeight(110)
        if IS_ANDROID:
            self.card_desc.setMinimumHeight(52)
            self.card_desc.setMaximumHeight(88)
        self.card_desc.setStyleSheet(f"background-color: {self.T['card_bg']}; color: {self.T['card_text']}; border: none;")
        card_layout.addWidget(self.card_desc)
        self.image_gallery = QWidget()
        self.gallery_layout = QHBoxLayout(self.image_gallery)
        self.gallery_layout.setContentsMargins(0, 0, 0, 0)
        self.gallery_layout.setAlignment(Qt.AlignLeft)
        card_layout.addWidget(self.image_gallery)
        _log_label = QLabel("Лог прошивки:")
        card_layout.addWidget(_log_label)
        self.flash_log = QTextEdit()
        self.flash_log.setReadOnly(True)
        self.flash_log.setMaximumHeight(90)
        self.flash_log.setFont(QFont("Consolas", 8))
        self.flash_log.setStyleSheet(f"background-color: {self.T['flashlog_bg']}; color: {self.T['flashlog_fg']};")
        card_layout.addWidget(self.flash_log)
        self.btn_flash = QPushButton("Прошить")
        self.btn_flash.setStyleSheet("background-color: #27ae60; color: white; font-size: 16px; font-weight: bold; padding: 10px; border-radius: 6px;")
        self.btn_flash.setEnabled(False)
        self.btn_flash.clicked.connect(self.do_flash)
        self.btn_erase = QPushButton("Стереть флеш")
        self.btn_erase.setStyleSheet(f"background-color: transparent; color: {self.T['muted']}; border: 1px solid {self.T['border']}; padding: 6px 12px; border-radius: 6px; font-size: 12px;")
        self.btn_erase.setEnabled(False)
        self.btn_erase.clicked.connect(self.do_erase)
        flash_row = QHBoxLayout()
        flash_row.addWidget(self.btn_flash, 1)
        flash_row.addWidget(self.btn_erase)
        card_layout.addLayout(flash_row)
        if not IS_ANDROID:
            card_widget.setMinimumWidth(430)
        left_split.setChildrenCollapsible(False)
        left_split.setSizes([620, 480])
        try:
            _saved = self._settings.value("left/sizes")
            if _saved:
                left_split.setSizes([int(s) for s in _saved])
        except (AttributeError, TypeError, ValueError):
            pass

        def _save_layout():
            try:
                self._settings.setValue("win/geom", self.saveGeometry())
                self._settings.setValue("left/sizes", [int(s) for s in left_split.sizes()])
            except Exception:
                pass

        QApplication.instance().aboutToQuit.connect(_save_layout)

        # ПРАВАЯ ПОЛОВИНА: маленькое окошко порта + большой монитор
        right_panel = QWidget()
        rl = QVBoxLayout(right_panel)
        rl.setContentsMargins(0, 0, 0, 0)
        port_row = QHBoxLayout()
        _pl = QLabel("Порт:")
        port_row.addWidget(_pl)
        self.port_combo = QComboBox()
        self.port_combo.currentIndexChanged.connect(self.on_port_combo_changed)
        port_row.addWidget(self.port_combo, 1)
        self.btn_refresh = QPushButton("Обновить")
        self.btn_refresh.clicked.connect(self.refresh_ports)
        port_row.addWidget(self.btn_refresh)
        self._gear_btn = QPushButton("⚙")
        self._gear_btn.setFixedSize(38, 32)
        self._gear_btn.setCursor(Qt.PointingHandCursor)
        self._gear_btn.setStyleSheet("QPushButton { border-radius: 16px; font-size: 16px; padding: 2px; }")
        self._gear_btn.clicked.connect(lambda: self.mobile_nav("settings"))
        port_row.addWidget(self._gear_btn)
        if IS_ANDROID:
            _pl.setText("Порт: USB")
            self.port_combo.hide()
            self.btn_refresh.hide()
        rl.addLayout(port_row)
        self.chip_label = QLabel("Чип не определён")
        self.chip_label.setStyleSheet(f"color: {self.T['muted']}; font-size: 11px;")
        rl.addWidget(self.chip_label)
        self.monitor_status = QLabel("Монитор выключен")
        if IS_ANDROID:
            monitor_toggle = QPushButton("Монитор порта ▾")
            monitor_toggle.setCheckable(True)
            rl.addWidget(monitor_toggle)
            monitor_content = QWidget()
            monitor_layout = QVBoxLayout(monitor_content)
            monitor_layout.setContentsMargins(0, 0, 0, 0)
            monitor_layout.setSpacing(5)
            monitor_layout.addWidget(self.monitor_status)
        else:
            monitor_layout = rl
            rl.addWidget(self.monitor_status)
        self.monitor_log = QTextEdit()
        self.monitor_log.setReadOnly(True)
        self.monitor_log.setFont(QFont("Consolas", 9))
        self.monitor_log.setStyleSheet(f"background-color: {self.T['monitor_bg']}; color: {self.T['monitor_fg']};")
        if not IS_ANDROID:
            self.monitor_log.setMinimumWidth(380)
        self.monitor_log.setMinimumHeight(220)
        monitor_layout.addWidget(self.monitor_log, 1)
        self.input_field = QTextEdit()
        self.input_field.setMaximumHeight(56)
        self.input_field.setPlaceholderText("Команда для монитора (Enter — отправить)...")
        send_row = QHBoxLayout()
        self.btn_send = QPushButton("Отправить")
        self.btn_send.clicked.connect(self.send_command)
        send_row.addWidget(self.input_field, 1)
        send_row.addWidget(self.btn_send)
        monitor_layout.addLayout(send_row)
        if IS_ANDROID:
            monitor_toggle.toggled.connect(monitor_content.setVisible)
            monitor_toggle.toggled.connect(lambda checked: monitor_toggle.setText("Монитор порта ▴" if checked else "Монитор порта ▾"))
            rl.addWidget(monitor_content)
            monitor_content.hide()
        h_split.setChildrenCollapsible(False)
        if IS_ANDROID:
            layout.setContentsMargins(0, 0, 0, 0)
            log_toggle = QPushButton("Журнал прошивки ▾")
            log_toggle.setCheckable(True)
            card_layout.insertWidget(card_layout.indexOf(_log_label), log_toggle)
            _log_label.hide()
            self.flash_log.hide()
            log_toggle.toggled.connect(self.flash_log.setVisible)
            log_toggle.toggled.connect(lambda checked: log_toggle.setText("Журнал прошивки ▴" if checked else "Журнал прошивки ▾"))
            self._log_toggle = log_toggle
            self.monitor_log.setMinimumHeight(60)
            self.monitor_log.setMaximumHeight(120)
            self.input_field.setMaximumHeight(40)
            from PySide6.QtWidgets import QScrollArea, QFrame
            _sc = QScrollArea()
            _sc.setWidgetResizable(True)
            _sc.setFrameShape(QFrame.NoFrame)
            _inner = QWidget()
            _il = QVBoxLayout(_inner)
            _il.setContentsMargins(12, 8, 12, 12)
            _il.setSpacing(10)
            self._quick_guide = QLabel(
                "Быстрый старт\n1. Подключи ESP32 кабелем USB.\n"
                "2. Открой каталог и выбери прошивку для своей платы.\n"
                "3. Вернись сюда и нажми «Прошить». Не отключай кабель до завершения."
            )
            self._quick_guide.setWordWrap(True)
            self._quick_guide.setStyleSheet(
                f"background: {self.T['nav_active_bg']}; color: {self.T['text']}; "
                f"border: 1px solid {self.T['border']}; border-left: 4px solid {self.T['accent']}; "
                "border-radius: 10px; padding: 10px 12px; font-size: 13px;"
            )
            guide_toggle = QPushButton("Быстрый старт ▾")
            guide_toggle.setCheckable(True)
            guide_toggle.toggled.connect(self._quick_guide.setVisible)
            _il.addWidget(guide_toggle)
            _il.addWidget(self._quick_guide)
            self._quick_guide.hide()
            _il.addWidget(right_panel)
            _fw_bar = QPushButton("Выбрать прошивку →")
            _fw_bar.setCursor(Qt.PointingHandCursor)
            _fw_bar.setStyleSheet(
                "QPushButton { border-radius: 14px; padding: 10px; font-size: 14px; font-weight: bold; }"
            )
            _fw_bar.clicked.connect(lambda: self.mobile_nav("catalog"))
            self._fw_bar = _fw_bar
            _il.addWidget(_fw_bar)
            _il.addWidget(card_widget)
            _il.addStretch(1)
            _sc.setWidget(_inner)
            layout.addWidget(_sc, 1)
            self.tabs.addTab(tab, "Прошивки")
            self.tabs.addTab(self.page_catalog, "Каталог")
            self.tabs.addTab(self.page_filters, "Фильтры")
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
            self.tabs.addTab(tab, "Прошивки")




    def _mobile_nav_pages(self):
        pages = ["main", "catalog", "filters", "settings"]
        if getattr(self, "is_dev", False):
            if getattr(self, "admin_tab_index", -1) >= 0:
                pages.append("admin")
            if getattr(self, "custom_tab_index", -1) >= 0:
                pages.append("custom")
        return pages

    def _refresh_mobile_nav_buttons(self):
        if not IS_ANDROID or not hasattr(self, "_mobile_nav_layout"):
            return
        labels = {
            "main": ("Прошивки" if self.lang == "ru" else "Flash"),
            "catalog": ("Каталог" if self.lang == "ru" else "Catalog"),
            "filters": ("Фильтры" if self.lang == "ru" else "Filters"),
            "settings": ("Настройки" if self.lang == "ru" else "Settings"),
            "admin": ("Черновики" if self.lang == "ru" else "Drafts"),
            "custom": ("Конструктор" if self.lang == "ru" else "Builder"),
        }
        # Полностью очищаем layout, включая stretch, чтобы при смене темы/языка
        # не накапливались пустые элементы.
        while self._mobile_nav_layout.count():
            item = self._mobile_nav_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        for col in range(4):
            self._mobile_nav_layout.setColumnStretch(col, 0)
        self._nav_btns = {}
        t = self.T
        for i, page in enumerate(self._mobile_nav_pages()):
            b = QPushButton(labels[page])
            b.setCheckable(True)
            b.setMinimumHeight(42)
            b.setMinimumWidth(0)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(
                f"QPushButton {{ background: {t['nav_bg']}; color: {t['muted']}; border: none; "
                f"border-radius: 9px; padding: 7px 3px; font-size: 12px; font-weight: 600; }}"
                f"QPushButton:checked {{ background: {t['nav_active_bg']}; color: {t['nav_active_fg']}; "
                f"border: 1px solid {t['accent']}; }}"
            )
            b.clicked.connect(lambda checked=False, p=page: self.mobile_nav(p))
            row, col = (divmod(i, 3) if self.is_dev else (0, i))
            self._mobile_nav_layout.addWidget(b, row, col)
            self._mobile_nav_layout.setColumnStretch(col, 1)
            self._nav_btns[page] = b
        active = getattr(self, "_nav_page", "main")
        if active in self._nav_btns:
            self._nav_btns[active].setChecked(True)

    def mobile_nav(self, page, _record_history=True):
        _names = {
            "main": "Прошивки",
            "catalog": "Каталог",
            "filters": "Фильтры",
            "settings": "Настройки",
            "admin": "Админ (Черновики)",
            "custom": "Кастом",
        }
        _titles = getattr(self, "_titles_map", {
            "main": "Wynonaha Flasher", "catalog": "Все прошивки",
            "filters": "Фильтры поиска", "settings": "Настройки",
            "admin": "Администрирование · Черновики", "custom": "Конструктор прошивки",
        })
        _target = _names.get(page)
        if _target is None:
            return
        _idx = next((
            i for i in range(self.tabs.count())
            if self.tabs.tabText(i) == _target or self.tabs.tabText(i).startswith(_target)
        ), None)
        if _idx is None:
            return

        current_page = getattr(self, "_nav_page", None)
        if page != "main" and getattr(self, "_back_exit_pending", False):
            self._reset_back_exit_prompt()
        if current_page == page and _idx == self.tabs.currentIndex():
            return

        if _record_history and current_page and current_page != page:
            history = getattr(self, "_nav_history", None)
            if history is None:
                history = []
                self._nav_history = history
            # Не складываем подряд одинаковые страницы.
            if not history or history[-1] != current_page:
                history.append(current_page)

        self._nav_page = page
        for _p, _b in getattr(self, "_nav_btns", {}).items():
            _b.setChecked(_p == page)
        _topbar = getattr(self, "_topbar", None)
        if _topbar is not None:
            _topbar.show()
        _back = getattr(self, "_back_btn", None)
        if _back is not None:
            _back.setVisible(page != "main")
        _pt = getattr(self, "_page_title", None)
        if _pt is not None:
            _pt.setText(_titles.get(page, ""))

        self.tabs.setCurrentIndex(_idx)

    def _build_mobile_nav(self):
        if not IS_ANDROID or getattr(self, "_nav_built", False):
            return
        self._nav_built = True
        _topbar = QWidget()
        _tl = QHBoxLayout(_topbar)
        _tl.setContentsMargins(12, 8, 12, 8)
        _back = QPushButton("←")
        _back.setFixedSize(42, 42)
        _back.setCursor(Qt.PointingHandCursor)
        _back.clicked.connect(lambda: self.handle_back_key())
        self._back_btn = _back
        _tl.addWidget(_back)
        _tl.addSpacing(8)
        self._page_title = QLabel("")
        self._page_title.setStyleSheet("font-size: 17px; font-weight: 700;")
        _tl.addWidget(self._page_title, 1)

        _nav_bar = QWidget()
        _nav_bar.setObjectName("mobileNavBar")
        _nav_bar.setStyleSheet(f"background: {self.T['nav_bg']}; border-top: 1px solid {self.T['border']};")
        _nav_outer = QHBoxLayout(_nav_bar)
        _nav_outer.setContentsMargins(8, 5, 8, 5)
        _nav_outer.setSpacing(0)
        _nav_inner = QWidget()
        self._mobile_nav_layout = QGridLayout(_nav_inner)
        self._mobile_nav_layout.setContentsMargins(0, 0, 0, 0)
        self._mobile_nav_layout.setSpacing(5)
        _nav_outer.addWidget(_nav_inner)
        self._mobile_nav_bar = _nav_bar

        _central = QWidget()
        _cl = QVBoxLayout(_central)
        _cl.setContentsMargins(0, 0, 0, 0)
        _cl.setSpacing(0)
        _cl.addWidget(_topbar)
        _cl.addWidget(self.tabs, 1)
        # Reparent before replacing the old central widget; status is shared across pages.
        status_strip = QWidget()
        status_layout = QVBoxLayout(status_strip)
        status_layout.setContentsMargins(12, 3, 12, 5)
        status_layout.setSpacing(4)
        self.status_label.setStyleSheet(f"color: {self.T['muted']}; font-size: 11px;")
        status_layout.addWidget(self.status_label)
        status_layout.addWidget(self.progress_bar)
        _cl.addWidget(status_strip)
        _cl.addWidget(_nav_bar)
        self.setCentralWidget(_central)
        self.tabs.tabBar().hide()
        self._topbar = _topbar
        _topbar.show()
        self._refresh_mobile_nav_buttons()
        self.mobile_nav("main")
        self.apply_language()

    def create_admin_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        if IS_ANDROID:
            layout.setContentsMargins(12, 10, 12, 12)
            layout.setSpacing(10)
            heading = QLabel("Черновики прошивок")
            heading.setStyleSheet("font-size: 19px; font-weight: 700;")
            layout.addWidget(heading)
        btn_row = QGridLayout() if IS_ANDROID else QHBoxLayout()
        def _add_admin_action(widget, position):
            if IS_ANDROID:
                widget.setStyleSheet("")
                widget.setObjectName(["primary", "", "", "danger", "", ""][position])
                widget.setMinimumHeight(44)
                widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
                btn_row.addWidget(widget, position // 2, position % 2)
            else:
                btn_row.addWidget(widget)
        btn_add = QPushButton("＋ Черновик" if IS_ANDROID else "+ Добавить новый черновик")
        btn_add.setToolTip("Создать новую прошивку в черновиках")
        btn_add.setStyleSheet("background-color: #2b5c2b; color: white; font-weight: bold; padding: 5px;")
        btn_add.clicked.connect(self.open_add_dialog)
        _add_admin_action(btn_add, 0)

        self.btn_publish = QPushButton("Опубликовать" if IS_ANDROID else "Опубликовать выбранный")
        self.btn_publish.setToolTip("Опубликовать выбранный черновик в общем каталоге")
        self.btn_publish.setStyleSheet("background-color: #2980b9; color: white; font-weight: bold; padding: 5px;")
        self.btn_publish.setEnabled(False)
        self.btn_publish.clicked.connect(self.publish_draft)
        _add_admin_action(self.btn_publish, 1)

        self.btn_test_draft = QPushButton("Прошить" if IS_ANDROID else "Прошить черновик")
        self.btn_test_draft.setToolTip("Проверить выбранный черновик на подключённой ESP32")
        self.btn_test_draft.setStyleSheet("background-color: #d35400; color: white; font-weight: bold; padding: 5px;")
        self.btn_test_draft.setEnabled(False)
        self.btn_test_draft.clicked.connect(self.test_draft)
        _add_admin_action(self.btn_test_draft, 2)

        self.btn_del_draft = QPushButton("Удалить" if IS_ANDROID else "Удалить черновик")
        self.btn_del_draft.setToolTip("Удалить выбранный черновик")
        self.btn_del_draft.setStyleSheet("background-color: #c0392b; color: white; font-weight: bold; padding: 5px;")
        self.btn_del_draft.setEnabled(False)
        self.btn_del_draft.clicked.connect(self.delete_draft)
        _add_admin_action(self.btn_del_draft, 3)

        btn_export = QPushButton("Экспорт" if IS_ANDROID else "Экспорт каталога")
        btn_export.setToolTip("Сохранить каталог в файл")
        btn_export.clicked.connect(self.export_catalog)
        _add_admin_action(btn_export, 4)
        btn_import = QPushButton("Импорт" if IS_ANDROID else "Импорт каталога")
        btn_import.setToolTip("Загрузить каталог из файла")
        btn_import.clicked.connect(self.import_catalog)
        _add_admin_action(btn_import, 5)
        if not IS_ANDROID:
            btn_row.addStretch()
        layout.addLayout(btn_row)
        if IS_ANDROID:
            admin_hint = QLabel("Админ-процесс: создай черновик → выбери его и проверь на ESP32 → опубликуй. Импорт и экспорт позволяют переносить каталог между сборками.")
            admin_hint.setWordWrap(True)
            admin_hint.setStyleSheet(f"color: {self.T['muted']}; padding: 6px 2px;")
            layout.addWidget(admin_hint)
            self.admin_hint = admin_hint

        psram_row = QHBoxLayout()
        self.chk_psram = QCheckBox("Есть PSRAM" if IS_ANDROID else "Плата: есть PSRAM (влияет на подсветку совместимости прошивок)")
        self.chk_psram.setToolTip("Укажи, есть ли на плате PSRAM: это влияет на подсветку совместимости прошивок.")
        self.chk_psram.setChecked(self._board_has_psram())
        self.chk_psram.toggled.connect(self.on_psram_toggled)
        psram_row.addWidget(self.chk_psram)
        psram_row.addStretch()
        layout.addLayout(psram_row)

        self.draft_list = QListWidget()
        if IS_ANDROID:
            self._draft_count = QLabel("Черновики: 0")
            layout.addWidget(self._draft_count)
            self.draft_list.setWordWrap(True)
            self.draft_list.setTextElideMode(Qt.ElideNone)
            self.draft_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.draft_list.currentItemChanged.connect(self.on_draft_selected)
        layout.addWidget(self.draft_list)

        self.admin_tab_index = self.tabs.addTab(tab, "Админ (Черновики)")
        self._refresh_mobile_nav_buttons()

    def create_custom_tab(self):
        if not getattr(self, "is_dev", False):
            self.custom_tab_index = -1
            return
        tab = QWidget()
        if IS_ANDROID:
            outer_layout = QVBoxLayout(tab)
            outer_layout.setContentsMargins(0, 0, 0, 0)
            custom_scroll = QScrollArea()
            custom_scroll.setWidgetResizable(True)
            custom_scroll.setFrameShape(QFrame.NoFrame)
            custom_content = QWidget()
            layout = QVBoxLayout(custom_content)
            layout.setContentsMargins(12, 8, 12, 12)
            custom_scroll.setWidget(custom_content)
            outer_layout.addWidget(custom_scroll)
        else:
            layout = QVBoxLayout(tab)

        title = QLabel("Конструктор прошивки")
        title.setStyleSheet("font-size: 18px; font-weight: bold; padding: 6px;")
        layout.addWidget(title)
        if IS_ANDROID:
            builder_hint = QLabel("Выбирай тип платы, экран и функции в списке. Предпросмотр обновляется автоматически. Внизу — сборка готовой прошивки.")
            builder_hint.setWordWrap(True)
            builder_hint.setStyleSheet(f"color: {self.T['muted']}; padding: 4px 2px;")
            layout.addWidget(builder_hint)

        splitter = QSplitter(Qt.Vertical if IS_ANDROID else Qt.Horizontal)

        self.custom_tree = QTreeWidget()
        self.custom_tree.setHeaderLabel("Компоненты")
        splitter.addWidget(self.custom_tree)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        self.preview_label = QLabel("Загрузка...")
        self.preview_label.setAlignment(Qt.AlignCenter)
        if IS_ANDROID:
            self.preview_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
            self.custom_tree.setWordWrap(True)
            self.custom_tree.setIndentation(14)
            self.custom_tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self.custom_tree.setStyleSheet("QTreeView::item { min-height: 38px; }")
        self.preview_label.setMinimumHeight(150 if IS_ANDROID else 260)
        self.preview_tick = 0
        self.preview_mode = None
        self.preview_key = None
        self.preview_timer = QTimer(self)
        self.preview_timer.timeout.connect(self.preview_animate)
        self.preview_timer.start(140)
        right_layout.addWidget(self.preview_label, 1)
        self.custom_info = QLabel("Выбирай компоненты слева — предпросмотр обновится сразу.")
        self.custom_info.setWordWrap(True)
        right_layout.addWidget(self.custom_info)
        splitter.addWidget(right)
        splitter.setSizes([300, 240] if IS_ANDROID else [320, 760])
        if IS_ANDROID:
            splitter.setMinimumHeight(650)
        layout.addWidget(splitter, 1)

        self.custom_choice = {"chip": "ESP32-S3", "flash": "8MB", "psram": "Нет",
                              "screen": 'ILI9341 2.8" (320x240)', "emotion": "Радость",
                              "kind": "Компаньон (базовая)"}
        self.custom_modules_on = set()
        self.custom_emotions = [self.custom_choice.get("emotion")] if self.custom_choice.get("emotion") else []
        self.custom_features = set()

        tree = self.custom_tree

        def add_group(name, labels, checked):
            top = QTreeWidgetItem([name])
            tree.addTopLevelItem(top)
            for lb in labels:
                c = QTreeWidgetItem([lb])
                c.setCheckState(0, Qt.Checked if lb == checked else Qt.Unchecked)
                top.addChild(c)
            return top

        add_group("Тип прошивки", list(CUSTOM_KINDS), self.custom_choice["kind"])
        it_board = add_group("Плата", ["Чип: ESP32-S3", "Чип: ESP32-C3"], "Чип: " + self.custom_choice["chip"])
        it_mem = QTreeWidgetItem(["Память (flash)"])
        it_board.addChild(it_mem)
        for label in ["4MB", "8MB", "16MB"]:
            c = QTreeWidgetItem([label])
            c.setCheckState(0, Qt.Checked if label == self.custom_choice["flash"] else Qt.Unchecked)
            it_mem.addChild(c)
        it_psram = QTreeWidgetItem(["PSRAM"])
        it_board.addChild(it_psram)
        for label in ["Нет", "2MB", "8MB"]:
            c = QTreeWidgetItem([label])
            c.setCheckState(0, Qt.Checked if label == self.custom_choice["psram"] else Qt.Unchecked)
            it_psram.addChild(c)
        add_group("Экран", list(CUSTOM_SCREENS), self.custom_choice["screen"])
        add_group("Эмоции", CUSTOM_EMOTIONS, self.custom_choice["emotion"])
        it_feat = QTreeWidgetItem(["Функции"])
        tree.addTopLevelItem(it_feat)
        for label in KIND_FEATURES.get(self.custom_choice["kind"], []):
            c = QTreeWidgetItem([label])
            c.setCheckState(0, Qt.Unchecked)
            it_feat.addChild(c)
        it_mod = QTreeWidgetItem(["Модули"])
        tree.addTopLevelItem(it_mod)
        for label in KIND_MODULES.get(self.custom_choice["kind"], []):
            c = QTreeWidgetItem([label])
            c.setCheckState(0, Qt.Unchecked)
            it_mod.addChild(c)

        def _mark_emo(_it):
            for _j in range(_it.childCount()):
                _ch = _it.child(_j)
                if _ch.parent() is not None and _ch.parent().text(0) == "Эмоции" and _ch.text(0) in self.custom_emotions:
                    _ch.setCheckState(0, Qt.Checked)
                _mark_emo(_ch)
        for _ti in range(tree.topLevelItemCount()):
            _mark_emo(tree.topLevelItem(_ti))
        self.custom_tree = tree
        tree.collapseAll()
        tree.itemChanged.connect(self.on_custom_item_changed)
        tree.currentItemChanged.connect(self.on_custom_current_changed)
        tree.itemClicked.connect(self.on_custom_item_clicked)
        tree.itemPressed.connect(self.on_custom_item_pressed)

        self.btn_custom_build = QPushButton("Собрать прошивку")
        self.btn_custom_build.setStyleSheet("background-color: #6a4fbb; color: white; font-size: 15px; font-weight: bold; padding: 10px; border-radius: 6px;")
        self.btn_custom_build.clicked.connect(self.build_custom_firmware)
        layout.addWidget(self.btn_custom_build)

        mon_head = QHBoxLayout()
        self.custom_monitor_status = QLabel("Монитор выключен")
        mon_head.addWidget(self.custom_monitor_status)
        mon_head.addStretch()
        layout.addLayout(mon_head)
        self.custom_log = QTextEdit()
        self.custom_log.setReadOnly(True)
        self.custom_log.setMinimumHeight(140)
        self.custom_log.setFont(QFont("Consolas", 9))
        self.custom_log.setStyleSheet(f"background-color: {self.T['monitor_bg']}; color: {self.T['monitor_fg']}; border: 1px solid {self.T['border']}; border-radius: 10px;")
        layout.addWidget(self.custom_log)
        in_row = QHBoxLayout()
        self.custom_input = QTextEdit()
        self.custom_input.hide()
        self.custom_input.setPlaceholderText("Команда в порт — Enter для отправки...")
        self.custom_input.setVisible(IS_ANDROID)
        self.custom_input.setFixedHeight(50)
        self.custom_input.installEventFilter(self)
        in_row.addWidget(self.custom_input)
        btn_send = QPushButton("Отправить")
        btn_send.clicked.connect(self.send_custom_command)
        in_row.addWidget(btn_send)
        layout.addLayout(in_row)

        self.custom_tab_index = self.tabs.addTab(tab, "Кастом")
        self.custom_tab_built = True
        self._refresh_mobile_nav_buttons()
        self.update_preview()

    def on_custom_item_changed(self, item, col):
        parent = item.parent()
        if parent is None:
            return
        text = item.text(0)
        group = parent.text(0)
        if group == "Эмоции":
            if item.checkState(0) == Qt.Checked:
                if text not in self.custom_emotions:
                    self.custom_emotions.append(text)
            elif text in self.custom_emotions:
                self.custom_emotions.remove(text)
            self.custom_choice["emotion"] = self.custom_emotions[0] if self.custom_emotions else CUSTOM_EMOTIONS[0]
            self.update_preview()
            return
        if group == "Модули":
            if item.checkState(0) == Qt.Checked:
                self.custom_modules_on.add(text)
            else:
                self.custom_modules_on.discard(text)
        elif group == "Функции":
            if item.checkState(0) == Qt.Checked:
                self.custom_features.add(text)
            else:
                self.custom_features.discard(text)
        else:
            if item.checkState(0) != Qt.Checked:
                return
            for i in range(parent.childCount()):
                ch = parent.child(i)
                if ch is not item:
                    ch.setCheckState(0, Qt.Unchecked)
            if group == "Тип прошивки":
                self.custom_choice["kind"] = text
                self.apply_kind_modules()
            if group == "Плата":
                self.custom_choice["chip"] = text.replace("Чип: ", "")
            elif group == "Память (flash)":
                self.custom_choice["flash"] = text
            elif group == "PSRAM":
                self.custom_choice["psram"] = text
            elif group == "Экран":
                self.custom_choice["screen"] = text
            elif group == "Эмоции":
                self.custom_choice["emotion"] = text
        if group == "Модули":
            if item.checkState(0) == Qt.Checked:
                self.preview_label.setText("")
                self.preview_label.setPixmap(self.draw_module_icon(text))
                return
            self.update_preview()
            return
        self.update_preview()

    def on_custom_current_changed(self, current, previous):
        if current is None:
            return
        t = current.text(0)
        if t in CUSTOM_KINDS:
            self.custom_info.setText(f"{t}: {CUSTOM_KINDS[t]}")
        elif t in CUSTOM_MODULES:
            self.custom_info.setText(f"{t}: {CUSTOM_MODULES[t]}")
        elif t in CUSTOM_FEATURES:
            self.custom_info.setText(f"{t}: {CUSTOM_FEATURES[t]}")
        elif t.startswith("Чип:"):
            self.custom_info.setText(f"Целевой чип: {t[5:]}. Прошивка соберётся под эту плату.")
        elif t == "Экран":
            self.custom_info.setText("Выбери дисплей — предпросмотр покажет, как эмоция выглядит на нём.")
        elif t == "Эмоции":
            self.custom_info.setText("Отметь эмоции (можно несколько) — первая станет стартовой, предпросмотр прокручивает их по кругу.")
        elif t == "Функции":
            self.custom_info.setText("Отметь функции прошивки — они войдут в сборку.")
        elif t == "Плата":
            self.custom_info.setText("Выбери чип, память и PSRAM — от этого зависит сборка прошивки.")
        if t in CUSTOM_MODULES:
            self.preview_label.setText("")
            self.preview_label.setPixmap(self.draw_module_icon(t))
            return
        self.update_preview()

    def on_custom_item_pressed(self, item, col):
        self._press_state = item.checkState(0) if item.parent() is not None else None

    def on_custom_item_clicked(self, item, col):
        if item.parent() is None:
            return
        ps = getattr(self, "_press_state", None)
        if ps is not None and item.checkState(0) != ps:
            return  # клик по квадратику: Qt уже переключил — не переключаем второй раз
        st = item.checkState(0)
        item.setCheckState(0, Qt.Unchecked if st == Qt.Checked else Qt.Checked)

    def _start_preview_movie(self, emo):
        """Крутит анимированный GIF эмоции из assets/emotions, если он есть."""
        from PySide6.QtGui import QMovie
        from PySide6.QtCore import QSize
        path = os.path.normpath(os.path.join(RES_ROOT, "assets", "emotions", f"{emo}.gif"))
        movie = getattr(self, "preview_movie", None)
        if movie is not None and getattr(movie, "_wpath", None) == path:
            return True  # нужная гифка уже крутится
        if not os.path.exists(path):
            self.preview_movie = None
            return False
        movie = QMovie(path)
        movie.setCacheMode(QMovie.CacheAll)
        pm0 = movie.currentPixmap()
        sw, sh = (pm0.width(), pm0.height()) if not pm0.isNull() else (160, 128)
        k = 240.0 / max(sw, sh)
        movie.setScaledSize(QSize(int(sw * k), int(sh * k)))
        self.preview_label.setMovie(movie)
        movie.start()
        self.preview_movie = movie
        self.preview_movie._wpath = path
        return True

    def update_preview(self):
        if not getattr(self, "custom_tab_built", False):
            return
        scr = self.custom_choice["screen"]
        spec = CUSTOM_SCREENS.get(scr)
        if spec is None:
            self.preview_label.setPixmap(QPixmap())
            self.preview_label.setText("Экран не выбран — предпросмотр недоступен")
            return
        w, h, mono = spec
        kind = self.custom_choice.get("kind", "")
        emo = self.custom_choice["emotion"]
        if kind == "Компаньон (базовая)":
            emos = list(getattr(self, "custom_emotions", None) or ([emo] if emo else []))
            if emos:
                emo = emos[(getattr(self, "preview_tick", 0) // 40) % len(emos)]
        if kind == "Компаньон (базовая)" and self._start_preview_movie(emo):
            pass
        else:
            if getattr(self, "preview_movie", None) is not None:
                self.preview_movie.stop()
                self.preview_movie = None
            self.preview_label.setMovie(None)
            pm2 = (self.draw_screen_preview(w, h, mono, emo)
                   if kind == "Компаньон (базовая)"
                   else self.draw_kind_screen_preview(w, h, mono, kind))
            self.preview_label.setText("")
            if IS_ANDROID:
                pm2 = pm2.scaled(max(120, self.preview_label.width()), max(150, self.preview_label.height()), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.preview_label.setPixmap(pm2)
        mods = ", ".join(sorted(self.custom_modules_on)) or "нет"
        self.custom_info.setText(
            f"Плата: {self.custom_choice['chip']} | Flash: {self.custom_choice['flash']} | PSRAM: {self.custom_choice['psram']}\n"
            f"Экран: {scr}\n"
            f"Тип: {kind}\n"
            f"Функции: {', '.join(sorted(self.custom_features)) or 'нет'}\n"
            f"Модули: {mods}"
        )

    FW_EMOTION_MAP = {
        "Нейтрально": "idle",
        "Радость": "happy",
        "Смех": "laugh",
        "Грусть": "sad",
        "Плач": "cry",
        "Сон": "sleep",
        "Удивление": "surprise",
        "Пение": "sing",
    }

    def fw_face_pixmap(self, *a, **kw):
        w = a[0] if len(a) > 0 else kw.get("w", 160)
        h = a[1] if len(a) > 1 else kw.get("h", 120)
        mono = a[2] if len(a) > 2 else kw.get("mono", False)
        emotion = a[3] if len(a) > 3 else kw.get("emotion", "")
        tick = a[4] if len(a) > 4 else kw.get("tick", 0)
        state = self.FW_EMOTION_MAP.get(emotion)
        if state is None:
            return None
        import math
        from PySide6.QtGui import QPixmap, QPainter, QColor, QPen, QPainterPath
        from PySide6.QtCore import QRectF
        from PySide6.QtCore import Qt
        bgc = QColor("#000000") if mono else QColor("#14141c")
        fgc = QColor("#ffffff") if mono else QColor("#3dff6e")
        pup = QColor("#000000") if mono else QColor("#0d0d12")
        pm = QPixmap(128, 64)
        pm.fill(bgc)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, False)
        pen = QPen(fgc, 1)
        p.setPen(pen)
        cycle = tick % 90
        blink = (cycle - 85) if cycle >= 85 else -1
        gazes = [(0, 0), (-3, -2), (3, 1), (0, 2), (-2, 0)]
        gx, gy = gazes[(tick // 40) % 5]

        def eyes(c1, c2, cy, ew, eh, gx2, gy2, bl):
            hh = max(1, eh - bl * (eh // 4)) if bl >= 0 else eh
            for cx in (c1, c2):
                path = QPainterPath()
                path.addRoundedRect(QRectF(cx - ew / 2, cy - hh / 2, ew, hh), 4, 4)
                p.fillPath(path, fgc)
            if hh > 6:
                for cx in (c1, c2):
                    p.fillRect(cx - 3 + gx2, cy - 3 + gy2, 6, 6, pup)

        def caret_eyes():
            p.drawLine(34, 30, 44, 22)
            p.drawLine(44, 22, 54, 30)
            p.drawLine(74, 30, 84, 22)
            p.drawLine(84, 22, 94, 30)

        def smile(y0, amp, invert=False):
            for x in range(48, 81):
                v = math.sin((x - 48) * math.pi / 32)
                y = y0 - amp * v if invert else y0 + amp * v
                p.fillRect(x, int(round(y)), 1, 1, fgc)

        def draw_z(x, y):
            p.fillRect(x, y, 6, 1, fgc)
            p.fillRect(x, y + 5, 6, 1, fgc)
            for i in range(5):
                p.fillRect(x + 5 - i, y + 1 + i, 1, 1, fgc)

        if state == "idle":
            eyes(44, 84, 28, 26, 30, gx, gy, blink)
            p.fillRect(54, 50, 20, 1, fgc)
        elif state == "happy":
            caret_eyes()
            smile(48, 8)
        elif state == "laugh":
            caret_eyes()
            for x in range(48, 81):
                yy = 48 + int(round(8 * math.sin((x - 48) * math.pi / 32)))
                p.fillRect(x, 46, 1, yy - 44, fgc)
        elif state == "sad":
            eyes(44, 84, 28, 22, 22, 0, 2, -1)
            smile(54, 6, invert=True)
        elif state == "cry":
            p.fillRect(34, 28, 20, 1, fgc)
            p.fillRect(74, 28, 20, 1, fgc)
            smile(54, 6, invert=True)
            ty = (tick * 2) % 22
            for cx in (44, 84):
                p.fillRect(cx - 1, 36 + ty, 2, 5, fgc)
        elif state == "sleep":
            p.fillRect(32, 30, 24, 1, fgc)
            p.fillRect(72, 30, 24, 1, fgc)
            zz = (tick // 15) % 3
            draw_z(96, 18 - zz * 4)
        elif state == "surprise":
            p.drawEllipse(31, 15, 26, 26)
            p.drawEllipse(71, 15, 26, 26)
            p.setBrush(fgc)
            p.drawEllipse(58, 46, 12, 12)
            p.setBrush(Qt.NoBrush)
        elif state == "sing":
            eyes(44, 84, 26, 26, 28, 0, 0, blink)
            mh = 3 + ((tick * 12) % 255) * 14 // 255
            path = QPainterPath()
            path.addRoundedRect(QRectF(54, 50 - mh / 2, 20, mh), 3, 3)
            p.fillPath(path, fgc)
        p.end()

        out = QPixmap(max(int(w), 1), max(int(h), 1))
        out.fill(bgc)
        p2 = QPainter(out)
        sc = min(out.width() / 128.0, out.height() / 64.0)
        pw = int(128 * sc)
        ph = int(64 * sc)
        p2.drawPixmap((out.width() - pw) // 2, (out.height() - ph) // 2, pw, ph, pm)
        p2.end()
        return out

    def draw_face_pixmap(self, *a, **kw):
        pm = self.fw_face_pixmap(*a, **kw)
        if pm is not None:
            return pm
        return self.draw_face_pixmap_legacy(*a, **kw)

    def draw_face_pixmap_legacy(self, w, h, mono, emotion, tick=None):
        t = tick if tick is not None else getattr(self, "preview_tick", 0)
        pm = QPixmap(w, h)
        bg = QColor("#000000") if mono else QColor("#101020")
        fg = QColor("#ffffff") if mono else QColor("#3dff5e")
        pm.fill(bg)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        cx, cy = w / 2.0, h / 2.0
        s = min(w, h)
        edx = w * 0.20
        ey = cy - s * 0.10
        blink = (t % 30) >= 27
        dark = QColor("#000000") if mono else QColor("#101020")
        hlcol = QColor("#000000") if mono else QColor("#ffffff")
        tonguecol = fg if mono else QColor(255, 90, 120)
        tearcol = fg if mono else QColor(120, 190, 255)
        blushcol = QColor(255, 255, 255, 60) if mono else QColor(255, 110, 150, 100)

        def pen(wd=1.0):
            pn = QPen(fg)
            pn.setWidthF(max(1.6, s * 0.026 * wd))
            pn.setCapStyle(Qt.RoundCap)
            pn.setJoinStyle(Qt.RoundJoin)
            return pn

        def arc(x, y, rx, ry, start, span, wd=1.0):
            p.setPen(pen(wd))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(x - rx, y - ry, rx * 2.0, ry * 2.0), start, span)
            p.setBrush(QBrush(fg))

        def eye_open(x, y, rx, ry, look=(0.0, 0.0), pr=0.5):
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(fg))
            p.drawEllipse(QPointF(x, y), rx, ry)
            px, py = x + look[0] * rx * 0.45, y + look[1] * ry * 0.35
            p.setBrush(QBrush(dark))
            p.drawEllipse(QPointF(px, py), rx * pr, ry * pr)
            p.setBrush(QBrush(hlcol))
            p.drawEllipse(QPointF(px - rx * 0.30, py - ry * 0.40), rx * 0.26, ry * 0.26)
            p.drawEllipse(QPointF(px + rx * 0.32, py + ry * 0.30), rx * 0.13, ry * 0.13)
            p.setBrush(QBrush(fg))

        def eye_up(x, y, rx, ry, wd=1.4):
            arc(x, y, rx, ry, 0, 180 * 16, wd)

        def eye_down(x, y, rx, ry, wd=1.4):
            arc(x, y, rx, ry, 180 * 16, 180 * 16, wd)

        def eye_flat(x, y, rx):
            p.setPen(pen(1.4))
            p.drawLine(QPointF(x - rx, y), QPointF(x + rx, y))

        def eye_half(x, y, rx, ry, look=(0.0, 0.0)):
            eye_open(x, y, rx, ry, look)
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(bg))
            p.drawRect(QRectF(x - rx - 2, y - ry - 2, (rx + 2) * 2, ry * 1.0))
            p.setBrush(QBrush(fg))

        def mouth_smile(wd_=0.30, y_off=0.14, wob=0.0):
            arc(cx, cy + s * y_off, w * wd_ / 2.0, w * wd_ * 0.32 + wob, 180 * 16, 180 * 16)

        def mouth_frown(wd_=0.28, y_off=0.20):
            arc(cx, cy + s * y_off, w * wd_ / 2.0, w * wd_ * 0.30, 0, 180 * 16)

        def mouth_open(wd_=0.20, y_off=0.18, hh=0.10, laugh=False):
            rx = w * wd_ / 2.0
            ry = s * hh * (1.0 + (0.35 if laugh else 0.0) * math.sin(t / 2.0))
            p.setPen(pen())
            p.setBrush(QBrush(dark))
            p.drawEllipse(QPointF(cx, cy + s * y_off), rx, ry)
            if laugh:
                p.setPen(Qt.NoPen)
                p.setBrush(QBrush(tonguecol))
                p.drawEllipse(QPointF(cx, cy + s * y_off + ry * 0.45), rx * 0.6, ry * 0.38)
            p.setBrush(QBrush(fg))

        def mouth_cat(y_off=0.16, r_=0.055):
            r = w * r_
            arc(cx - r, cy + s * y_off, r, r * 0.6, 180 * 16, 180 * 16)
            arc(cx + r, cy + s * y_off, r, r * 0.6, 180 * 16, 180 * 16)

        def mouth_zigzag(y_off=0.20):
            p.setPen(pen(1.2))
            mw = w * 0.18
            y0 = cy + s * y_off
            amp = s * 0.028
            path = QPainterPath()
            path.moveTo(cx - mw / 2.0, y0)
            for i in range(1, 5):
                path.lineTo(cx - mw / 2.0 + mw * i / 4.0, y0 + (amp if i % 2 else -amp))
            p.drawPath(path)
            p.setPen(pen())

        def mouth_wave(y_off=0.18):
            p.setPen(pen(1.1))
            mw = w * 0.16
            y0 = cy + s * y_off
            path = QPainterPath()
            path.moveTo(cx - mw / 2.0, y0)
            for i in range(1, 17):
                path.lineTo(cx - mw / 2.0 + mw * i / 16.0, y0 + math.sin(i / 16.0 * math.pi * 2) * s * 0.015)
            p.drawPath(path)
            p.setPen(pen())

        def brows(kind):
            p.setPen(pen(1.2))
            if kind == "angry":
                p.drawLine(QPointF(cx - edx - s * 0.07, ey - s * 0.17), QPointF(cx - edx + s * 0.06, ey - s * 0.09))
                p.drawLine(QPointF(cx + edx - s * 0.06, ey - s * 0.09), QPointF(cx + edx + s * 0.07, ey - s * 0.17))
            else:
                p.drawLine(QPointF(cx - edx - s * 0.06, ey - s * 0.10), QPointF(cx - edx + s * 0.07, ey - s * 0.17))
                p.drawLine(QPointF(cx + edx - s * 0.07, ey - s * 0.17), QPointF(cx + edx + s * 0.06, ey - s * 0.10))
            p.setPen(pen())

        def blush(y_off=0.05):
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(blushcol))
            for dx in (-edx * 1.35, edx * 1.35):
                p.drawEllipse(QPointF(cx + dx, cy + s * y_off), s * 0.075, s * 0.045)
            p.setBrush(QBrush(fg))

        def heart(x, y, r):
            path = QPainterPath()
            path.moveTo(x, y + r)
            path.cubicTo(x - r * 1.5, y - r * 0.3, x - r * 0.5, y - r * 1.4, x, y - r * 0.4)
            path.cubicTo(x + r * 0.5, y - r * 1.4, x + r * 1.5, y - r * 0.3, x, y + r)
            p.drawPath(path)

        def spiral(x, y, rot):
            path = QPainterPath()
            for i in range(60):
                a = math.radians(i * 14 + rot)
                rr = s * 0.0016 * i
                xx, yy = x + rr * math.cos(a), y + rr * math.sin(a)
                if i == 0:
                    path.moveTo(xx, yy)
                else:
                    path.lineTo(xx, yy)
            p.setPen(pen(1.0))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
            p.setBrush(QBrush(fg))

        def tears(rate=3):
            drop = (t * rate) % max(1.0, s * 0.35)
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(tearcol))
            for dx in (-edx, edx):
                p.drawEllipse(QPointF(cx + dx, ey + s * 0.08 + drop), s * 0.022, s * 0.040)
            p.setBrush(QBrush(fg))

        def zzz():
            f = QFont("Consolas", max(8, int(s * 0.13)))
            f.setBold(True)
            p.setFont(f)
            off = (t % 12)
            p.drawText(QPointF(w * 0.66, h * 0.30 - off), "z")
            p.drawText(QPointF(w * 0.78, h * 0.18 - off), "Z")

        if emotion == "Радость":
            wob = math.sin(t / 3.0) * s * 0.01
            eye_up(cx - edx, ey, s * 0.09, s * 0.06, 1.8)
            eye_up(cx + edx, ey, s * 0.09, s * 0.06, 1.8)
            mouth_smile(0.34, 0.12, wob)
            blush()
        elif emotion == "Смех":
            eye_up(cx - edx, ey, s * 0.085, s * 0.05, 1.8)
            eye_up(cx + edx, ey, s * 0.085, s * 0.05, 1.8)
            mouth_open(0.24, 0.16, 0.11, laugh=True)
            blush()
        elif emotion == "Грусть":
            brows("sad")
            eye_open(cx - edx, ey, s * 0.085, s * 0.10, look=(0.0, 0.5))
            eye_open(cx + edx, ey, s * 0.085, s * 0.10, look=(0.0, 0.5))
            mouth_frown(0.26, 0.20)
        elif emotion == "Плач":
            eye_down(cx - edx, ey, s * 0.09, s * 0.05)
            eye_down(cx + edx, ey, s * 0.09, s * 0.05)
            mouth_frown(0.30, 0.20)
            tears(3)
        elif emotion == "Злость":
            brows("angry")
            eye_open(cx - edx, ey, s * 0.085, s * 0.09, look=(0.35, 0.3))
            eye_open(cx + edx, ey, s * 0.085, s * 0.09, look=(-0.35, 0.3))
            mouth_zigzag(0.20)
        elif emotion == "Сон":
            eye_down(cx - edx, ey, s * 0.09, s * 0.045)
            eye_down(cx + edx, ey, s * 0.09, s * 0.045)
            mouth_cat(0.18)
            zzz()
        elif emotion == "Удивление":
            eye_open(cx - edx, ey, s * 0.105, s * 0.125, pr=0.22)
            eye_open(cx + edx, ey, s * 0.105, s * 0.125, pr=0.22)
            p.setPen(pen())
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(cx, cy + s * 0.22), w * 0.045, s * 0.06)
            p.setBrush(QBrush(fg))
        elif emotion == "Влюблённость":
            r = s * 0.10 * (1.0 + 0.12 * math.sin(t / 2.5))
            heart(cx - edx, ey, r)
            heart(cx + edx, ey, r)
            mouth_smile(0.26, 0.14)
            blush()
        elif emotion == "Подмигивание":
            eye_flat(cx - edx, ey, s * 0.09)
            eye_open(cx + edx, ey, s * 0.09, s * 0.11, look=(0.3, 0.0))
            mouth_smile(0.24, 0.14)
        elif emotion == "Смущение":
            eye_open(cx - edx, ey, s * 0.085, s * 0.10, look=(-0.5, 0.3))
            eye_open(cx + edx, ey, s * 0.085, s * 0.10, look=(-0.5, 0.3))
            blush(0.02)
            mouth_wave(0.18)
        elif emotion == "Скука":
            eye_half(cx - edx, ey, s * 0.085, s * 0.10, look=(0.2, -0.2))
            eye_half(cx + edx, ey, s * 0.085, s * 0.10, look=(0.2, -0.2))
            p.setPen(pen())
            p.drawLine(QPointF(cx - w * 0.10, cy + s * 0.20), QPointF(cx + w * 0.10, cy + s * 0.20))
        elif emotion == "Головокружение":
            rot = t * 12
            spiral(cx - edx, ey, rot)
            spiral(cx + edx, ey, rot)
            mouth_wave(0.18)
        elif emotion == "Пение":
            eye_up(cx - edx, ey, s * 0.085, s * 0.055, 1.8)
            eye_up(cx + edx, ey, s * 0.085, s * 0.055, 1.8)
            mh = s * 0.10 * (1.0 + 0.4 * math.sin(t / 2.0))
            p.setPen(pen())
            p.setBrush(QBrush(dark))
            p.drawEllipse(QPointF(cx, cy + s * 0.20), s * 0.075, mh)
            p.setBrush(QBrush(fg))
            f = QFont("Consolas", max(9, int(s * 0.13)))
            p.setFont(f)
            bob = math.sin(t / 2.5) * s * 0.03
            p.drawText(QPointF(w * 0.78, h * 0.28 + bob), "·")
        else:
            look = (math.sin(t / 6.0) * 0.4, math.cos(t / 9.0) * 0.15)
            if blink:
                eye_flat(cx - edx, ey, s * 0.09)
                eye_flat(cx + edx, ey, s * 0.09)
            else:
                eye_open(cx - edx, ey, s * 0.085, s * 0.11, look=look)
                eye_open(cx + edx, ey, s * 0.085, s * 0.11, look=look)
            mouth_cat(0.16)
        p.end()
        return pm

    def apply_kind_modules(self):
        kind = self.custom_choice.get("kind", "")
        allowed = KIND_MODULES.get(kind, [])
        feats = KIND_FEATURES.get(kind, [])
        tree = getattr(self, "custom_tree", None)
        if not tree:
            return
        for i in range(tree.topLevelItemCount()):
            top = tree.topLevelItem(i)
            name = top.text(0)
            if name in ("Модули", "Функции"):
                src = allowed if name == "Модули" else feats
                while top.childCount():
                    top.takeChild(0)
                for lb in src:
                    c = QTreeWidgetItem([lb])
                    c.setCheckState(0, Qt.Unchecked)
                    top.addChild(c)
                top.setHidden(not src)
            elif name == "Эмоции":
                has_emo = kind == "Компаньон (базовая)"
                top.setHidden(not has_emo)
                if not has_emo:
                    for j in range(top.childCount()):
                        top.child(j).setCheckState(0, Qt.Unchecked)
        self.custom_modules_on = {m for m in self.custom_modules_on if m in allowed}
        self.custom_features = {f for f in self.custom_features if f in feats}
        self.update_preview()

    def draw_screen_preview(self, w, h, mono, emotion):
        scr = self.custom_choice.get("screen", "")
        is_round = "круглый" in scr
        scale = max(1.0, min(560.0 / w, 420.0 / h))
        face = self.draw_face_pixmap(int(w * scale), int(h * scale), mono, emotion)
        pad = 16
        bw, bh = face.width() + pad * 2, face.height() + pad * 2
        pm = QPixmap(bw, bh)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        bezel, edge = QColor("#26262e"), QColor("#4a4a55")
        if is_round:
            d = min(bw, bh)
            p.setPen(QPen(edge, 3)); p.setBrush(QBrush(bezel))
            p.drawEllipse(QRectF((bw - d) / 2, (bh - d) / 2, d, d))
            inner = d - pad * 1.4
            irect = QRectF((bw - inner) / 2, (bh - inner) / 2, inner, inner)
            p.save()
            path = QPainterPath()
            path.addEllipse(irect)
            p.setClipPath(path)
            p.drawPixmap(int((bw - face.width()) / 2), int((bh - face.height()) / 2), face)
            p.restore()
            p.setPen(QPen(edge, 2)); p.setBrush(Qt.NoBrush)
            p.drawEllipse(irect)
        else:
            p.setPen(QPen(edge, 3)); p.setBrush(QBrush(bezel))
            p.drawRoundedRect(QRectF(3, 3, bw - 6, bh - 6), 12, 12)
            p.setBrush(QBrush(QColor("#050508")))
            p.drawRoundedRect(QRectF(pad / 2, pad / 2, face.width() + 4, face.height() + 4), 4, 4)
            p.drawPixmap(int(pad / 2 + 2), int(pad / 2 + 2), face)
            p.setPen(QPen(Qt.NoPen)); p.setBrush(QBrush(QColor("#2ecc71")))
            p.drawEllipse(QPointF(bw - pad * 0.8, bh - pad * 0.8), 3.2, 3.2)
        p.end()
        return pm

    def draw_kind_screen_preview(self, w, h, mono, kind):
        scr = self.custom_choice.get("screen", "")
        is_round = "круглый" in scr
        scale = max(1.0, min(560.0 / w, 420.0 / h))
        tw, th = int(w * scale), int(h * scale)
        s = min(tw, th)
        pm = QPixmap(tw, th)
        pm.fill(QColor("#000000") if mono else QColor("#101020"))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        green = QColor("#ffffff") if mono else QColor("#3dff5e")
        if kind == "Медиостанция":
            self._draw_weather_screen(p, tw, th, s, green)
        elif kind == "Брюс":
            self._draw_bruce_menu(p, tw, th, s, green)
        p.end()
        pad = 16
        bw, bh = tw + pad * 2, th + pad * 2
        frame = QPixmap(bw, bh)
        frame.fill(Qt.transparent)
        fp = QPainter(frame)
        fp.setRenderHint(QPainter.Antialiasing)
        bezel, edge = QColor("#26262e"), QColor("#4a4a55")
        if kind == "Брюс":
            edge = QColor("#ff5fa2")
        if is_round:
            d = min(bw, bh)
            fp.setPen(QPen(edge, 3))
            fp.setBrush(QBrush(bezel))
            fp.drawEllipse(QRectF((bw - d) / 2, (bh - d) / 2, d, d))
            inner = d - pad * 1.4
            irect = QRectF((bw - inner) / 2, (bh - inner) / 2, inner, inner)
            fp.save()
            path = QPainterPath()
            path.addEllipse(irect)
            fp.setClipPath(path)
            fp.drawPixmap(int((bw - tw) / 2), int((bh - th) / 2), pm)
            fp.restore()
            fp.setPen(QPen(edge, 2))
            fp.setBrush(Qt.NoBrush)
            fp.drawEllipse(irect)
        else:
            fp.setPen(QPen(edge, 3))
            fp.setBrush(QBrush(bezel))
            fp.drawRoundedRect(QRectF(3, 3, bw - 6, bh - 6), 12, 12)
            fp.setBrush(QBrush(QColor("#050508")))
            fp.drawRoundedRect(QRectF(pad / 2, pad / 2, tw + 4, th + 4), 4, 4)
            fp.drawPixmap(int(pad / 2 + 2), int(pad / 2 + 2), pm)
            fp.setPen(QPen(Qt.NoPen))
            fp.setBrush(QBrush(QColor("#ff5fa2") if kind == "Брюс" else QColor("#2ecc71")))
            fp.drawEllipse(QPointF(bw - pad * 0.8, bh - pad * 0.8), 3.2, 3.2)
        fp.end()
        return frame

    def _draw_weather_screen(self, p, tw, th, s, green):
        t = getattr(self, "preview_tick", 0)
        scx, scy = tw * 0.20, th * 0.26
        sr = s * 0.10
        p.setPen(QPen(QColor("#ffd54a"), max(2.0, s / 40)))
        p.setBrush(QBrush(QColor("#ffd54a")))
        p.drawEllipse(QPointF(scx, scy), sr, sr)
        p.setBrush(Qt.NoBrush)
        rot = (t * 3) % 45
        for k in range(8):
            a = math.radians(rot + k * 45)
            x1, y1 = scx + sr * 1.5 * math.cos(a), scy + sr * 1.5 * math.sin(a)
            x2, y2 = scx + sr * 2.0 * math.cos(a), scy + sr * 2.0 * math.sin(a)
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        cloud_y = th * 0.78 + math.sin(t / 5.0) * s * 0.012
        p.setPen(QPen(QColor("#cfd8dc"), max(2.0, s / 45)))
        for dx, dy, r in ((-0.7, 0.0, 0.09), (0.0, -0.06, 0.13), (0.7, 0.0, 0.09)):
            p.drawEllipse(QPointF(tw * 0.68 + tw * 0.09 * dx, cloud_y + th * 0.09 * dy), s * r, s * r * 0.75)
        f_big = QFont("Consolas", max(10, int(s * 0.20)))
        f_big.setBold(True)
        p.setFont(f_big)
        p.setPen(QPen(green))
        p.drawText(QRectF(tw * 0.38, th * 0.06, tw * 0.60, th * 0.34), Qt.AlignCenter, "+23°")
        f_med = QFont("Consolas", max(8, int(s * 0.09)))
        f_med.setBold(True)
        p.setFont(f_med)
        p.drawText(QRectF(0, th * 0.46, tw, th * 0.12), Qt.AlignCenter, "Новосибирск")
        p.drawText(QRectF(0, th * 0.60, tw, th * 0.10), Qt.AlignCenter, "Ясно · ветер 3 м/с")
        p.drawText(QRectF(0, th * 0.72, tw, th * 0.10), Qt.AlignCenter, "днём +25 · ночью +14")

    def _draw_bruce_menu(self, p, tw, th, s, green):
        t = getattr(self, "preview_tick", 0)
        f_t = QFont("Consolas", max(9, int(s * 0.13)))
        f_t.setBold(True)
        p.setFont(f_t)
        p.setPen(QPen(QColor("#ff5fa2")))
        p.drawText(QRectF(0, 0, tw, th * 0.18), Qt.AlignCenter, "B R U C E")
        on = self.custom_modules_on
        items = [
            ("Радио 2.4G", "NRF24L01" in on or "CC1101" in on),
            ("NFC / RFID", "PN532 (NFC)" in on),
            ("Инфракрасный", "ИК (IR)" in on),
            ("Wi-Fi", "Wi-Fi" in on),
            ("Bluetooth", "Bluetooth" in on),
        ]
        f_m = QFont("Consolas", max(8, int(s * 0.09)))
        f_m.setBold(True)
        p.setFont(f_m)
        sel = (t // 4) % len(items)
        y = th * 0.28
        for i, (label, active) in enumerate(items):
            color = QColor("#ff5fa2") if i == sel else green
            p.setPen(QPen(color))
            p.drawText(QPointF(tw * 0.08, y), ("√ " if active else "· ") + label)
            y += th * 0.14

    def draw_screen_preview(self, w, h, mono, emotion):
        scr = self.custom_choice.get("screen", "")
        is_round = "круглый" in scr
        scale = max(1.0, min(560.0 / w, 420.0 / h))
        face = self.draw_face_pixmap(int(w * scale), int(h * scale), mono, emotion, self.preview_tick)
        return self._bezel_wrap(face, is_round, False)

    def draw_kind_screen_preview(self, w, h, mono, kind):
        scale = max(1.0, min(560.0 / w, 420.0 / h))
        tw, th = int(w * scale), int(h * scale)
        pm = QPixmap(tw, th)
        pm.fill(QColor("#000000") if mono else QColor("#0b0b12"))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        fg = QColor("#ffffff") if mono else QColor("#3dff5e")
        pink = QColor("#ff2d78")
        t = getattr(self, "preview_tick", 0)
        if kind == "Брюс":
            p.setFont(QFont("Consolas", max(12, th // 9), QFont.Bold))
            p.drawText(QPointF(tw * 0.08, th * 0.16), "BRUCE")
            p.setFont(QFont("Consolas", max(8, th // 18)))
            y = th * 0.28
            for name in KIND_MODULES.get("Брюс", []):
                sel = name in self.custom_modules_on
                if sel:
                    p.fillRect(QRectF(tw * 0.04, y - th * 0.055, tw * 0.92, th * 0.09), QColor(255, 45, 120, 70))
                p.setPen(QPen(pink if sel else fg))
                p.drawText(QPointF(tw * 0.08, y), ("[x] " if sel else "[ ] ") + name)
                y += th * 0.09
                if y > th * 0.96: break
        else:
            cover = QRectF(tw * 0.06, th * 0.12, tw * 0.30, tw * 0.30)
            p.setPen(QPen(fg, 2)); p.setBrush(QBrush(QColor("#14141c")))
            p.drawRoundedRect(cover, 8, 8)
            p.setFont(QFont("Arial", max(16, th // 8))); p.setPen(QPen(fg))
            p.drawText(QPointF(tw * 0.15, th * 0.36), "N")
            p.setFont(QFont("Arial", max(11, th // 12), QFont.Bold))
            p.drawText(QPointF(tw * 0.42, th * 0.22), "Трек 1")
            p.setFont(QFont("Arial", max(9, th // 16)))
            p.drawText(QPointF(tw * 0.42, th * 0.34), "Wynonaha FM")
            bar = QRectF(tw * 0.06, th * 0.56, tw * 0.88, th * 0.07)
            p.setBrush(QBrush(QColor("#222222"))); p.setPen(QPen(QColor("#3a3a46"), 1))
            p.drawRoundedRect(bar, 4, 4)
            frac = (t % 60) / 60.0
            p.setBrush(QBrush(fg)); p.setPen(QPen(Qt.NoPen))
            p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * frac, bar.height()), 4, 4)
            total = 245; cur = int(total * frac)
            p.setFont(QFont("Consolas", max(8, th // 18))); p.setPen(QPen(fg))
            p.drawText(QPointF(tw * 0.06, th * 0.72), f"{cur//60:02d}:{cur%60:02d} / {total//60:02d}:{total%60:02d}")
            for i in range(5):
                bh2 = int(((math.sin(t * 0.7 + i) + 1) / 2) * th * 0.14) + 3
                p.fillRect(QRectF(tw * 0.10 + i * tw * 0.17, th * 0.95 - bh2, tw * 0.10, bh2), fg)
        p.end()
        is_round = "круглый" in self.custom_choice.get("screen", "")
        return self._bezel_wrap(pm, is_round, kind == "Брюс")

    def build_custom_summary(self, cfg):
        chip = cfg.get("chip", "")
        key = "ESP32-C3" if "C3" in chip else "ESP32-S3"
        P = MODULE_PINS[key]
        scr = cfg.get("screen", "Без экрана")
        spec = CUSTOM_SCREENS.get(scr)
        mono = bool(spec and spec[2])
        lines = [f"Тип прошивки: {cfg.get('kind', '')}"]
        lines.append(f"Плата: {chip} | Flash: {cfg.get('flash', '')} | PSRAM: {cfg.get('psram', '')}")
        if scr and scr != "Без экрана":
            lines.append("Экран: " + scr)
            lines.append("   пины: " + (P["Экран (I2C OLED)"] if mono else P["Экран (SPI)"]))
        else:
            lines.append("Экран: нет")
        if cfg.get("emotion"):
            lines.append("Эмоция: " + cfg["emotion"])
        feats = cfg.get("features", [])
        lines.append("Функции: " + (", ".join(feats) if feats else "нет"))
        mods = cfg.get("modules", [])
        lines.append("Модули и подключение:")
        used, conflicts = {}, []
        for m in mods:
            pins = P.get(m, "пины задаются в прошивке")
            lines.append(f"   {m} → {pins}")
            if "общ" in pins:
                continue
            for g in re.findall(r"=(\d+)", pins):
                if g in used and used[g] != m:
                    conflicts.append(f"GPIO{g}: {used[g]} и {m}")
                used.setdefault(g, m)
        if conflicts:
            lines.append("! КОНФЛИКТЫ ПИНОВ (убери один из модулей):")
            lines.extend("   " + c for c in conflicts)
        if key == "ESP32-C3" and len(mods) > 3:
            lines.append("! На C3 около 11 свободных GPIO — 4+ модуля не поместятся без расширителя")
        lines.append("")
        lines.append("Собрать эту конфигурацию?")
        return "\n".join(lines)

    def draw_module_icon(self, name):
        W, H = 300, 210
        pm = QPixmap(W, H)
        pm.fill(QColor("#15151d"))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#3a3a46"), 2, Qt.DashLine))
        p.drawRoundedRect(QRectF(8, 8, W - 16, H - 16), 12, 12)
        p.setBrush(Qt.NoBrush)
        cx, cy = W / 2, H / 2
        def line(x1, y1, x2, y2, color, w=4):
            pen = QPen(QColor(color), w); pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen); p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        def arc(cx_, cy_, rr, a0, a1, color, w=4):
            pen = QPen(QColor(color), w); pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.drawArc(QRectF(cx_ - rr, cy_ - rr, 2 * rr, 2 * rr), a0 * 16, (a1 - a0) * 16)
        if name == "Wi-Fi":
            for rr in (18, 34, 50):
                arc(cx, cy + 26, rr, 45, 135, "#3b82f6")
            p.setPen(QPen(Qt.NoPen)); p.setBrush(QBrush(QColor("#3b82f6")))
            p.drawEllipse(QPointF(cx, cy + 26), 6, 6)
        elif name == "Bluetooth":
            line(cx, cy - 42, cx, cy + 42, "#3b82f6", 5)
            for sgn in (-1, 1):
                line(cx, cy + sgn * 42, cx + 24, cy + sgn * 20, "#3b82f6", 5)
                line(cx + 24, cy + sgn * 20, cx, cy, "#3b82f6", 5)
        elif name == "Динамик":
            p.setPen(QPen(Qt.NoPen)); p.setBrush(QBrush(QColor("#f59e0b")))
            p.drawRoundedRect(QRectF(cx - 40, cy - 15, 16, 30), 3, 3)
            p.drawPolygon(QPolygonF([QPointF(cx - 24, cy - 15), QPointF(cx + 4, cy - 38),
                                     QPointF(cx + 4, cy + 38), QPointF(cx - 24, cy + 15)]))
            arc(cx + 12, cy, 20, -50, 50, "#f59e0b")
            arc(cx + 12, cy, 36, -50, 50, "#f59e0b")
        elif name == "LED":
            p.setBrush(QBrush(QColor("#22c55e"))); p.setPen(QPen(QColor("#166534"), 2))
            p.drawEllipse(QRectF(cx - 22, cy - 34, 44, 48))
            line(cx - 10, cy + 14, cx - 10, cy + 44, "#cbd5e1", 3)
            line(cx + 10, cy + 14, cx + 10, cy + 44, "#cbd5e1", 3)
            for a in range(0, 360, 45):
                x1 = cx + 34 * __import__("math").cos(__import__("math").radians(a))
                y1 = cy - 12 + 34 * __import__("math").sin(__import__("math").radians(a))
                x2 = cx + 46 * __import__("math").cos(__import__("math").radians(a))
                y2 = cy - 12 + 46 * __import__("math").sin(__import__("math").radians(a))
                line(x1, y1, x2, y2, "#22c55e", 2)
        elif name == "Кнопки":
            for dx in (-38, 8):
                p.setBrush(QBrush(QColor("#e5e7eb"))); p.setPen(QPen(QColor("#6b7280"), 2))
                p.drawRoundedRect(QRectF(cx + dx, cy - 18, 30, 36), 8, 8)
                p.setPen(QPen(QColor("#9ca3af"), 2))
                p.drawLine(QPointF(cx + dx + 6, cy - 2), QPointF(cx + dx + 24, cy - 2))
        elif name == "Датчики":
            p.setBrush(QBrush(QColor("#ef4444"))); p.setPen(QPen(QColor("#7f1d1d"), 2))
            p.drawEllipse(QPointF(cx - 30, cy + 22), 14, 14)
            p.drawRoundedRect(QRectF(cx - 34, cy - 34, 8, 46), 4, 4)
            p.setBrush(QBrush(QColor("#facc15"))); p.setPen(QPen(Qt.NoPen))
            p.drawEllipse(QPointF(cx + 30, cy - 10), 14, 14)
            for a in range(0, 360, 45):
                x1 = cx + 30 + 20 * __import__("math").cos(__import__("math").radians(a))
                y1 = cy - 10 + 20 * __import__("math").sin(__import__("math").radians(a))
                x2 = cx + 30 + 28 * __import__("math").cos(__import__("math").radians(a))
                y2 = cy - 10 + 28 * __import__("math").sin(__import__("math").radians(a))
                line(x1, y1, x2, y2, "#facc15", 2)
        elif name == "NRF24L01":
            p.setBrush(QBrush(QColor("#065f46"))); p.setPen(QPen(QColor("#34d399"), 2))
            p.drawRoundedRect(QRectF(cx - 62, cy - 30, 124, 64), 6, 6)
            p.setBrush(QBrush(QColor("#111"))); p.setPen(QPen(QColor("#22d3ee"), 1))
            p.drawRoundedRect(QRectF(cx - 26, cy - 10, 52, 22), 3, 3)
            p.setFont(QFont("Arial", 7)); p.drawText(QRectF(cx - 26, cy - 10, 52, 22), Qt.AlignCenter, "NRF24L01")
            for i in range(7):
                p.setBrush(QBrush(QColor("#facc15"))); p.setPen(QPen(Qt.NoPen))
                p.drawRect(int(cx - 56 + i * 17), int(cy + 34), 8, 10)
            line(cx + 58, cy - 30, cx + 58, cy - 52, "#e2e8f0", 3)
        elif name == "PN532 (NFC)":
            p.setBrush(QBrush(QColor("#1d4ed8"))); p.setPen(QPen(QColor("#60a5fa"), 2))
            p.drawRoundedRect(QRectF(cx - 62, cy - 26, 100, 56), 6, 6)
            p.setBrush(QBrush(QColor("#111"))); p.setPen(QPen(QColor("#a5b4fc"), 1))
            p.drawRoundedRect(QRectF(cx - 40, cy - 8, 44, 20), 3, 3)
            p.setFont(QFont("Arial", 7)); p.drawText(QRectF(cx - 40, cy - 8, 44, 20), Qt.AlignCenter, "PN532")
            for rr in (14, 28, 42):
                arc(cx + 58, cy, rr, -50, 50, "#22d3ee", 3)
        elif name == "CC1101":
            p.setBrush(QBrush(QColor("#7f1d1d"))); p.setPen(QPen(QColor("#f87171"), 2))
            p.drawRoundedRect(QRectF(cx - 58, cy - 22, 96, 52), 6, 6)
            p.setBrush(QBrush(QColor("#111"))); p.setPen(QPen(QColor("#fca5a5"), 1))
            p.drawRoundedRect(QRectF(cx - 40, cy - 8, 44, 20), 3, 3)
            p.setFont(QFont("Arial", 7)); p.drawText(QRectF(cx - 40, cy - 8, 44, 20), Qt.AlignCenter, "CC1101")
            line(cx + 52, cy, cx + 52, cy - 44, "#e2e8f0", 3)
            p.setPen(QPen(Qt.NoPen)); p.setBrush(QBrush(QColor("#e2e8f0")))
            p.drawEllipse(QPointF(cx + 52, cy - 50), 5, 5)
        elif name == "ИК (IR)":
            p.setBrush(QBrush(QColor("#1e3a8a"))); p.setPen(QPen(QColor("#60a5fa"), 2))
            p.drawEllipse(QRectF(cx - 56, cy - 18, 34, 36))
            p.setBrush(QBrush(QColor("#111"))); p.drawEllipse(QPointF(cx - 44, cy), 6, 6)
            for rr in (16, 30, 44):
                arc(cx - 18, cy, rr, -45, 45, "#fca5a5", 3)
        else:
            p.setPen(QPen(QColor("#9aa0b0")))
            p.setFont(QFont("Arial", 12))
            p.drawText(QRectF(0, 0, W, H - 30), Qt.AlignCenter, name)
        p.setPen(QPen(QColor("#9aa0b0")))
        p.setFont(QFont("Arial", 11))
        p.drawText(QRectF(0, H - 34, W, 26), Qt.AlignCenter, name)
        p.end()
        return pm

    def _bezel_wrap(self, pm, is_round, pink=False):
        pad = 16
        bw, bh = pm.width() + pad * 2, pm.height() + pad * 2
        out = QPixmap(bw, bh)
        out.fill(Qt.transparent)
        p = QPainter(out)
        p.setRenderHint(QPainter.Antialiasing)
        edge = QColor("#ff2d78") if pink else QColor("#4a4a55")
        bezel = QColor("#2a1a24") if pink else QColor("#26262e")
        led = QColor("#ff2d78") if pink else QColor("#2ecc71")
        if is_round:
            d = min(bw, bh)
            p.setPen(QPen(edge, 3)); p.setBrush(QBrush(bezel))
            p.drawEllipse(QRectF((bw - d) / 2, (bh - d) / 2, d, d))
            inner = d - pad * 1.4
            irect = QRectF((bw - inner) / 2, (bh - inner) / 2, inner, inner)
            p.save()
            path = QPainterPath(); path.addEllipse(irect)
            p.setClipPath(path)
            p.drawPixmap(int((bw - pm.width()) / 2), int((bh - pm.height()) / 2), pm)
            p.restore()
            p.setPen(QPen(edge, 2)); p.setBrush(Qt.NoBrush); p.drawEllipse(irect)
            p.setPen(QPen(Qt.NoPen)); p.setBrush(QBrush(led))
            p.drawEllipse(QPointF(bw / 2, bh - 7), 3.2, 3.2)
        else:
            p.setPen(QPen(edge, 3)); p.setBrush(QBrush(bezel))
            p.drawRoundedRect(QRectF(3, 3, bw - 6, bh - 6), 12, 12)
            p.setBrush(QBrush(QColor("#050508")))
            p.drawRoundedRect(QRectF(pad / 2, pad / 2, pm.width() + 4, pm.height() + 4), 4, 4)
            p.drawPixmap(int(pad / 2 + 2), int(pad / 2 + 2), pm)
            p.setPen(QPen(Qt.NoPen)); p.setBrush(QBrush(led))
            p.drawEllipse(QPointF(bw - pad * 0.8, bh - pad * 0.8), 3.2, 3.2)
        p.end()
        return out

    def preview_animate(self):
        if getattr(self, "preview_movie", None) is not None:
            return
        self.preview_tick = getattr(self, "preview_tick", 0) + 1
        cidx = getattr(self, "custom_tab_index", -1)
        if cidx != -1 and self.tabs.currentIndex() == cidx:
            self.update_preview()

    def draw_module_on_screen(self, name, w, h, mono, kind):
        scale = max(1.0, min(560.0 / w, 420.0 / h))
        tw, th = int(w * scale), int(h * scale)
        pm = QPixmap(tw, th)
        pm.fill(QColor("#000000") if mono else QColor("#0b0b12"))
        icon = self.draw_module_icon(name).scaled(tw, th, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        p = QPainter(pm)
        p.drawPixmap((tw - icon.width()) // 2, (th - icon.height()) // 2, icon)
        p.end()
        return self._bezel_wrap(pm, "круглый" in self.custom_choice.get("screen", ""), kind == "Брюс")

    def draw_feature_on_screen(self, name, w, h, mono, kind):
        scale = max(1.0, min(560.0 / w, 420.0 / h))
        tw, th = int(w * scale), int(h * scale)
        pm = QPixmap(tw, th)
        pm.fill(QColor("#000000") if mono else QColor("#0b0b12"))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        fg = QColor("#ffffff") if mono else QColor("#3dff5e")
        t = self.preview_tick
        math = __import__("math")
        is_round = "круглый" in self.custom_choice.get("screen", "")
        if name == "Часы и погода":
            p.setFont(QFont("Consolas", max(12, th // 8), QFont.Bold))
            p.setPen(QPen(fg))
            p.drawText(QPointF(tw * 0.08, th * 0.35), time.strftime("%H:%M"))
            p.setFont(QFont("Consolas", max(8, th // 18)))
            p.drawText(QPointF(tw * 0.08, th * 0.5), time.strftime("%d.%m.%Y"))
            sun = QPointF(tw * 0.78, th * 0.22)
            p.setBrush(QBrush(QColor("#facc15"))); p.setPen(QPen(Qt.NoPen))
            p.drawEllipse(sun, tw * 0.05, tw * 0.05)
            p.setPen(QPen(QColor("#facc15"), 2))
            for a in range(0, 360, 45):
                r1, r2 = tw * 0.07, tw * 0.10
                p.drawLine(QPointF(sun.x() + r1 * math.cos(math.radians(a)), sun.y() + r1 * math.sin(math.radians(a))),
                           QPointF(sun.x() + r2 * math.cos(math.radians(a)), sun.y() + r2 * math.sin(math.radians(a))))
            p.setPen(QPen(fg)); p.drawText(QPointF(tw * 0.08, th * 0.68), "+21°C")
            b = QRectF(tw * 0.7, th * 0.8, tw * 0.2, th * 0.09)
            p.setPen(QPen(fg, 1)); p.setBrush(Qt.NoBrush); p.drawRect(b)
            p.setPen(QPen(Qt.NoPen)); p.setBrush(QBrush(QColor("#22c55e")))
            p.fillRect(QRectF(b.left() + 2, b.top() + 2, (b.width() - 4) * 0.87, b.height() - 4), QColor("#22c55e"))
        elif name == "Уведомления (Chronos)":
            p.setFont(QFont("Arial", max(11, th // 12), QFont.Bold))
            p.setPen(QPen(fg))
            p.drawText(QPointF(tw * 0.08, th * 0.2), "Звонок: Мама")
            p.setFont(QFont("Arial", max(9, th // 18)))
            p.drawText(QPointF(tw * 0.08, th * 0.34), "SMS: Ты где?")
            bx = tw * 0.2
            p.setBrush(QBrush(QColor("#22c55e"))); p.setPen(QPen(Qt.NoPen))
            p.drawEllipse(QPointF(bx, th * 0.75), tw * 0.09, tw * 0.09)
            p.setBrush(QBrush(QColor("#ef4444")))
            p.drawEllipse(QPointF(bx + tw * 0.34, th * 0.75), tw * 0.09, tw * 0.09)
            bell = QPointF(tw * 0.82, th * 0.55)
            p.setBrush(QBrush(fg))
            p.drawRoundedRect(QRectF(bell.x() - tw * 0.04, bell.y() - tw * 0.04, tw * 0.08, tw * 0.08), 4, 4)
            if (t % 10) < 5:
                p.setPen(QPen(fg, 2)); p.setBrush(Qt.NoBrush)
                p.drawArc(QRectF(bell.x() - tw * 0.08, bell.y() - tw * 0.08, tw * 0.16, tw * 0.16), 30 * 16, 120 * 16)
                p.drawArc(QRectF(bell.x() - tw * 0.12, bell.y() - tw * 0.12, tw * 0.24, tw * 0.24), 30 * 16, 120 * 16)
        elif name == "Навигация (Google Maps)":
            p.setFont(QFont("Arial", max(12, th // 9), QFont.Bold))
            p.setPen(QPen(fg))
            p.drawText(QPointF(tw * 0.08, th * 0.3), "300 м")
            p.setFont(QFont("Arial", max(9, th // 16)))
            p.drawText(QPointF(tw * 0.08, th * 0.42), "ул. Ленина")
            arrow = QPolygonF([QPointF(tw * 0.5, th * 0.12), QPointF(tw * 0.68, th * 0.52),
                               QPointF(tw * 0.56, th * 0.48), QPointF(tw * 0.56, th * 0.85),
                               QPointF(tw * 0.44, th * 0.85), QPointF(tw * 0.44, th * 0.48),
                               QPointF(tw * 0.32, th * 0.52)])
            p.setBrush(QBrush(QColor("#22c55e"))); p.setPen(QPen(Qt.NoPen))
            p.drawPolygon(arrow)
        elif name == "Музыка + GIF":
            p.setFont(QFont("Arial", max(18, th // 6)))
            p.setPen(QPen(fg))
            bounce = math.sin(t * 0.5) * th * 0.03
            p.drawText(QPointF(tw * 0.12, th * 0.5 + bounce), "N")
            bar = QRectF(tw * 0.34, th * 0.42, tw * 0.55, th * 0.07)
            p.setPen(QPen(QColor("#3a3a46"), 1)); p.setBrush(QBrush(QColor("#222222"))); p.drawRoundedRect(bar, 3, 3)
            p.setBrush(QBrush(fg)); p.setPen(QPen(Qt.NoPen))
            p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * ((t % 40) / 40.0), bar.height()), 3, 3)
            for i in range(5):
                b2 = int(((math.sin(t * 0.8 + i) + 1) / 2) * th * 0.12) + 3
                p.fillRect(QRectF(tw * 0.36 + i * tw * 0.09, th * 0.85 - b2, tw * 0.05, b2), fg)
        elif name == "Сенсор касаний":
            center = QPointF(tw * 0.5, th * 0.5)
            for k in range(3):
                ph = ((t + k * 4) % 12) / 12.0
                r = tw * 0.06 + ph * tw * 0.25
                c = QColor(fg); c.setAlpha(255 - int(200 * ph))
                p.setPen(QPen(c, 2)); p.setBrush(Qt.NoBrush)
                p.drawEllipse(center, r, r)
        elif name == "Звуки (buzzer)":
            p.setPen(QPen(Qt.NoPen)); p.setBrush(QBrush(fg))
            p.drawRoundedRect(QRectF(tw * 0.28, th * 0.42, tw * 0.06, th * 0.16), 2, 2)
            p.drawPolygon(QPolygonF([QPointF(tw * 0.34, th * 0.42), QPointF(tw * 0.46, th * 0.3),
                                     QPointF(tw * 0.46, th * 0.7), QPointF(tw * 0.34, th * 0.58)]))
            amp = 1.0 + 0.4 * math.sin(t * 0.6)
            p.setPen(QPen(fg, 2)); p.setBrush(Qt.NoBrush)
            for k, rr in enumerate((tw * 0.06, tw * 0.12)):
                p.drawArc(QRectF(tw * 0.48 + k * tw * 0.02, th * 0.5 - rr * amp, rr * 2 * amp, rr * 2 * amp), -50 * 16, 100 * 16)
        elif name == "Интро при загрузке":
            cx, cy = tw / 2, th / 2
            ang = t * 12
            pts = []
            R = tw * 0.3
            for k in range(10):
                rr = R if k % 2 == 0 else R * 0.45
                aa = math.radians(ang + k * 36 - 90)
                pts.append(QPointF(cx + rr * math.cos(aa), cy + rr * math.sin(aa)))
            p.setBrush(QBrush(QColor("#facc15"))); p.setPen(QPen(Qt.NoPen))
            p.drawPolygon(QPolygonF(pts))
            p.setPen(QPen(fg)); p.setFont(QFont("Arial", max(8, th // 20)))
            p.drawText(QPointF(tw * 0.2, th * 0.92), "Wynonaha booting...")
        elif name == "Панель управления (веб)":
            c = QPointF(tw * 0.32, th * 0.45)
            p.setBrush(Qt.NoBrush); p.setPen(QPen(fg, 2))
            p.drawEllipse(c, tw * 0.16, tw * 0.16)
            p.drawEllipse(c, tw * 0.16, tw * 0.07)
            p.drawLine(QPointF(c.x() - tw * 0.16, c.y()), QPointF(c.x() + tw * 0.16, c.y()))
            p.setFont(QFont("Consolas", max(8, th // 16)))
            p.drawText(QPointF(tw * 0.56, th * 0.4), "http://")
            p.drawText(QPointF(tw * 0.56, th * 0.52), "DasaiMochi")
            p.drawText(QPointF(tw * 0.56, th * 0.64), "-Setup")
            for i in range(24):
                if (i * 7 + t) % 3 == 0:
                    p.fillRect(QRectF(tw * 0.08 + (i % 8) * tw * 0.03, th * 0.78 + (i // 8) * th * 0.05, tw * 0.02, th * 0.035), fg)
        else:
            for i in range(4):
                x = tw * 0.08 + i * tw * 0.22
                fr = QRectF(x, th * 0.2, tw * 0.18, th * 0.3)
                p.setPen(QPen(QColor("#3a3a46"), 2)); p.setBrush(QBrush(QColor("#14141c")))
                p.drawRoundedRect(fr, 4, 4)
                act = (t + i * 2) % 8
                ey2 = fr.top() + fr.height() * (0.4 if act < 6 else 0.55)
                p.setBrush(QBrush(fg)); p.setPen(QPen(Qt.NoPen))
                p.drawEllipse(QPointF(fr.left() + fr.width() * 0.3, ey2), fr.width() * 0.08, fr.width() * 0.08)
                p.drawEllipse(QPointF(fr.left() + fr.width() * 0.7, ey2), fr.width() * 0.08, fr.width() * 0.08)
            p.setFont(QFont("Arial", max(8, th // 18)))
            p.setPen(QPen(fg)); p.drawText(QPointF(tw * 0.08, th * 0.7), "GIF: 80+ анимаций")
        p.end()
        return self._bezel_wrap(pm, is_round, kind == "Брюс")

    def build_custom_firmware(self):
        cfg = dict(self.custom_choice)
        if getattr(self, "custom_emotions", None):
            cfg["emotions"] = sorted(self.custom_emotions)
        cfg["modules"] = sorted(self.custom_modules_on)
        cfg["features"] = sorted(getattr(self, "custom_features", set()))
        if cfg.get("kind") != "Компаньон (базовая)":
            cfg.pop("emotion", None)
            cfg.pop("emotions", None)
        summary = self.build_custom_summary(cfg)
        reply = QMessageBox.question(self, "Проверь сборку", summary,
                                     QMessageBox.Ok | QMessageBox.Cancel)
        if reply != QMessageBox.Ok:
            self.custom_log.append("Сборка отменена")
            return
        out_dir = os.path.join(FIRMWARE_DIR, "custom_build")
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "config.json")
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self.custom_log.append(f"Ошибка сохранения конфига: {e}")
            return
        self.custom_log.append(f"Конфигурация сохранена: {path}")
        chip_dir = os.path.join(out_dir, cfg["chip"].replace(" ", "_"))
        base = os.path.join(chip_dir, "base.bin")
        if not os.path.exists(base):
            def _chip_ok(a, b):
                return a.split("(")[0].strip().lower() == b.split("(")[0].strip().lower()

            pools = list(DANUTZ_FIRMWARES)
            for attr in ("catalog", "remote_catalog", "catalog_items", "remote_items", "firmwares", "all_firmwares"):
                v = getattr(self, attr, None)
                if isinstance(v, list):
                    pools += [x for x in v if isinstance(x, dict)]
            seen, cands = set(), []
            for f in pools:
                if not isinstance(f, dict) or not f.get("bin_url") or not _chip_ok(cfg["chip"], str(f.get("chip", ""))):
                    continue
                fid = f.get("id") or f.get("name") or f.get("bin_url")
                if fid in seen: continue
                seen.add(fid)
                cands.append(f)
            cands.sort(key=lambda f: 0 if f.get("type") == "Bruce" else 1)
            if not cands:
                self.custom_log.append(f"В каталоге нет базы под чип {cfg['chip']} — положи base.bin вручную в {chip_dir}")
            for f in cands:
                try:
                    spec = f["bin_url"]
                    url, zip_inner = spec, None
                    if spec.startswith("ziplatest:"):
                        repo, zip_inner = spec[len("ziplatest:"):].split(":", 1)
                        api = f"https://api.github.com/repos/{repo}/releases/latest"
                        self.custom_log.append(f"Ищу свежий релиз: {api}")
                        with urllib.request.urlopen(api, timeout=60) as r:
                            rel = json.loads(r.read().decode("utf-8"))
                        pick = next((a for a in rel.get("assets", []) if a.get("name", "").lower().endswith(".zip")), None)
                        if not pick:
                            self.custom_log.append(f"zip не найден в релизе {rel.get('tag_name')}"); continue
                        url = pick["browser_download_url"]
                    elif spec.startswith("latest:"):
                        repo, suffix = spec[len("latest:"):].split(":", 1)
                        api = f"https://api.github.com/repos/{repo}/releases/latest"
                        self.custom_log.append(f"Ищу свежий релиз: {api}")
                        with urllib.request.urlopen(api, timeout=60) as r:
                            rel = json.loads(r.read().decode("utf-8"))
                        pick = next((a for a in rel.get("assets", []) if a.get("name", "").endswith(suffix)), None)
                        if not pick:
                            self.custom_log.append(f"Файл {suffix} не найден в релизе {rel.get('tag_name')}"); continue
                        url = pick["browser_download_url"]
                    self.custom_log.append(f"Скачиваю базу ({f.get('name')}): {url}")
                    req = urllib.request.Request(url)
                    if getattr(self, "remote_token", None):
                        req.add_header("Authorization", f"Bearer {self.remote_token}")
                    with urllib.request.urlopen(req, timeout=300) as r:
                        data = r.read()
                    if zip_inner:
                        import zipfile, io
                        with zipfile.ZipFile(io.BytesIO(data)) as z:
                            member = next((n for n in z.namelist() if n.endswith(zip_inner)), None)
                            if not member:
                                self.custom_log.append(f"Внутри архива нет {zip_inner}"); continue
                            data = z.read(member)
                    os.makedirs(chip_dir, exist_ok=True)
                    with open(base, "wb") as fh:
                        fh.write(data)
                    self.custom_log.append(f"База сохранена: {base} ({len(data) // 1024} КБ)")
                    break
                except Exception as e:
                    self.custom_log.append(f"База «{f.get('name')}» не скачалась: {e}")
        parts = []
        if os.path.exists(base):
            parts.append(base)
            for m in cfg["modules"]:
                mp = os.path.join(chip_dir, m + ".bin")
                if os.path.exists(mp):
                    parts.append(mp)
                else:
                    self.custom_log.append(f"Модуль {m}: bin не найден ({mp}) — пропускаю")
        if parts:
            out_bin = os.path.join(out_dir, "custom.bin")
            cmd = ESPTOOL_CMD + ["merge-bin", "-o", out_bin, "0x0"] + parts
            self.custom_log.append("Сборка: " + " ".join(cmd))
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                self.custom_log.append((proc.stdout or "") + (proc.stderr or ""))
                if proc.returncode == 0:
                    self.custom_log.append(f"Готово: {out_bin}")
                    self.register_custom_firmware(cfg, out_bin)
                    QMessageBox.information(self, "Кастом", f"Прошивка собрана и добавлена в раздел «Мои прошивки»:\n{out_bin}")
                else:
                    QMessageBox.warning(self, "Кастом", "Сборка не удалась — смотри лог выше.")
            except Exception as e:
                self.custom_log.append(f"Ошибка сборки: {e}")
        else:
            self.custom_log.append("Локальные модульные .bin не найдены — сохранена только конфигурация.")
            QMessageBox.information(self, "Кастом",
                "Конфигурация сохранена.\n\nЧтобы собирался готовый .bin, положи модули в\nfirmware/custom_build/<Чип>/ (base.bin, Wi-Fi.bin, ...).")

    def on_tab_changed(self, idx):
        cidx = getattr(self, "custom_tab_index", -1)
        if cidx == -1:
            return
        if idx == cidx:
            self.stop_monitor()
            if not any(d.isRunning() for d in self.detectors):
                self.start_custom_monitor()
        else:
            self.stop_custom_monitor()
            if getattr(self, "selected_port", None):
                self.ensure_monitor()

    def start_custom_monitor(self):
        if getattr(self,"busy",False):
            return
        if not self.selected_port:
            self.custom_monitor_status.setText("Порт не выбран (выбери на вкладке «Прошивки»)")
            return
        if getattr(self, "custom_monitor", None) is not None and self.custom_monitor.running:
            return
        self.custom_monitor = MonitorWorker(self.selected_port, 115200)
        self.custom_monitor.new_line.connect(self.custom_log.append)
        self.custom_monitor.start()
        self.custom_monitor_status.setText(f"Монитор: {self.selected_port}")

    def stop_custom_monitor(self):
        cm = getattr(self, "custom_monitor", None)
        if cm is not None:
            try:
                cm.stop()
                cm.wait(2000)
            except Exception:
                pass
            self.custom_monitor = None
            if hasattr(self, "custom_monitor_status"):
                self.custom_monitor_status.setText("Монитор выключен")

    def send_custom_command(self):
        text = self.custom_input.toPlainText().strip()
        if not text or not self.custom_monitor:
            return
        self.custom_monitor.send(text)
        self.custom_log.append(f"<span style='color: yellow;'>{text}</span>")
        self.custom_input.clear()

    def delete_draft(self):
        item = self.draft_list.currentItem()
        if not item:
            return
        fw = item.data(Qt.UserRole)
        reply = QMessageBox.question(self, "Удалить черновик",
            f"Точно удалить черновик {fw.get('name')}?", QMessageBox.Yes | QMessageBox.No)
        if reply != QMessageBox.Yes:
            return
        catalog_path = os.path.join(FIRMWARE_DIR, "catalog.json")
        if not os.path.exists(catalog_path):
            return
        with open(catalog_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if IS_ANDROID:
            before = [dict(card) for card in data["firmwares"]]
        data["firmwares"] = [i for i in data["firmwares"] if i.get("id") != fw.get("id")]
        with open(catalog_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        self.load_catalog()
        if IS_ANDROID:
            ok, msg = self.sync_cards(before, data["firmwares"])
        else:
            from app.git_sync import sync_firmware
            ok, msg = sync_firmware("Обновление прошивок")
        if ok:
            self.status_label.setText(msg)
            QMessageBox.information(self, "Готово", f"Черновик удалён.\n{msg}")
        else:
            QMessageBox.warning(self, "Удаление",
                f"Черновик удалён локально,\nно в GitHub не отправлено:\n\n{msg}")

    def create_settings_tab(self):
        tab = QWidget()
        if IS_ANDROID:
            outer = QVBoxLayout(tab)
            outer.setContentsMargins(0, 0, 0, 0)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            body = QWidget()
            layout = QVBoxLayout(body)
            layout.setContentsMargins(12, 8, 12, 12)
            scroll.setWidget(body)
            outer.addWidget(scroll)
        else:
            layout = QVBoxLayout(tab)

        title = QLabel("Настройки")
        title.setStyleSheet("font-size: 18px; font-weight: bold; padding: 6px;")
        layout.addWidget(title)

        self._lbl_theme = QLabel("Тема оформления:")
        layout.addWidget(self._lbl_theme)
        row = QHBoxLayout()
        self._b_dark = QPushButton("Тёмная")
        self._b_dark.setCheckable(True)
        self._b_dark.clicked.connect(lambda: self.set_theme("dark"))
        self._b_light = QPushButton("Светлая")
        self._b_light.setCheckable(True)
        self._b_light.clicked.connect(lambda: self.set_theme("light"))
        b_dark = self._b_dark
        b_light = self._b_light
        row.addWidget(b_dark)
        row.addWidget(b_light)
        row.addStretch()
        layout.addLayout(row)
        self._update_theme_buttons()

        self._lbl_lang = QLabel("Язык / Language:")
        layout.addWidget(self._lbl_lang)
        lrow = QHBoxLayout()
        self._btn_ru = QPushButton("Русский")
        self._btn_ru.clicked.connect(lambda: self.set_language("ru"))
        self._btn_en = QPushButton("English")
        self._btn_en.clicked.connect(lambda: self.set_language("en"))
        lrow.addWidget(self._btn_ru)
        lrow.addWidget(self._btn_en)
        lrow.addStretch()
        layout.addLayout(lrow)

        layout.addSpacing(20)
        if self.is_dev:
            layout.addWidget(QLabel("GitHub (только админ-режим):"))
            self.inp_private = QLineEdit(self.private_repo)
            self.inp_private.setPlaceholderText("user/wynonaha-bins (приватный репо с бинами)")
            layout.addWidget(self.inp_private)
            self.inp_public = QLineEdit(self.public_repo)
            self.inp_public.setPlaceholderText("user/wynonaha-firmware (публичный репо-конструктор)")
            layout.addWidget(self.inp_public)
            self.inp_token = QLineEdit(self.github_token)
            self.inp_token.setEchoMode(QLineEdit.Password)
            self.inp_token.setPlaceholderText("Personal Access Token")
            layout.addWidget(self.inp_token)
            self.inp_catalog = QLineEdit(self.catalog_url)
            self.inp_catalog.setPlaceholderText("URL catalog.json (raw.githubusercontent.com/...)")
            layout.addWidget(self.inp_catalog)

            btn_save = QPushButton("Сохранить и обновить каталог")
            btn_save.clicked.connect(self.save_github_settings)
            layout.addWidget(btn_save)
        else:
            note = QLabel("Сетевые источники зашиты в сборку и настраиваются администратором.")
            note.setWordWrap(True)
            layout.addWidget(note)
        layout.addStretch()

        self.tabs.addTab(tab, "Настройки")
        self._settings_tab = tab
        self.apply_language()

    def board_cfg_path(self):
        return os.path.join(FIRMWARE_DIR, "board_config.json")

    def _board_has_psram(self):
        try:
            with open(self.board_cfg_path(), "r", encoding="utf-8") as f:
                return bool(json.load(f).get("psram"))
        except Exception:
            return False

    def on_psram_toggled(self, checked):
        try:
            with open(self.board_cfg_path(), "w", encoding="utf-8") as f:
                json.dump({"psram": bool(checked)}, f)
        except Exception:
            pass
        if hasattr(self, "catalog_list"):
            self.load_catalog()

    def save_github_settings(self):
        if not hasattr(self, "inp_private"):
            return
        self.private_repo = self.inp_private.text().strip()
        self.public_repo = self.inp_public.text().strip()
        self.github_token = self.inp_token.text().strip()
        self.catalog_url = self.inp_catalog.text().strip()
        self.save_settings()
        if self.catalog_url:
            self.refresh_remote_catalog()
        else:
            self.status_label.setText("Сетевой каталог не задан — только локальный")

    def trigger_custom_build(self):
        modules = [m for m, c in self.custom_modules.items() if c.isChecked()]
        if not self.public_repo:
            QMessageBox.information(self, "Кастом",
                "Публичный репозиторий ещё не задан.\n\n"
                "Создай GitHub-аккаунт и репозиторий с workflow build.yml,\n"
                "затем укажи его на вкладке 'Настройки'.")
            return
        if not self.github_token:
            QMessageBox.warning(self, "Кастом",
                "Нужен GitHub-токен для запуска сборки.\nУкажи его на вкладке 'Настройки'.")
            return
        url = f"https://api.github.com/repos/{self.public_repo}/actions/workflows/build.yml/dispatches"
        body = json.dumps({"ref": "main", "inputs": {"modules": ",".join(modules)}}).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self.github_token}",
        }, method="POST")
        try:
            urllib.request.urlopen(req, timeout=30)
            QMessageBox.information(self, "Кастом",
                "Сборка запущена!\n\nКогда GitHub закончит, новый .bin появится\nв Releases и в списке прошивок.")
        except urllib.error.HTTPError as e:
            QMessageBox.warning(self, "Кастом", f"GitHub ответил ошибкой {e.code}.\nПроверь репозиторий и токен.")
        except Exception as e:
            QMessageBox.warning(self, "Кастом", f"Ошибка сети: {e}")

    def set_language(self, lang):
        self.lang = lang if lang in ("ru", "en", "ur") else "ru"
        self.settings["lang"] = self.lang
        self.save_settings()
        self.apply_language()

    def apply_language(self):
        L = self.lang if self.lang in ("ru", "en") else "ru"
        if L == "en":
            titles = {"main": "Wynonaha Flasher", "catalog": "All firmwares", "filters": "Search filters", "settings": "Settings", "admin": "Administration · Drafts", "custom": "Firmware builder"}
            nav = {"catalog": "Catalog", "filters": "Filters", "settings": "Settings"}
            search_ph, filter_txt = "Search firmware...", "Filter"
            cap, cap_all = "All firmwares:", "Available firmwares:"
            guide_text = "Quick start\n1. Connect your ESP32 with a USB cable.\n2. Open the catalog and choose firmware for your board.\n3. Return here and tap Flash. Keep the cable connected until it finishes."
            fw_bar_text = "Choose firmware →"
            theme_lbl, dark_txt, light_txt = "Theme:", " Dark", " Light"
            lang_lbl = "Language:"
        else:
            titles = {"main": "Wynonaha Flasher", "catalog": "Все прошивки", "filters": "Фильтры поиска", "settings": "Настройки", "admin": "Администрирование · Черновики", "custom": "Конструктор прошивки"}
            nav = {"catalog": "Каталог", "filters": "Фильтры", "settings": "Настройки"}
            search_ph, filter_txt = "Поиск прошивки...", "Фильтр"
            cap, cap_all = "Все прошивки:", "Доступные прошивки:"
            guide_text = "Быстрый старт\n1. Подключи ESP32 кабелем USB.\n2. Открой каталог и выбери прошивку для своей платы.\n3. Вернись сюда и нажми «Прошить». Не отключай кабель до завершения."
            fw_bar_text = "Выбрать прошивку →"
            theme_lbl, dark_txt, light_txt = "Тема оформления:", "Тёмная", "Светлая"
            lang_lbl = "Язык / Language:"
        self._titles_map = titles
        if hasattr(self, "_page_title"):
            self._page_title.setText(titles.get(getattr(self, "_nav_page", "main"), ""))
        if hasattr(self, "_quick_guide"):
            self._quick_guide.setText(guide_text)
        if hasattr(self, "_fw_bar"):
            self._fw_bar.setText(fw_bar_text)
        self._refresh_mobile_nav_buttons()
        for page, w in getattr(self, "_nav_btns", {}).items():
            if page in nav and w is not None:
                w.setText(nav[page])
        if hasattr(self, "search_edit"):
            self.search_edit.setPlaceholderText(search_ph)
        if hasattr(self, "_filter_btn"):
            self._filter_btn.setText(filter_txt)
        if hasattr(self, "catalog_caption"):
            self.catalog_caption.setText(cap if IS_ANDROID else cap_all)
        if hasattr(self, "_lbl_theme"):
            self._lbl_theme.setText(theme_lbl)
        if hasattr(self, "_b_dark"):
            self._b_dark.setText(dark_txt)
        if hasattr(self, "_b_light"):
            self._b_light.setText(light_txt)
        if hasattr(self, "_lbl_lang"):
            self._lbl_lang.setText(lang_lbl)

    def load_settings(self):
        if os.path.exists(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except: pass
        return {}

    def save_settings(self):
        self.settings["last_port"] = self.selected_port
        self.settings["last_fw_id"] = self.selected_fw_id
        if self.is_dev:
            self.settings["catalog_url"] = getattr(self, "catalog_url", "")
            self.settings["github_token"] = getattr(self, "github_token", "")
        self.settings["theme"] = getattr(self, "theme_name", "dark")
        self.settings["lang"] = getattr(self, "lang", "ru")
        self.settings["private_repo"] = getattr(self, "private_repo", "")
        self.settings["public_repo"] = getattr(self, "public_repo", "")
        self.settings["favorites"] = getattr(self, "favorites", [])
        try:
            os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(self.settings, f)
        except: pass

    def open_add_dialog(self):
        dialog = AddFirmwareDialog(self, firmware_dir=FIRMWARE_DIR)
        if dialog.exec():
            card = dialog.get_data()
            catalog_path = os.path.join(FIRMWARE_DIR, "catalog.json")
            if os.path.exists(catalog_path):
                with open(catalog_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            else:
                data = {"version": "1.0", "firmwares": []}
            data["firmwares"].append(card)
            with open(catalog_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            self.load_catalog()
            QMessageBox.information(self, "Готово", "Черновик добавлен.")

    def publish_draft(self):
        item = self.draft_list.currentItem()
        if not item: return
        fw = item.data(Qt.UserRole)

        catalog_path = os.path.join(FIRMWARE_DIR, "catalog.json")
        with open(catalog_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if IS_ANDROID:
            before = [dict(card) for card in data["firmwares"]]
        for f in data["firmwares"]:
            if f["id"] == fw["id"]:
                f["status"] = "published"
                break
        with open(catalog_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        self.load_catalog()
        if IS_ANDROID:
            ok, msg = self.sync_cards(before, data["firmwares"])
        else:
            from app.git_sync import sync_firmware
            ok, msg = sync_firmware(f"Добавлена прошивка: {fw.get('name', 'без названия')}")
        if ok:
            self.status_label.setText(msg)
            QMessageBox.information(self, "Готово", f"Опубликовано!\n{msg}")
        else:
            QMessageBox.warning(self, "Публикация",
                f"Черновик помечен опубликованным локально,\nно в GitHub не отправлен:\n\n{msg}")

    def to_draft_current(self):
        if IS_ANDROID and self.selected_fw and self.personal.path(self.selected_fw):
            return
        if not self.selected_fw: return
        reply = QMessageBox.question(self, "В черновики",
            f"Перевести {self.selected_fw.get('name')} обратно в черновики?",
            QMessageBox.Yes | QMessageBox.No)
        if reply != QMessageBox.Yes: return
        catalog_path = os.path.join(FIRMWARE_DIR, "catalog.json")
        if not os.path.exists(catalog_path): return
        with open(catalog_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if IS_ANDROID:
            before = [dict(card) for card in data["firmwares"]]
        for fw_ in data["firmwares"]:
            if fw_["id"] == self.selected_fw["id"]:
                fw_["status"] = "draft"
                break
        with open(catalog_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        self.selected_fw = None
        self.load_catalog()
        if IS_ANDROID:
            ok, msg = self.sync_cards(before, data["firmwares"])
        else:
            from app.git_sync import sync_firmware
            ok, msg = sync_firmware("Обновление прошивок")
        if ok:
            self.status_label.setText(msg)
            QMessageBox.information(self, "Готово", f"Переведено в черновики.\n{msg}")
        else:
            QMessageBox.warning(self, "Готово",
                f"Переведено в черновики.\nно в GitHub не отправлено:\n\n{msg}")

    def test_draft(self):
        item = self.draft_list.currentItem()
        if not item: return
        fw = item.data(Qt.UserRole)

        if not self.selected_port:
            QMessageBox.warning(self, "Ошибка", "Сначала выбери порт на вкладке 'Прошивки'")
            return

        bin_name = fw.get("bin")
        if not bin_name:
            QMessageBox.warning(self, "Ошибка", "У черновика не указан локальный файл прошивки.")
            return
        bin_path = os.path.join(FIRMWARE_DIR, bin_name.removeprefix("firmware/"))
        if not os.path.exists(bin_path):
            QMessageBox.warning(self, "Ошибка", f"Файл {bin_name} не найден")
            return

        reply = QMessageBox.question(self, "Подтверждение", f"Стереть все данные и прошить ЧЕРНОВИК {fw.get('name')} в плату на {self.selected_port}?", QMessageBox.Yes | QMessageBox.No)
        if reply != QMessageBox.Yes: return

        self.btn_test_draft.setEnabled(False)
        self.btn_test_draft.setText("Прошивка...")
        self.status_label.setText("Идет прошивка черновика...")
        self.progress_bar.show()
        self.progress_bar.setValue(0)

        self.stop_monitor()
        self.stop_custom_monitor()
        self.flash_worker = FlashWorker(self.selected_port, bin_path, fw.get("chip"), remote_token=self.github_token)
        self.flash_worker.progress.connect(self.on_flash_progress)
        self.flash_worker.log_line.connect(self.flash_log.append)
        self.flash_worker.finished.connect(self.on_flash_done_draft)
        if IS_ANDROID:
            self.flash_worker.finished.connect(self.unlock)
        self.flash_worker.start()

    def on_flash_done_draft(self, success):
        self.progress_bar.hide()
        self.btn_test_draft.setText("Прошить черновик")
        self.btn_test_draft.setEnabled(True)

        if success:
            self.status_label.setText("Черновик успешно прошит!")
            QMessageBox.information(self, "Готово", "Черновик успешно прошит! Можешь проверять.")
        else:
            self.status_label.setText("Ошибка прошивки черновика.")

    def edit_current_fw(self):
        if IS_ANDROID and self.selected_fw and self.personal.path(self.selected_fw):
            return
        if not self.selected_fw: return
        dialog = AddFirmwareDialog(self, fw_data=self.selected_fw, firmware_dir=FIRMWARE_DIR)
        if dialog.exec():
            updated_card = dialog.get_data()
            if "wiring_images" not in updated_card:
                updated_card["wiring_images"] = []

            catalog_path = os.path.join(FIRMWARE_DIR, "catalog.json")
            with open(catalog_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if IS_ANDROID:
                before = [dict(card) for card in data["firmwares"]]

            for i, item in enumerate(data["firmwares"]):
                if item["id"] == self.selected_fw["id"]:
                    data["firmwares"][i] = updated_card
                    break

            with open(catalog_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            self.selected_fw_id = updated_card["id"]
            self.load_catalog()
            if IS_ANDROID:
                ok, msg = self.sync_cards(before, data["firmwares"])
            else:
                from app.git_sync import sync_firmware
                ok, msg = sync_firmware("Обновление прошивок")
            if ok:
                self.status_label.setText(msg)
                QMessageBox.information(self, "Готово", f"Прошивка обновлена.\n{msg}")
            else:
                QMessageBox.warning(self, "Обновление",
                    f"Изменения сохранены локально,\nно в GitHub не отправлены:\n\n{msg}")

    def delete_current_fw(self):
        if IS_ANDROID and self.selected_fw and self.personal.path(self.selected_fw):
            return
        if not self.selected_fw: return
        reply = QMessageBox.question(self, "Удалить?", f"Точно удалить {self.selected_fw.get('name')}?", QMessageBox.Yes | QMessageBox.No)
        if reply != QMessageBox.Yes: return

        catalog_path = os.path.join(FIRMWARE_DIR, "catalog.json")
        with open(catalog_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if IS_ANDROID:
            before = [dict(card) for card in data["firmwares"]]
        data["firmwares"] = [item for item in data["firmwares"] if item["id"] != self.selected_fw["id"]]
        with open(catalog_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        self.load_catalog()
        if IS_ANDROID:
            ok, msg = self.sync_cards(before, data["firmwares"])
        else:
            from app.git_sync import sync_firmware
            ok, msg = sync_firmware("Обновление прошивок")
        if ok:
            self.status_label.setText(msg)
            QMessageBox.information(self, "Готово", f"Удалено.\n{msg}")
        else:
            QMessageBox.warning(self, "Готово",
                f"Удалено.\nно в GitHub не отправлено:\n\n{msg}")

    def on_draft_selected(self, current, previous):
        self.btn_publish.setEnabled(bool(current))
        self.btn_test_draft.setEnabled(bool(current))
        if hasattr(self, "btn_del_draft"):
            self.btn_del_draft.setEnabled(bool(current))

    ADMIN_SECRET_HASH = "c5d725d56885d7fa583b03bd61d04542a44fd489aa27840b09038b90f2b211c0"

    def admin_password_matches(self, password):
        import hashlib
        import hmac
        digest = hashlib.sha256(password.encode("utf-8")).hexdigest()
        return bool(password) and (hmac.compare_digest(digest, self.ADMIN_SECRET_HASH)
                                   or hmac.compare_digest(digest, ADMIN_PASSWORD_HASH))

    def on_filter_changed(self, text):
        if self.sender() is self.search_edit and self.admin_password_matches(text):
            self.toggle_admin_mode()
            if hasattr(self, "search_edit"):
                self.search_edit.clear()
            return
        self.load_catalog()

    def toggle_admin_mode(self):
        if not self.is_dev:
            self.is_dev = True
            try:
                with open(ADMIN_FLAG_FILE, "w", encoding="utf-8") as f:
                    f.write("admin")
            except Exception:
                pass
            self.admin_tab_index = -1
            self.custom_tab_index = -1
            self.create_admin_tab()
            self.create_custom_tab()
            self.tabs.setTabText(0, "Прошивки (Все)")
            self.status_label.setText("Админ-режим включён")
        else:
            self.is_dev = False
            try:
                os.remove(ADMIN_FLAG_FILE)
            except Exception:
                pass
            for name in ("Админ (Черновики)", "Кастом"):
                for i in range(self.tabs.count()):
                    if self.tabs.tabText(i) == name:
                        self.tabs.removeTab(i)
                        break
            self.admin_tab_index = -1
            self.custom_tab_index = -1
            self.tabs.setTabText(0, "Прошивки")
            self.status_label.setText("Админ-режим выключен")
            self._refresh_mobile_nav_buttons()
        if IS_ANDROID:
            # Settings were constructed for the previous role. Recreate them and
            # recalculate indices after tab removal, instead of keeping stale pages.
            old = getattr(self, "_settings_tab", None)
            if old is not None:
                self.tabs.removeTab(self.tabs.indexOf(old))
                old.deleteLater()
            self.create_settings_tab()
            for attr, title in (("admin_tab_index", "Админ (Черновики)"), ("custom_tab_index", "Кастом")):
                setattr(self, attr, next((i for i in range(self.tabs.count()) if self.tabs.tabText(i) == title), -1))
            self._refresh_mobile_nav_buttons()
            if getattr(self, "_nav_page", "main") not in self._mobile_nav_pages():
                self.mobile_nav("main", _record_history=False)
        self.load_catalog()

    def auto_scan_ports(self):
        ports = list(serial.tools.list_ports.comports())
        known = ["CH340", "CH343", "CH9102", "CP210", "USB-SERIAL", "USB Enhanced", "USB JTAG", "USB Serial", "USB UART", "ESP32"]
        ports = [q for q in ports if any(k in (q.description or "") for k in known) and not q.device.startswith("/dev/ttyS")]
        devices = {q.device for q in ports}
        if self.selected_port and self.selected_port not in devices:
            self.refresh_ports()
            return
        if not ports:
            return
        have = [self.port_combo.itemData(i) for i in range(self.port_combo.count())]
        new = [q for q in ports if q.device not in have]
        if not new:
            return
        self.refresh_ports()

    def refresh_ports(self):
        self.stop_monitor()
        self.stop_custom_monitor()
        self.port_combo.blockSignals(True)
        self.port_combo.clear()
        ports = list(serial.tools.list_ports.comports())
        known = ["CH340", "CH343", "CH9102", "CP210", "USB-SERIAL", "USB Enhanced", "USB JTAG", "USB Serial", "USB UART", "ESP32"]
        ports = [q for q in ports if any(k in (q.description or "") for k in known) and not q.device.startswith("/dev/ttyS")]
        if not ports:
            self.port_combo.addItem("Нет порта USB", None)
            self.port_combo.setEnabled(False)
            self.selected_port = None
            self.detected_chips.clear()
            self.chip_label.setText("Чип не определён")
            self.monitor_status.setText("Монитор выключен")
            self.save_settings()
            self.update_flash_button()
            self.port_combo.blockSignals(False)
            return
        self.port_combo.setEnabled(True)
        idx = 0
        for i, q in enumerate(ports):
            self.port_combo.addItem(f"{q.device} — {q.description}", q.device)
            if q.device == self.selected_port:
                idx = i
        self.port_combo.setCurrentIndex(idx)
        self.port_combo.blockSignals(False)
        self.on_port_combo_changed(idx)

    def on_detected(self, port, chip_text, is_esp):
        if is_esp and chip_text:
            self.detected_chips[port] = chip_text
        if port == self.selected_port:
            if chip_text:
                self.chip_label.setText(chip_text)
                self.load_catalog()
            cidx = getattr(self, "custom_tab_index", -1)
            if cidx != -1 and self.tabs.currentIndex() == cidx:
                self.stop_custom_monitor()
                self.start_custom_monitor()
            else:
                self.ensure_monitor()

    def on_port_combo_changed(self, idx):
        if idx < 0:
            return
        data = self.port_combo.itemData(idx)
        if not data:
            self.selected_port = None
            self.chip_label.setText("Чип не определён")
            self.update_flash_button()
            return
        self.selected_port = data
        self.save_settings()
        if hasattr(self, "btn_erase"):
            self.btn_erase.setEnabled(True)
        self.update_flash_button()
        self.stop_monitor()
        self.start_chip_detect()

    def start_chip_detect(self):
        if not self.selected_port:
            return
        detector = ChipDetector(self.selected_port, "ESP32")
        detector.result_ready.connect(self.on_detected)
        self.detectors = [d for d in self.detectors if d.isRunning()]
        self.detectors.append(detector)
        if IS_ANDROID:
            detector.finished.connect(self.update_flash_button)
        detector.start()

    def update_flash_button(self):
        self.btn_flash.setEnabled(bool(self.selected_fw and self.selected_port))

    def load_catalog(self):
        self.catalog_list.clear()
        section = self.section_filter.currentText() if hasattr(self, "section_filter") else "Базовые"
        self.catalog_caption.setText(f"Прошивки — раздел: {section}")
        if self.is_dev and hasattr(self, 'draft_list'):
            self.draft_list.clear()

        entries = []
        local_ids = set()
        catalog_path = os.path.join(FIRMWARE_DIR, "catalog.json")
        if os.path.exists(catalog_path):
            try:
                with open(catalog_path, "r", encoding="utf-8") as f:
                    entries = json.load(f).get("firmwares", [])
                if not self.is_dev:
                    entries = [fw for fw in entries if fw.get("status", "published") == "published"]
                local_ids = {fw.get("id") for fw in entries}
            except Exception as e:
                print(f"Ошибка каталога: {e}")

        for fw in self.remote_firmwares:
            if fw.get("id") not in local_ids and fw.get("status", "published") == "published":
                entries.append(fw)

        user_cat_path = os.path.join(FIRMWARE_DIR, "custom_build", "user_catalog.json")
        if os.path.exists(user_cat_path):
            try:
                with open(user_cat_path, "r", encoding="utf-8") as f:
                    for fw in json.load(f).get("firmwares", []):
                        fw = dict(fw)
                        fw["custom"] = True
                        if fw.get("id") not in local_ids:
                            entries.append(fw)
                            local_ids.add(fw.get("id"))
            except Exception as e:
                print(f"Ошибка каталога сборок: {e}")

        if IS_ANDROID:
            # Personal records never enter shared catalog.json, the remote cache
            # or the admin export. Reserve the local IDs even on a collision.
            private = self.personal.items
            entries = [item for item in entries if item.get("id") not in private]
            entries.extend(private.values())
            from app import usb_erase
            for card, image in reversed(usb_erase.projects()):
                entries = [item for item in entries if item.get("id") != card["id"]]
                entries.insert(0,dict(card))

        for fw in DANUTZ_FIRMWARES:
            if fw.get("id") not in local_ids:
                entries.append(dict(fw))
                local_ids.add(fw.get("id"))

        # --- Типы строим из самого каталога: любая новая категория
        # (Flipper, TV-B-Gone и т.д.) появится в фильтре сама ---
        def raw(combo):
            return combo.currentData() or combo.currentText()

        if hasattr(self, "type_filter"):
            new_types = sorted({_fw_type(fw) for fw in entries})
            cur_type = raw(self.type_filter)
            self.type_filter.blockSignals(True)
            self.type_filter.clear()
            self.type_filter.addItems(["Все"] + new_types)
            if cur_type in new_types:
                self.type_filter.setCurrentText(cur_type)
            self.type_filter.blockSignals(False)

        filter_chip = raw(self.chip_filter)
        filter_form = raw(self.form_filter)
        filter_psram = raw(self.psram_filter) if IS_ANDROID else "Все"

        detected = self.detected_chips.get(self.selected_port, "") if self.selected_port else ""

        if detected:
            chip0 = detected.split()[0]
            entries.sort(key=lambda fw: 0 if fw.get("chip", "").split()[0] == chip0 else 1)

        saved_item = None
        for fw in entries:
            status = fw.get("status", "published")
            if fw.get("stub") and not IS_ANDROID:
                continue
            fw_chip = fw.get("chip", "ESP32-S3")
            fw_form = fw.get("form_factor", "Обычная")
            fw_psram = fw.get("psram") or "Без PSRAM"
            chip_disp = fw_chip.replace(" (CYD)", "-CYD")
            ps_disp = "без PSRAM" if "Без" in fw_psram else fw_psram
            item_text = f"[{chip_disp} · {fw.get('flash', '4MB')} · {ps_disp}] {fw.get('name', '?')} v{fw.get('version', '?')}"

            private_path = self.personal.path(fw) if IS_ANDROID else None
            bin_path = private_path or os.path.join(FIRMWARE_DIR, catalog_info.local_name(fw))
            local_file = not fw.get("stub") and os.path.isfile(bin_path)
            if IS_ANDROID and (bundled := next((img for card,img in usb_erase.projects() if card == fw), None)) is not None:
                local_file = True
                item_text += f" · {bundled.SIZE / 1048576:.1f} МБ"
            elif local_file:
                item_text += f" · {os.path.getsize(bin_path) / (1024 * 1024):.1f} МБ"
            elif fw.get("size"):
                try:
                    item_text += f" · {int(fw['size']) / (1024 * 1024):.1f} МБ" if int(fw["size"]) > 0 else ""
                except Exception:
                    pass

            def chip_family(t):
                t = (t or "").split("|")[0].split(":")[0].strip()
                if t.startswith("ESP32-") and len(t) > 7 and t[6] in "CSH" and t[7].isdigit():
                    return t[:8]
                return "ESP32" if t.startswith("ESP32") else t
            det_fam = chip_family(detected)
            fw_fam = chip_family(fw_chip)
            mismatch = bool(det_fam and fw_fam and det_fam != fw_fam)
            fits_board = bool(det_fam and fw_fam and det_fam == fw_fam)

            is_custom = bool(fw.get("custom"))
            fid = fw.get("id")
            if status != "published" and self.is_dev and hasattr(self, "draft_list"):
                draft_item = QListWidgetItem(item_text)
                draft_item.setData(Qt.UserRole, fw)
                self.draft_list.addItem(draft_item)
                continue
            if IS_ANDROID and self.local_only.isChecked() and not local_file:
                continue
            if section == "Базовые" and is_custom:
                continue
            if section == "Мои прошивки" and not is_custom:
                continue
            if section == "Избранное" and fid not in self.favorites:
                continue

            if getattr(self, "search_edit", None) and self.search_edit.text().strip():
                if self.search_edit.text().strip().lower() not in fw.get("name", "").lower():
                    continue
            ftype = _fw_type(fw)
            if getattr(self, "type_filter", None) and raw(self.type_filter) != "Все" and ftype.lower() != raw(self.type_filter).lower():
                continue
            if status == "published":
                if filter_chip != "Все" and filter_chip != fw_chip:
                    continue
                if filter_form != "Все" and filter_form != fw_form and filter_form.lower() not in fw.get("name", "").lower():
                    continue
                if filter_psram != "Все" and filter_psram != fw_psram:
                    continue

                dev_colors = bool(getattr(self, "is_dev", False))
                board_exact = bool(fits_board and det_fam == "ESP32" and "CYD" in fw.get("name", "").upper())
                fw_psram_str = str(fw_psram or "").strip().lower()
                psram_req = fw_psram_str not in ("", "-", "нет", "no", "none")
                board_psram = self._board_has_psram()
                psram_warn = bool(fits_board and psram_req and not board_psram)
                if dev_colors and fits_board and not psram_warn:
                    item_text += ""
                item = QListWidgetItem(item_text + (("!" if mismatch else (" ~" if psram_warn and not board_exact else "")) if dev_colors else ""))
                item.setData(Qt.UserRole, fw)
                item.setData(Qt.UserRole+2,local_file)
                if mismatch:
                    item.setToolTip(f"Чип платы: {detected}, а прошивка для {fw_chip}")
                elif board_exact:
                    item.setData(Qt.UserRole + 1, True)
                    item.setToolTip(f"Собрано под семейство CYD (плата: {detected}). Выбирай вариант, совпадающий с маркировкой твоей платы: 2432S028, 2432W328C и т.д.")
                elif psram_warn:
                    item.setToolTip(f"Чип подходит ({detected}), но прошивка рассчитана на PSRAM. Если на плате PSRAM есть — отметьте галочку на вкладке 'Админ (Черновики)'")
                elif fits_board:
                    item.setToolTip(f"Подходит для найденной платы: {detected}")
                if dev_colors:
                    if mismatch:
                        item.setBackground(QColor("#5a2b0e"))
                    elif board_exact:
                        item.setBackground(QColor("#153a17"))
                    elif psram_warn:
                        item.setBackground(QColor("#5a4a10"))
                    elif fits_board:
                        item.setBackground(QColor("#153a17"))
                self.catalog_list.addItem(item)
                if fw.get("id") == self.selected_fw_id:
                    saved_item = item
            elif self.is_dev and hasattr(self, 'draft_list'):
                draft_item = QListWidgetItem(item_text)
                draft_item.setData(Qt.UserRole, fw)
                self.draft_list.addItem(draft_item)

        # прошивки, собранные под эту плату, поднимаем наверх списка
        marked, plain = [], []
        for _i in range(self.catalog_list.count()):
            _it = self.catalog_list.item(_i)
            (marked if _it.data(Qt.UserRole + 1) else plain).append(_it)
        if marked:
            _all = [self.catalog_list.item(_i) for _i in range(self.catalog_list.count())]
            for _it in _all:
                self.catalog_list.takeItem(self.catalog_list.row(_it))
            for _it in marked + plain:
                self.catalog_list.addItem(_it)

        if self.is_dev and hasattr(self, "_draft_count"):
            self._draft_count.setText(f"Черновики: {self.draft_list.count()}")
        total_entries = len(entries)
        self.catalog_caption.setText(f"Прошивки — {section}: показано {self.catalog_list.count()} из {total_entries}")
        if saved_item:
            self.catalog_list.setCurrentItem(saved_item)
        elif self.catalog_list.count() > 0:
            self.catalog_list.setCurrentRow(0)
        else:
            self.selected_fw = None
            self.update_flash_button()
            for _b in ("btn_edit_selected", "btn_del_selected", "btn_to_draft", "btn_fav", "btn_del_user"):
                if hasattr(self, _b):
                    getattr(self, _b).hide()
            self.card_title.setText("Нет прошивок для выбранного фильтра")
            self.card_author.setText("")
            self.card_desc.clear()
            for i in reversed(range(self.gallery_layout.count())):
                w = self.gallery_layout.itemAt(i).widget()
                if w: w.setParent(None)

    def on_firmware_selected(self, current, previous):
        if not current:
            return
        fw = current.data(Qt.UserRole)
        if not fw: return

        self.selected_fw = fw
        self.selected_fw_id = fw.get("id")
        self.save_settings()

        self.card_title.setText(f"{fw.get('name', '?')} v{fw.get('version', '?')}")
        self.card_author.setText(f"Автор: {fw.get('author', '?')} | Чип: {fw.get('chip', '?')}")
        mods = fw.get('modules')
        if isinstance(mods, list):
            mods = ' · '.join(str(m) for m in mods)
        if not mods:
            nm = (fw.get('name', '') + ' ' + fw.get('description', '')).lower()
            FALLBACK = {
                'bruce': "RF CC1101 · MFRC522 (RFID) · WS2812 LED · дисплеи ST7789 и ILI9341",
                'marauder': "WiFi/BT-сканер · дисплеи ST7789 и ILI9341 · GPS NEO-6M",
                'cyd': "дисплей ILI9341 с тачем XPT2046 · слот microSD",
                'mochi': "OLED SSD1306 · тач-кнопки · питание LiPo",
            }
            mods = ''
            for key, txt in FALLBACK.items():
                if key in nm:
                    mods = txt
                    break
        self.card_modules.setText(("Подходит: " + mods) if mods else "")

        desc_text = fw.get('description', fw.get('summary', ''))
        repo = fw.get('repo') or fw.get('repository') or ''
        bin_url = fw.get('bin_url') or ''
        if not repo and bin_url and 'github.com' in bin_url:
            parts = bin_url.split('/')
            try:
                i = parts.index('github.com')
                repo = '/'.join(parts[:i + 3])
            except ValueError:
                repo = ''
        if not repo and not bin_url:
            cu = getattr(self, 'catalog_url', '') or ''
            if 'github.com' in cu:
                parts = cu.split('/')
                try:
                    i = parts.index('github.com')
                    repo = '/'.join(parts[:i + 3])
                except ValueError:
                    repo = ''
        html_text = f"<div style='word-wrap: break-word;'>{desc_text}</div>"
        if repo:
            html_text += f"<div style='margin-top:6px;'><a href='{repo}'>Репозиторий: {repo}</a></div>"
            if hasattr(self.card_desc, 'openExternalLinks'):
                self.card_desc.openExternalLinks(True)
            if hasattr(self.card_desc, 'setOpenExternalLinks'):
                self.card_desc.setOpenExternalLinks(True)
        if IS_ANDROID:
            self.card_desc.setText(desc_text or "")
        else:
            self.card_desc.setHtml(html_text)

        self.btn_edit_selected.setVisible(self.is_dev)
        self.btn_del_selected.setVisible(self.is_dev)
        self.btn_to_draft.setVisible(self.is_dev)

        fid = fw.get("id")
        self.btn_fav.setText("★ В избранном" if fid in self.favorites else "☆ В избранное")
        self.btn_fav.show()
        self.btn_del_user.setVisible(bool(fw.get("custom")))

        for i in reversed(range(self.gallery_layout.count())):
            widget_to_remove = self.gallery_layout.itemAt(i).widget()
            if widget_to_remove:
                widget_to_remove.setParent(None)

        img_names = fw.get('wiring_images', [])
        if not img_names and fw.get('wiring_image'):
            img_names = [fw.get('wiring_image')]

        if img_names:
            for img_name in img_names:
                img_path = os.path.join(FIRMWARE_DIR, img_name)
                if os.path.exists(img_path):
                    btn = QToolButton()
                    _tile = 96 if IS_ANDROID else 120
                    btn.setFixedSize(_tile, _tile)
                    btn.setIcon(QIcon(img_path))
                    btn.setIconSize(QSize(110, 110))
                    btn.clicked.connect(lambda checked=False, p=img_path: self.open_image_viewer(p))
                    self.gallery_layout.addWidget(btn)
        else:
            if not IS_ANDROID:
                self.gallery_layout.addWidget(QLabel("Схемы не прикреплены"))

        self.update_flash_button()

    def toggle_favorite(self):
        fw = self.selected_fw
        if not fw:
            cur = self.catalog_list.currentItem() if hasattr(self, "catalog_list") else None
            if cur:
                fw = cur.data(Qt.UserRole)
        if not fw:
            print("FAV DEBUG: клик есть, но прошивка не выбрана (selected_fw пуст)")
            return
        fid = fw.get("id")
        name = fw.get("name", "?")
        if fid in self.favorites:
            self.favorites.remove(fid)
            self.status_label.setText(f"«{name}» убрана из избранного")
        else:
            self.favorites.append(fid)
            self.status_label.setText(f"«{name}» добавлена в избранное — раздел «Избранное»")
        self.save_settings()
        self.load_catalog()

    def delete_user_fw(self):
        fw = self.selected_fw
        if not fw or not fw.get("custom"):
            return
        name = fw.get("name", "?")
        reply = QMessageBox.question(self, "Удаление", f"Удалить сборку «{name}» вместе с .bin?",
                                     QMessageBox.Yes | QMessageBox.No)
        if reply != QMessageBox.Yes:
            return
        try:
            bin_path = os.path.join(FIRMWARE_DIR, fw.get("bin", ""))
            if fw.get("bin") and os.path.exists(bin_path):
                os.remove(bin_path)
            path = os.path.join(FIRMWARE_DIR, "custom_build", "user_catalog.json")
            data = {"firmwares": []}
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            data["firmwares"] = [x for x in data.get("firmwares", []) if x.get("id") != fw.get("id")]
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", f"Не удалось удалить: {e}")
            return
        self.status_label.setText(f"Сборка «{name}» удалена")
        QMessageBox.information(self, "Готово", f"Сборка «{name}» удалена.")
        self.selected_fw = None
        self.load_catalog()

    def register_custom_firmware(self, cfg, out_bin):
        out_dir = os.path.join(FIRMWARE_DIR, "custom_build")
        path = os.path.join(out_dir, "user_catalog.json")
        try:
            data = {"firmwares": []}
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
        except Exception:
            data = {"firmwares": []}
        rel_bin = os.path.relpath(out_bin, FIRMWARE_DIR)
        entry = {
            "id": "custom_" + time.strftime("%Y%m%d_%H%M%S"),
            "name": f"Моя сборка · {cfg.get('kind', 'Компаньон')}",
            "version": "1.0",
            "author": "Ты",
            "chip": cfg.get("chip", "ESP32-S3"),
            "form_factor": "Обычная",
            "psram": cfg.get("psram", "Без PSRAM"),
            "bin": rel_bin,
            "status": "published",
            "custom": True,
            "description": (f"Собрано в конструкторе. Тип: {cfg.get('kind')}. "
                            f"Функции: {', '.join(cfg.get('features', [])) or 'нет'}. "
                            f"Экран: {cfg.get('screen')}. "
                            f"Модули: {', '.join(cfg.get('modules', [])) or 'нет'}."),
        }
        data["firmwares"].append(entry)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        self.custom_log.append("Сборка добавлена в раздел «Мои прошивки»")

    def open_image_viewer(self, img_path):
        ImageViewer(img_path, self).exec()

    def load_remote_cache(self):
        cache = os.path.join(FIRMWARE_DIR, "catalog_remote.json")
        if os.path.exists(cache):
            try:
                with open(cache, "r", encoding="utf-8") as f:
                    self.remote_firmwares = json.load(f).get("firmwares", [])
            except Exception:
                self.remote_firmwares = []

    def refresh_remote_catalog(self):
        if not self.catalog_url:
            self.status_label.setText("Сетевой каталог не задан")
            return
        self.status_label.setText("Обновляю сетевой каталог...")
        self.net_loader = CatalogLoader(self.catalog_url, self.github_token)
        self.net_loader.done.connect(self.on_remote_loaded)
        self.net_loader.start()

    def on_remote_loaded(self, firmwares):
        if firmwares is None:
            self.status_label.setText("Сетевой каталог недоступен — работаю с кэшем и локальным")
            return
        self.remote_firmwares = firmwares
        try:
            with open(os.path.join(FIRMWARE_DIR, "catalog_remote.json"), "w", encoding="utf-8") as f:
                json.dump({"firmwares": firmwares}, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
        self.load_catalog()
        self.status_label.setText(f"Сетевой каталог обновлён: {len(firmwares)} прошивок")

    def do_erase(self):
        if not self.selected_port:
            QMessageBox.warning(self, "Ошибка", "Сначала выбери порт")
            return
        reply = self.confirm_board_action(None) if IS_ANDROID else QMessageBox.question(self, "Подтверждение", "Полностью стереть флеш на этой плате?", QMessageBox.Yes | QMessageBox.No)
        if reply != QMessageBox.Yes: return
        self.btn_erase.setEnabled(False)
        self.btn_erase.setText("Стираю…")
        self.progress_bar.show()
        self.progress_bar.setValue(0)
        self.flash_log.clear()
        self.stop_monitor()
        self.stop_custom_monitor()
        self.flash_worker = FlashWorker(self.selected_port, "", self.detected_chips.get(self.selected_port, ""), erase_only=True)
        self.flash_worker.progress.connect(self.on_flash_progress)
        self.flash_worker.log_line.connect(self.flash_log.append)
        self.flash_worker.finished.connect(self.on_erase_done)
        if IS_ANDROID:
            self.flash_worker.finished.connect(self.unlock)
        self.flash_worker.start()

    def on_erase_done(self, success):
        self.btn_erase.setEnabled(True)
        self.btn_erase.setText("Стереть флеш")
        self.progress_bar.hide()
        self.status_label.setText("Флеш стёрт" if success else "Ошибка стирания")

    def export_catalog(self):
        src_path = os.path.join(FIRMWARE_DIR, "catalog.json")
        if not os.path.exists(src_path):
            QMessageBox.warning(self, "Ошибка", "catalog.json не найден")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Куда сохранить каталог", "catalog_export.json", "JSON (*.json)")
        if not path: return
        try:
            with open(src_path, "r", encoding="utf-8") as f:
                content = f.read()
            with open(path, "w", encoding="utf-8") as g:
                g.write(content)
            QMessageBox.information(self, "Готово", "Каталог экспортирован. Не забудь загрузить и bin-файлы!")
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", f"Не удалось: {e}")

    def import_catalog(self):
        path, _ = QFileDialog.getOpenFileName(self, "Откуда импортировать каталог", "", "JSON (*.json)")
        if not path: return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data.get("firmwares"), list):
                raise ValueError("нет ключа firmwares")
            if QMessageBox.question(self, "Импорт", "Заменить текущий каталог и черновики?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                return
            with open(os.path.join(FIRMWARE_DIR, "catalog.json"), "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            self.load_catalog()
            QMessageBox.information(self, "Готово", "Каталог импортирован!")
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", f"Не удалось импортировать: {e}")

    def do_flash(self):
        if not self.selected_fw or not self.selected_port or self.selected_fw.get("stub"): return
        fw = self.selected_fw
        personal_path = self.personal.path(fw) if IS_ANDROID else None
        if personal_path and (not personal_path.is_file() or not fw.get("merged")):
            return
        source = catalog_info.image_source(fw)
        if catalog_info.remote_host(fw) and not source:
            return
        bin_name = catalog_info.local_name(fw)
        bin_path = personal_path or os.path.join(FIRMWARE_DIR, bin_name)
        bin_url = source[0] if source else fw.get("bin_url")
        if not os.path.exists(bin_path) and bin_url is None:
            if self.catalog_url and not personal_path:
                bin_url = self.catalog_url.rsplit("/", 1)[0] + "/" + bin_name
            else:
                QMessageBox.warning(self, "Ошибка", "Файл не найден")
                return

        reply = self.confirm_board_action(fw) if IS_ANDROID else QMessageBox.question(self, "Стереть память и прошить?", f"{fw.get('name')} · {fw.get('chip')}\n{self.chip_label.text()}\nВсе данные на плате будут удалены.", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply != QMessageBox.Yes: return

        self.btn_flash.setEnabled(False)
        self.btn_flash.setText("Идет прошивка...")
        if not IS_ANDROID:
            self.btn_flash.setStyleSheet("background-color: #c0392b; color: white; font-size: 16px; font-weight: bold; padding: 10px; border-radius: 6px;")
        self.progress_bar.show()
        self.progress_bar.setValue(0)

        self.stop_monitor()
        self.stop_custom_monitor()
        self.flash_worker = FlashWorker(self.selected_port, bin_path, fw.get("chip"), remote_token=self.github_token)
        self.flash_worker.progress.connect(self.on_flash_progress)
        self.flash_worker.bin_url = bin_url
        if personal_path:
            self.flash_worker.personal_digest = fw["sha256"]
            self.flash_worker.remote_token = None
        if source:
            self.flash_worker.expected_c3_size = source[1]
            self.flash_worker.remote_token = None
        self.flash_worker.log_line.connect(self.flash_log.append)
        self.flash_worker.finished.connect(self.on_flash_done)
        self.flash_log.clear()
        if IS_ANDROID:
            self.flash_worker.finished.connect(self.unlock)
        self.flash_worker.start()

    def full_reload(self):
        try:
            self.stop_monitor()
        except Exception:
            pass
        import os, sys, subprocess
        root = RES_ROOT
        subprocess.Popen([sys.executable, "-m", "app.main"], cwd=root)
        self.close()
        os._exit(0)

    def on_flash_progress(self, text, pct):
        self.status_label.setText(text)
        self.progress_bar.setValue(pct)
        if IS_ANDROID and hasattr(self, "_log_toggle") and not self._log_toggle.isChecked():
            self._log_toggle.setChecked(True)

    def on_flash_done(self, success):
        self.update_flash_button()
        self.progress_bar.hide()
        self.btn_flash.setText("Прошить")
        self.btn_flash.setStyleSheet("background-color: #27ae60; color: white; font-size: 16px; font-weight: bold; padding: 10px; border-radius: 6px;")
        if success:
            self.status_label.setText("Готово!")
        else:
            self.status_label.setText("Ошибка прошивки. Откройте журнал операции.")
        QTimer.singleShot(2000, self.ensure_monitor)

    def ensure_monitor(self):
        if not self.selected_port:
            return
        if self.monitor_worker is not None and self.monitor_worker.running:
            return
        self.monitor_worker = MonitorWorker(self.selected_port, int(self.baud.currentText()) if IS_ANDROID else 115200)
        self.monitor_worker.new_line.connect(self.append_line if IS_ANDROID else self.monitor_log.append)
        if IS_ANDROID:
            self.monitor_worker.finished.connect(self.monitor_finished)
        self.monitor_worker.start()
        self.monitor_status.setText(f"Монитор: {self.selected_port}")

    def stop_monitor(self):
        if getattr(self, "monitor_worker", None) is not None:
            try:
                self.monitor_worker.stop()
                self.monitor_worker.wait(2000)
            except Exception:
                pass
            self.monitor_worker = None
            self.monitor_status.setText("Монитор выключен")

    def send_command(self):
        text = self.input_field.toPlainText().strip()
        if not text or not self.monitor_worker: return
        self.monitor_worker.send(text)
        if IS_ANDROID:
            self.append_line("> " + text)
        else:
            self.monitor_log.append(text)
        self.input_field.clear()

    def eventFilter(self, obj, event):
        ci = getattr(self, "custom_input", None)
        if ci is not None and obj is ci and event.type() == event.Type.KeyPress \
                and event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.send_custom_command()
            return True
        inp = getattr(self, "input_field", None)
        if inp is not None and obj is inp and event.type() == event.Type.KeyPress \
                and event.key() in (Qt.Key_Return, Qt.Key_Enter) \
                and not (event.modifiers() & Qt.ShiftModifier):
            self.send_command()
            return True
        return super().eventFilter(obj, event)



if IS_ANDROID:
    from app.mobile import Phone

    class MainWindow(Phone, MainWindow):
        def firmware_source(self, fw):
            personal_path = self.personal.path(fw)
            if personal_path:
                self.available = personal_path.is_file() and fw.get("merged", False)
                return self.text_for("Только на этом устройстве", "Only on this device") + f"  ·  {fw['size']/1048576:.2f} MiB"
            if fw.get("stub"):
                self.available = False
                return self.text_for("Тестовая запись · прошивка недоступна", "Test entry · flashing unavailable")
            source = catalog_info.image_source(fw)
            host = catalog_info.remote_host(fw)
            if host and not source:
                self.available = False
                return host + " · " + self.text_for("Запись недоступна", "Upload unavailable")
            path = os.path.join(FIRMWARE_DIR, catalog_info.local_name(fw))
            self.available = bool(source or os.path.isfile(path) or fw.get("bin_url") or self.catalog_url)
            if source and not os.path.isfile(path):
                return self.text_for("Сетевой источник", "Remote source") + f" · {host} · {source[1] / 1048576:.1f} MiB"
            if os.path.isfile(path):
                return self.text_for("Локальный файл", "Local file") + "   ·   " + os.path.basename(path).replace("_", "_\u200b")
            if self.available:
                url = fw.get("bin_url") or self.catalog_url
                if url.startswith(("latest:", "ziplatest:")):
                    return "GitHub   ·   " + url.split(":")[1]
                return self.text_for("Загрузка", "Download") + "   ·   " + url.replace("/", "/\u200b")
            return self.text_for("В каталоге нет файла и ссылки для загрузки.", "No file or download link in catalog.")


ADMIN_PASSWORD_HASH = "a18a86375d35cead89e603348a5fed7f5bb3b8e25819629c56e42f5a297a46d7"

if __name__ == "__main__":
    import hashlib
    admin_requested = "--admin" in sys.argv
    flag_path = ADMIN_FLAG_FILE

    if admin_requested:
        from PySide6.QtWidgets import QInputDialog, QLineEdit

        app = QApplication(sys.argv)
        def _relax_min_widths():
            for _w in QApplication.allWidgets():
                try:
                    if _w.minimumWidth() > 400:
                        _w.setMinimumWidth(0)
                except Exception:
                    pass
        QTimer.singleShot(500, _relax_min_widths)
        app.installEventFilter(_back_filter)
        pwd, ok = QInputDialog.getText(None, "Админ-режим Wynonaha", "Введите пароль администратора:", QLineEdit.Password)
        if ok and hashlib.sha256(pwd.encode()).hexdigest() == ADMIN_PASSWORD_HASH:
            with open(flag_path, "w", encoding="utf-8") as f:
                f.write("admin")
        else:
            print("Неверный пароль или отмена — запуск в обычном режиме.")
    else:
        # Обычный запуск — админ-флаг сохраняем: режим включённый секретом/паролем живёт до выключения
        app = QApplication(sys.argv)
        def _relax_min_widths():
            for _w in QApplication.allWidgets():
                try:
                    if _w.minimumWidth() > 400:
                        _w.setMinimumWidth(0)
                except Exception:
                    pass
        QTimer.singleShot(500, _relax_min_widths)
        app.installEventFilter(_back_filter)

    win = MainWindow()
    win.show()
    from app.updater import schedule_update_check
    schedule_update_check(win)
    sys.exit(app.exec())
