"""Touch interface. Catalog data, workers, editor and authorization live in main."""

import json
import os
import tempfile
import zlib
from pathlib import Path
from app import android_usb, usb_erase
from app.device_view import board_url
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QScroller
from functools import lru_cache
from PySide6.QtWidgets import QInputDialog
from PySide6.QtGui import QImageReader, QPainterPath
from app import catalog_info, personal
from PySide6.QtWidgets import QFileDialog
from PySide6.QtCore import QFileInfo, QUrl, QFile, QIODevice, QSaveFile
from app.touch_list import TouchList
from app.urdu import UR

from PySide6.QtCore import (
    Qt,
    QSize,
    QRect,
    QTimer,
    QPropertyAnimation,
    QEasingCurve,
    QEvent,
)
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QLabel,
    QLineEdit,
    QComboBox,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QScrollArea,
    QListWidget,
    QStyledItemDelegate,
    QStyle,
    QPushButton,
    QToolButton,
    QTabWidget,
    QFrame,
    QProgressBar,
    QTextEdit,
    QCheckBox,
    QSizePolicy,
    QMessageBox,
)


def icon(key, color, solid=False):
    pix = QPixmap(72, 72)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.scale(3, 3)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(color), 1.7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    if solid:
        p.setBrush(QColor(color))
    strokes = {
        "star": [
            [
                (12, 2),
                (15, 8.5),
                (22, 9.5),
                (17, 14.5),
                (18, 22),
                (12, 18.5),
                (6, 22),
                (7, 14.5),
                (2, 9.5),
                (9, 8.5),
                (12, 2),
            ]
        ],
        "terminal": [[(6, 8), (10, 12), (6, 16)], [(13, 16), (17, 16)]],
        "layers": [
            [(2, 7), (12, 2), (22, 7), (12, 12), (2, 7)],
            [(2, 12), (12, 17), (22, 12)],
            [(2, 17), (12, 22), (22, 17)],
        ],
        "back": [[(11, 5), (4, 12), (11, 19)], [(4, 12), (21, 12)]],
        "filter": [
            [(3, 6), (8, 6)],
            [(12, 6), (21, 6)],
            [(3, 17), (13, 17)],
            [(17, 17), (21, 17)],
        ],
        "search": [[(16, 16), (21, 21)]],
        "bolt": [[(14, 2), (4, 14), (11, 14), (10, 22), (20, 10), (13, 10), (14, 2)]],
        "send": [[(3, 3), (22, 12), (3, 21), (6, 12), (3, 3)], [(6, 12), (14, 12)]],
    }
    if key == "terminal":
        p.drawRoundedRect(1, 3, 22, 18, 4, 4)
    if key == "search":
        p.drawEllipse(3, 3, 15, 15)
    if key == "filter":
        p.drawEllipse(8, 4, 4, 4)
        p.drawEllipse(13, 15, 4, 4)
    if key == "settings":
        p.translate(12, 12)
        p.drawEllipse(-8, -8, 16, 16)
        p.drawEllipse(-3, -3, 6, 6)
        for _ in range(8):
            p.drawLine(0, 8, 0, 10)
            p.rotate(45)
    for points in strokes.get(key, []):
        for a, b in zip(points, points[1:]):
            p.drawLine(*map(int, a + b))
    p.end()
    pix.setDevicePixelRatio(3)
    return QIcon(pix)


@lru_cache(maxsize=12)
def board_image(file):
    reader = QImageReader(str(catalog_info.MEDIA / file))
    size = reader.size()
    if size.isValid():
        reader.setScaledSize(size.scaled(760, 440, Qt.KeepAspectRatio))
    return QPixmap.fromImage(reader.read())


def version(fw):
    value = str(fw.get("version") or "").strip()
    return "v" + value.lstrip("vV") if value else ""


class CatalogRow(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return QSize(100, 68)

    def paint(self, p, o, index):
        w = self.parent().window()
        t = w.T
        fw = index.data(Qt.UserRole)
        r = o.rect
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        if o.state & QStyle.State_MouseOver:
            p.fillRect(r, QColor(t["panel_bg"]))
        p.setPen(QColor(t["border"]))
        p.drawLine(r.bottomLeft(), r.bottomRight())
        chip = fw.get("chip", "ESP32")
        tag = (
            chip.replace("ESP32-", "")
            .replace("ESP32 (CYD)", "CYD")
            .replace("ESP32", "32")
        )
        rtl = w.isRightToLeft()
        x, y = r.left(), r.top()
        dark = w.theme_name == "dark"
        hue = {
            "S3": ("#342d56", "#d0c0ff", "#f0eafe", "#6844ab"),
            "C3": ("#133e3b", "#79efd6", "#def7ef", "#006c56"),
            "C5": ("#493425", "#ffc895", "#ffefd9", "#8b4310"),
            "CYD": ("#453047", "#f5b5e3", "#fde9f5", "#963775"),
        }.get(tag, ("#203653", "#a6d0ff", "#e5f1ff", "#205490"))
        fill, ink = hue[:2] if dark else hue[2:]
        if rtl:
            x = r.right() - 42
        box = QRect(x, y + 14, 40, 40)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(fill))
        p.drawRoundedRect(box, 10, 10)
        font = QFont(o.font)
        font.setPixelSize(13)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor(ink))
        p.drawText(box, Qt.AlignCenter, tag[:4])
        if index.data(Qt.UserRole + 2):
            availability = w.text_for("Локально", "On device")
        elif catalog_info.image_source(fw) or fw.get("bin_url"):
            availability = w.text_for("Сеть", "Online")
        elif catalog_info.remote_host(fw):
            availability = w.text_for("Ссылка", "Link")
        else:
            availability = w.text_for("Нет BIN", "No BIN")
        for top, size, bold, text, col in [
            (10, 15, True, fw.get("name", ""), "text"),
            (
                35,
                13,
                False,
                "   ·   ".join(
                    filter(
                        None,
                        [
                            chip,
                            version(fw),
                            availability,
                        ],
                    )
                ),
                "muted",
            ),
        ]:
            font.setPixelSize(size)
            font.setBold(bold)
            p.setFont(font)
            p.setPen(QColor(t[col]))
            area = QRect(47 if rtl else 54, y + top, r.width() - 102, 22)
            p.drawText(
                area,
                Qt.AlignVCenter | (Qt.AlignRight if rtl else Qt.AlignLeft),
                p.fontMetrics().elidedText(text, Qt.ElideRight, area.width()),
            )
        fav = fw.get("id") in w.favorites
        w.stars[fav].paint(p, QRect(11 if rtl else r.right() - 34, y + 23, 22, 22))
        p.restore()


def send_cards(window):
    if window.pending_cards and not window.inp_cards_token.text().strip():
        return (
            False,
            "Укажите токен каталога в настройках и нажмите «Повторить отправку».",
        )
    try:
        from app.catalog_sync import send

        return send(window)
    except ImportError:
        return False, "Модуль защищённого соединения с GitHub недоступен."


class Phone:
    def text_for(self, ru, en):
        if self.lang == "ur":
            if isinstance(en, list):
                return [UR.get(value, value) for value in en]
            return UR.get(en, en)
        return en if self.lang == "en" else ru

    def request_admin(self):
        if self.busy or self.is_dev or not self.brand.isVisible():
            return
        tr = self.text_for
        if getattr(self, "login_dialog", None) is not None:
            return
        dialog = QInputDialog(self)
        self.login_dialog = dialog
        dialog.setWindowTitle(tr("Администратор", "Administrator"))
        dialog.setLabelText(tr("Пароль", "Password"))
        dialog.setTextEchoMode(QLineEdit.Password)
        dialog.setInputMethodHints(
            Qt.ImhHiddenText
            | Qt.ImhSensitiveData
            | Qt.ImhNoPredictiveText
            | Qt.ImhNoAutoUppercase
        )
        dialog.finished.connect(self.login_finished)
        dialog.open()

    def login_finished(self, result):
        dialog = self.login_dialog
        self.login_dialog = None
        accepted = result == QInputDialog.Accepted
        valid = accepted and self.admin_password_matches(dialog.textValue())
        dialog.setTextValue("")
        dialog.deleteLater()
        QApplication.inputMethod().hide()
        if valid:
            QTimer.singleShot(0, self.enter_admin)
        elif accepted:
            tr = self.text_for
            QMessageBox.warning(
                self,
                tr("Администратор", "Administrator"),
                tr("Неверный пароль", "Incorrect password"),
            )

    def on_filter_changed(self, text):
        if self.sender() is self.search_edit and self.admin_password_matches(text):
            self.search_edit.blockSignals(True)
            self.search_edit.clear()
            self.search_edit.blockSignals(False)
            QApplication.inputMethod().hide()
            QTimer.singleShot(0, self.toggle_admin_mode)
            return
        self.load_catalog()

    def enter_admin(self):
        if not self.is_dev and not self.busy:
            self.toggle_admin_mode()

    def label(self, text="", style=""):
        l = QLabel(text)
        l.setTextFormat(Qt.PlainText)
        l.setObjectName(style)
        l.setWordWrap(True)
        l.setMinimumWidth(0)
        return l

    def button(self, text, slot, style=""):
        b = QPushButton(text)
        b.setObjectName(style)
        b.clicked.connect(slot)
        return b

    def row(self, layout, *items):
        h = QHBoxLayout()
        h.setSpacing(6)
        for item in items:
            h.addWidget(item)
        layout.addLayout(h)
        return h

    def page(self, scroll=False):
        page = QWidget()
        self.tabs.addTab(page, "")
        if scroll:
            outer = QVBoxLayout(page)
            outer.setContentsMargins(0, 0, 0, 0)
            s = QScrollArea()
            s.setWidgetResizable(True)
            s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            outer.addWidget(s)
            page = QWidget()
            s.setWidget(page)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 12, 16, 8)
        layout.setSpacing(10)
        return layout

    def build_phone(self):
        # Keep controls in the same order even on an RTL system. Qt shapes
        # Urdu text using Unicode bidi rules independently of widget layout.
        self.setLayoutDirection(Qt.LeftToRight)
        self.busy = False
        self.back_origin = None
        self.personal = personal.Library(personal.data_root())
        self.import_job = None
        self.available = False
        self.host_usb = bool(os.getenv("ANDROID_ARGUMENT") or os.getenv("WYNONAHA_USB"))
        self.usb_devices = None
        self.host_error = ""
        self.pending_action = None
        self.pending_cards = self.settings.setdefault("pending_cards", {})
        self.pending_usb = None
        self.usb_failed = 0
        self.permission_timer = QTimer(self)
        self.permission_timer.setSingleShot(True)
        self.monitor_permission = QTimer(self)
        self.monitor_permission.setInterval(250)
        self.monitor_permission.timeout.connect(self.check_monitor_permission)
        self.usb_scan = android_usb.Scan(self)
        self.usb_scan.result.connect(self.scan_result)
        if self.host_usb:
            self.selected_port = None
        self.monitor_enabled = not self.host_usb
        self.nav = []
        self.central = QWidget()
        self.setCentralWidget(self.central)
        root = QVBoxLayout(self.central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.tabs = QTabWidget()
        self.tabs.tabBar().hide()
        root.addWidget(self.tabs, 1)
        self.build_catalog()
        self.build_detail()
        self.build_monitor()
        self.create_settings_tab()
        self.admin_tab_index = self.custom_tab_index = -1
        self.role_pages = []
        self.builder_ready = False
        if self.is_dev:
            self.attach_role_pages()
        self.bar = QFrame()
        self.bar.setObjectName("bar")
        h = QHBoxLayout(self.bar)
        h.setContentsMargins(8, 6, 8, 6)
        for i in [0, 2, 3]:
            b = QToolButton()
            b.setCheckable(True)
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setIconSize(QSize(22, 22))
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            b.clicked.connect(lambda _, n=i: self.go(n))
            h.addWidget(b)
            self.nav.append(b)
        root.addWidget(self.bar)
        self.tabs.currentChanged.connect(self.on_tab_changed)
        self.tabs.currentChanged.connect(self.leave_mirror)
        self.go(0)
        self.set_theme(self.theme_name)
        self.apply_language()
        self.resize(390, 820)
        self.setMinimumSize(280, 220)
        QApplication.inputMethod().visibleChanged.connect(self.fit_controls)

    def build_catalog(self):
        l = self.page()
        self.brand = self.label()
        self.brand.setFixedSize(44, 44)
        self.brand.setObjectName("brand")
        self.brand.setAlignment(Qt.AlignCenter)
        self.admin_hold = QTimer(self)
        self.admin_hold.setSingleShot(True)
        self.admin_hold.setInterval(850)
        self.admin_hold.timeout.connect(self.request_admin)
        self.heading = self.label("", "title")
        self.catalog_caption = self.label("", "count")
        self.catalog_caption.setWordWrap(False)
        self.row(l, self.brand, self.heading, self.catalog_caption).setStretch(1, 1)
        self.network_note = self.label("", "sub")
        self.network_note.hide()
        l.addWidget(self.network_note)
        self.search_edit = QLineEdit()
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.setMinimumWidth(60)
        self.search_edit.textChanged.connect(self.on_filter_changed)
        self.search_icon = self.search_edit.addAction(
            QIcon(), QLineEdit.LeadingPosition
        )
        self.filters = self.button("", self.open_filters)
        self.filters.setFixedWidth(48)
        self.filters.setCheckable(True)
        self.row(l, self.search_edit, self.filters)
        self.section_filter = QComboBox(self)
        self.section_filter.hide()
        self.section_filter.addItems(["Базовые", "Избранное", "Мои прошивки"])
        self.segments = []
        for i in range(3):
            b = self.button("", lambda _, n=i: self.section(n), "segment")
            b.setCheckable(True)
            self.segments.append(b)
        self.row(l, *self.segments)
        self.segments[0].setChecked(True)
        self.add_bin = self.button("", self.import_personal, "primary")
        self.add_bin.hide()
        l.addWidget(self.add_bin)
        self.personal_note = self.label("", "sub")
        self.personal_note.hide()
        l.addWidget(self.personal_note)
        self.empty = self.label("", "sub")
        l.addWidget(self.empty)
        self.catalog_list = TouchList()
        self.catalog_list.setUniformItemSizes(True)
        self.catalog_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.catalog_list.setItemDelegate(CatalogRow(self.catalog_list))
        self.catalog_list.currentItemChanged.connect(self.on_firmware_selected)
        self.catalog_list.tapped.connect(self.pick)
        l.addWidget(self.catalog_list, 1)
        self.overlay = QFrame(self.central)
        self.overlay.setObjectName("shade")
        self.overlay.hide()
        self.panel = QFrame(self.overlay)
        self.panel.setObjectName("sheet")
        v = QVBoxLayout(self.panel)
        v.setContentsMargins(16, 12, 16, 16)
        self.filter_title = self.label("", "title")
        self.dismiss = self.button("×", self.cancel_filters)
        self.dismiss.setFixedWidth(48)
        self.row(v, self.filter_title, self.dismiss)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        g = QGridLayout(body)
        self.fields = []
        self.field_names = []
        for i, values in enumerate(
            [
                [],
                [
                    "ESP32",
                    "ESP32 (CYD)",
                    "ESP32-S3",
                    "ESP32-C3",
                    "ESP32-C5",
                    "ESP32-P4",
                ],
                ["Обычная", "SuperMini"],
                ["Без PSRAM", "2MB", "8MB"],
            ]
        ):
            b = QComboBox()
            b.addItems(["Все"] + values)
            b.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            self.fields.append(b)
            name = self.label("", "sub")
            self.field_names.append(name)
            g.addWidget(name, i, 0)
            g.addWidget(b, i, 1)
        self.local_only = QCheckBox()
        self.local_only.setMinimumHeight(44)
        g.addWidget(self.local_only, len(self.fields), 0, 1, 2)
        g.setColumnStretch(1, 1)
        scroll.setWidget(body)
        v.addWidget(scroll, 1)
        self.type_filter, self.chip_filter, self.form_filter, self.psram_filter = (
            self.fields
        )
        self.reset = self.button("", self.reset_filters)
        self.apply = self.button("", self.apply_filters, "primary")
        self.row(v, self.reset, self.apply)
        self.overlay.mousePressEvent = lambda e: (
            self.cancel_filters() if e.position().y() < self.panel.y() else None
        )

    def section(self, n):
        for i, b in enumerate(self.segments):
            b.setChecked(i == n)
        self.section_filter.setCurrentIndex(n)
        self.add_bin.setVisible(n == 2)
        self.personal_note.setVisible(n == 2)
        self.load_catalog()

    def pick(self, item, star):
        QApplication.inputMethod().hide()
        if star:
            bar = self.catalog_list.verticalScrollBar()
            current = bar.value()
            self.toggle_favorite()
            self.catalog_list.doItemsLayout()
            bar.setValue(current)
        else:
            self.go(1)

    def open_filters(self):
        self.search_edit.clearFocus()
        QApplication.inputMethod().hide()
        self.before = [b.currentText() for b in self.fields]
        self.was_local = self.local_only.isChecked()
        self.overlay.show()
        self.overlay.raise_()
        self.fit_sheet()
        self.animation = QPropertyAnimation(self.panel, b"pos", self)
        self.animation.setStartValue(self.overlay.rect().bottomLeft())
        self.animation.setEndValue(self.panel.pos())
        self.animation.setDuration(190)
        self.animation.setEasingCurve(QEasingCurve.OutCubic)
        self.animation.start(QPropertyAnimation.DeleteWhenStopped)

    def fit_sheet(self):
        self.overlay.setGeometry(self.central.rect())
        h = min(438, self.overlay.height())
        self.panel.setGeometry(0, self.overlay.height() - h, self.overlay.width(), h)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "bar"):
            self.fit_controls()
        if hasattr(self, "overlay") and self.overlay.isVisible():
            self.fit_sheet()

    def reset_filters(self):
        self.local_only.setChecked(False)
        for b in self.fields:
            b.setCurrentIndex(0)

    def cancel_filters(self):
        # A press above the sheet dismisses it before the touch ends.
        self.back_origin = None
        self.local_only.setChecked(self.was_local)
        for b, value in zip(self.fields, self.before):
            b.setCurrentText(value)
        self.overlay.hide()
        self.filters.setChecked(
            self.local_only.isChecked()
            or any(b.currentIndex() > 0 for b in self.fields)
        )

    def apply_filters(self):
        self.overlay.hide()
        self.load_catalog()

    def build_detail(self):
        l = self.page()
        self.back = self.button("", lambda: self.go(0), "quiet")
        self.btn_fav = self.button("", self.toggle_favorite, "quiet")
        self.row(l, self.back, self.btn_fav)
        self.detail_scroll = QScrollArea()
        self.detail_scroll.setWidgetResizable(True)
        self.detail_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        l.addWidget(self.detail_scroll, 1)
        body = QWidget()
        self.detail_scroll.setWidget(body)
        v = QVBoxLayout(body)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(12)
        self.card_title = self.label("", "title")
        self.card_author = self.label("", "accent")
        self.photo = self.label("", "photo")
        self.photo.setAlignment(Qt.AlignCenter)
        self.photo.setFixedHeight(152)
        self.photo_caption = self.label("", "caption")
        self.photo_caption.setAlignment(Qt.AlignCenter)
        self.card_desc = self.label()
        self.card_modules = self.label("", "sub")
        self.info = self.label("", "info")
        self.source = self.label("", "sub")
        for b in [
            self.card_title,
            self.card_author,
            self.photo,
            self.photo_caption,
            self.card_desc,
            self.card_modules,
            self.info,
            self.source,
        ]:
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            v.addWidget(b)
        self.save_copy = self.button("", self.copy_project)
        self.save_copy.hide()
        v.addWidget(self.save_copy)
        self.gallery_layout = QVBoxLayout()
        v.addLayout(self.gallery_layout)
        for key, title, slot in [
            ("edit_selected", "Изменить", self.edit_current_fw),
            ("to_draft", "В черновики", self.to_draft_current),
            ("del_selected", "Удалить", self.delete_current_fw),
            ("del_user", "Удалить сборку", self.delete_user_fw),
        ]:
            b = self.button(title, slot)
            b.hide()
            v.addWidget(b)
            setattr(self, "btn_" + key, b)
        self._log_toggle = QPushButton()
        self._log_toggle.setCheckable(True)
        v.addWidget(self._log_toggle)
        self.flash_log = QTextEdit()
        self.flash_log.setReadOnly(True)
        self.flash_log.hide()
        self._log_toggle.toggled.connect(self.flash_log.setVisible)
        v.addWidget(self.flash_log)
        v.addStretch()
        self.chip_label = self.label("", "sub")
        self.status_label = self.label("", "accent")
        self.status_label.setMaximumHeight(58)
        self.status_label.hide()
        self.progress_bar = QProgressBar()
        self.progress_bar.hide()
        for b in [self.chip_label, self.status_label, self.progress_bar]:
            l.addWidget(b)
        self.btn_flash = self.button("", self.do_flash, "primary")
        self.btn_erase = self.button("", self.do_erase, "danger")
        self.row(l, self.btn_flash, self.btn_erase).setStretch(0, 1)

    def leave_mirror(self, index):
        self.pending_action = None
        worker = getattr(self, "monitor_worker", None)
        if index != 2 and getattr(worker, "mirroring", False):
            worker.set_viewing(True)

    def monitor_mode(self, index):
        for i, b in enumerate(self.monitor_modes):
            b.setChecked(i == index)
        self.wifi_box.setVisible(index == 0)
        self.usb_box.setVisible(index != 0)
        self.display.setVisible(index == 1)
        self.frame_info.setVisible(index == 1)
        self.frame_info.clear()
        self.mirror_button.setVisible(index == 1)
        self.view_controls.hide()
        self.view_controls.setEnabled(False)
        self.log_box.setVisible(index == 2)
        self.display.clear()
        self.display.setText(self.frame_hint())
        self.last_frame = None
        worker = getattr(self, "monitor_worker", None)
        if isinstance(worker, android_usb.Monitor):
            worker.set_viewing(index == 1)
        if index == 1:
            self.display_timer.start()
        else:
            self.display_timer.stop()
        self.fit_controls()

    def toggle_mirror(self):
        worker = self.monitor_worker
        if not worker or not worker.connected or not worker.viewing:
            return
        start = not worker.mirroring
        worker.set_viewing(True)
        worker.mirroring = start
        self.show_frame()

    def frame_hint(self):
        tr = self.text_for
        worker = getattr(self, "monitor_worker", None)
        if not worker or not getattr(worker, "connected", False):
            return tr(
                "Подключите плату по USB для просмотра экрана.",
                "Connect the board via USB to view its screen.",
            )
        if worker.mirroring:
            return tr(
                "Ожидание экрана Bruce…",
                "Waiting for Bruce screen…",
            )
        if not worker.received:
            return tr("Порт открыт. Данных пока нет.", "Port open. No data yet.")
        if worker.text_stream:
            return tr(
                "Поступает текст. Откройте «Логи».",
                "Receiving text. Open Logs.",
            )
        return tr(
            "Ожидание изображения…",
            "Waiting for image…",
        )

    def press_board(self, key):
        worker = self.monitor_worker
        if not worker or not worker.connected:
            return
        if worker.mirroring:
            # Pan the phone's local viewport. Never forward input to a read-only mirror.
            if key == "BACK":
                self.zoom = 1
                self.focus_x = self.focus_y = 2
            elif key == "OK":
                self.zoom = 2 if self.zoom == 1 else 1
            else:
                self.zoom = 2
                dx, dy = {
                    "UP": (0, -1),
                    "DOWN": (0, 1),
                    "LEFT": (-1, 0),
                    "RIGHT": (1, 0),
                }[key]
                self.focus_x = max(0, min(4, self.focus_x + dx))
                self.focus_y = max(0, min(4, self.focus_y + dy))
            self.last_frame = None
            self.show_frame()
        elif not worker.board_key(key):
            self.view_controls.setEnabled(False)

    def show_frame(self):
        if not self.display.isVisible():
            return
        worker = self.monitor_worker
        active = bool(worker and getattr(worker, "connected", False))
        image = worker.frame if active else None
        ready = active and worker.board_ready()
        mirror = active and worker.mirroring
        self.mirror_button.setEnabled(active)
        self.mirror_button.setVisible(not ready)
        self.mirror_button.setText(
            self.text_for("Остановить просмотр", "Stop mirror")
            if mirror
            else self.text_for("Показать экран Bruce", "View Bruce screen")
        )
        self.view_controls.setVisible(ready or mirror)
        self.view_controls.setEnabled(ready or (mirror and image is not None))
        if not mirror or image is None:
            self.zoom = 1
            self.focus_x = self.focus_y = 2
        if image is None:
            self.last_frame = None
            self.display.setText(self.frame_hint())
        elif image is not self.last_frame or self.render_size != self.display.size():
            self.last_frame = image
            self.render_size = self.display.size()
            view = image
            if mirror and self.zoom == 2:
                width, height = max(1, image.width() // 2), max(1, image.height() // 2)
                view = image.copy(
                    (image.width() - width) * self.focus_x // 4,
                    (image.height() - height) * self.focus_y // 4,
                    width,
                    height,
                )
            self.display.setPixmap(
                QPixmap.fromImage(view).scaled(
                    self.render_size,
                    Qt.KeepAspectRatio,
                    Qt.FastTransformation if ready else Qt.SmoothTransformation,
                )
            )
        if not active:
            self.frame_info.clear()
        elif image is None:
            self.frame_info.setText(f"{worker.received:,} B")
        else:
            title = (
                "BoardStatus"
                if ready
                else self.text_for("Только просмотр", "View only")
            )
            if mirror:
                title = (
                    self.text_for("Обзор на телефоне", "Phone view")
                    + f" · {self.zoom}×"
                )
            if worker.board_seen is not None and not ready:
                title = self.text_for("Поток прерван", "Stream paused")
            self.frame_info.setText(
                f"{title} · {image.width()}×{image.height()} · {worker.frame_count}"
            )

    def save_monitor_log(self):
        url, _ = QFileDialog.getSaveFileUrl(
            self,
            self.text_for("Сохранить журнал", "Save log"),
            QUrl.fromLocalFile(str(Path.home() / "Wynonaha.txt")),
            "Text (*.txt)",
        )
        if not url.isValid() or url.isEmpty():
            return
        path = (
            url.toLocalFile() if url.isLocalFile() else url.toString(QUrl.FullyEncoded)
        )
        file = QFile(path)
        data = self.monitor_log.toPlainText().encode("utf-8")
        if (
            not file.open(QIODevice.WriteOnly | QIODevice.Truncate)
            or file.write(data) != len(data)
            or not file.flush()
        ):
            QMessageBox.warning(
                self,
                "Wynonaha",
                self.text_for("Не удалось сохранить журнал", "Could not save log"),
            )
        file.close()

    def open_wifi(self):
        tr = self.text_for
        try:
            url = board_url(self.wifi_address.text())
        except ValueError:
            self.wifi_error.setText(
                tr(
                    "Укажите локальный IP или имя .local",
                    "Enter a LAN IP or .local name",
                )
            )
            return
        self.wifi_error.clear()
        QApplication.inputMethod().hide()
        try:
            opened = (
                android_usb.open_board(url)
                if self.host_usb
                else QDesktopServices.openUrl(QUrl(url))
            )
        except OSError:
            opened = False
        if opened:
            self.settings["board_address"] = url
            self.save_settings()
        else:
            self.wifi_error.setText(
                tr("Не удалось открыть браузер", "Could not open browser")
            )

    def build_monitor(self):
        l = self.page()
        self.monitor_title = self.label("", "title")
        l.addWidget(self.monitor_title)
        self.monitor_modes = [
            self.button(
                text, lambda checked=False, i=i: self.monitor_mode(i), "segment"
            )
            for i, text in enumerate(("Wi-Fi", "", ""))
        ]
        for mode in self.monitor_modes:
            mode.setCheckable(True)
        self.monitor_modes[2].setChecked(True)
        self.row(l, *self.monitor_modes)
        self.wifi_box = QWidget()
        l.addWidget(self.wifi_box, 1)
        wifi = QVBoxLayout(self.wifi_box)
        wifi.setContentsMargins(0, 0, 0, 0)
        wifi.setSpacing(10)
        self.wifi_note = self.label("", "info")
        self.wifi_address = QLineEdit()
        self.wifi_address.setMaxLength(320)
        self.wifi_address.setPlaceholderText("192.168.4.1")
        self.wifi_address.setText(self.settings.get("board_address", ""))
        self.wifi_address.returnPressed.connect(self.open_wifi)
        self.wifi_open = self.button("", self.open_wifi, "primary")
        self.wifi_error = self.label("", "sub")
        for item in (
            self.wifi_note,
            self.wifi_address,
            self.wifi_open,
            self.wifi_error,
        ):
            wifi.addWidget(item)
        wifi.addStretch()
        self.wifi_box.hide()
        self.usb_box = QWidget()
        l.addWidget(self.usb_box, 1)
        l = QVBoxLayout(self.usb_box)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(8)
        self.port_combo = QComboBox()
        self.port_combo.setSizeAdjustPolicy(
            QComboBox.AdjustToMinimumContentsLengthWithIcon
        )
        self.port_combo.currentIndexChanged.connect(self.on_port_combo_changed)
        self.baud = QComboBox()
        self.baud.addItems(
            ["9600", "19200", "38400", "57600", "115200", "230400", "460800", "921600"]
        )
        self.baud.setCurrentText(self.settings.get("baud", "115200"))
        self.baud.currentTextChanged.connect(self.speed_changed)
        self.row(l, self.port_combo, self.baud).setStretch(0, 1)
        self.btn_refresh = self.button("", self.refresh_ports)
        self.connect_button = self.button("", self.switch_monitor, "primary")
        self.row(l, self.btn_refresh, self.connect_button)
        self.monitor_status = self.label("", "sub")
        l.addWidget(self.monitor_status)
        self.display = self.label(self.frame_hint(), "console")
        self.display.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.display.setAlignment(Qt.AlignCenter)
        self.display.hide()
        self.display_timer = QTimer(self)
        self.display_timer.setInterval(50)
        self.display_timer.timeout.connect(self.show_frame)
        self.last_frame = None
        l.addWidget(self.display, 1)
        self.frame_info = self.label("", "caption")
        self.frame_info.setAlignment(Qt.AlignCenter)
        self.frame_info.hide()
        l.addWidget(self.frame_info)
        self.mirror_button = self.button("", self.toggle_mirror, "primary")
        self.mirror_button.hide()
        self.mirror_button.setEnabled(False)
        l.addWidget(self.mirror_button)
        self.view_controls = QWidget()
        self.pad = QGridLayout(self.view_controls)
        self.pad.setContentsMargins(0, 0, 0, 0)
        self.pad.setSpacing(5)
        self.zoom = 1
        self.focus_x = self.focus_y = 2
        self.pad_buttons = {}
        for key, text in [
            ("LEFT", "←"),
            ("UP", "↑"),
            ("OK", "OK"),
            ("DOWN", "↓"),
            ("RIGHT", "→"),
            ("BACK", "ESC"),
        ]:
            btn = self.button(
                text,
                lambda checked=False, k=key: self.press_board(k),
                "primary" if key == "OK" else "",
            )
            btn.setMinimumWidth(0)
            btn.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            self.pad_buttons[key] = btn
        self.pad_compact = None
        self.view_controls.hide()
        l.addWidget(self.view_controls)
        self.log_box = QWidget()
        l.addWidget(self.log_box, 1)
        l = QVBoxLayout(self.log_box)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(6)
        self.monitor_log = QTextEdit()
        self.monitor_log.setReadOnly(True)
        QScroller.grabGesture(self.monitor_log.viewport(), QScroller.TouchGesture)
        self.appending_log = False
        self.monitor_log.setObjectName("console")
        self.monitor_log.document().setMaximumBlockCount(4000)
        self.monitor_log.setMinimumHeight(40)
        l.addWidget(self.monitor_log, 1)
        self.follow = QCheckBox()
        self.follow.setChecked(True)
        self.follow.toggled.connect(self.resume_log)
        self.monitor_log.verticalScrollBar().valueChanged.connect(
            self.log_position_changed
        )
        self.copy_log = self.button(
            "",
            lambda: QApplication.clipboard().setText(self.monitor_log.toPlainText()),
            "quiet",
        )
        self.clear_log = self.button("", self.monitor_log.clear, "quiet")
        self.export_log = self.button("TXT", self.save_monitor_log, "quiet")
        self.row(l, self.follow, self.copy_log, self.export_log, self.clear_log)
        self.input_field = QTextEdit()
        self.input_field.setAcceptRichText(False)
        self.input_field.setFixedHeight(54)
        self.btn_send = self.button("", self.send_command, "primary")
        self.btn_send.setFixedWidth(50)
        self.row(l, self.input_field, self.btn_send)

    def create_settings_tab(self):
        l = self.page(True)
        self._settings_tab = self.tabs.widget(self.tabs.count() - 1)
        self.settings_title = self.label("", "title")
        l.addWidget(self.settings_title)
        l.addSpacing(12)
        self._lbl_theme = self.label("", "sub")
        l.addWidget(self._lbl_theme)
        self._b_dark = self.button("", lambda: self.set_theme("dark"))
        self._b_light = self.button("", lambda: self.set_theme("light"))
        self.row(l, self._b_light, self._b_dark)
        self._lbl_lang = self.label("", "sub")
        l.addWidget(self._lbl_lang)
        self._btn_ru = self.button("Русский", lambda: self.set_language("ru"))
        self._btn_en = self.button("English", lambda: self.set_language("en"))
        self._btn_ur = self.button("اردو", lambda: self.set_language("ur"))
        self._btn_ur.setCheckable(True)
        self.row(l, self._btn_ru, self._btn_en, self._btn_ur)
        for b in [self._b_dark, self._b_light, self._btn_ru, self._btn_en]:
            b.setCheckable(True)
        self.guide = self.label("", "info")
        l.addWidget(self.guide)
        self.admin_settings = QWidget()
        l.addWidget(self.admin_settings)
        self.admin_settings.setVisible(self.is_dev)
        group = QVBoxLayout(self.admin_settings)
        group.setContentsMargins(0, 0, 0, 0)
        group.setSpacing(10)
        self.drafts_link = self.button("", lambda: self.go(self.admin_tab_index))
        self.builder_link = self.button("", lambda: self.go(self.custom_tab_index))
        self.sign_out = self.button("", self.toggle_admin_mode, "danger")
        for link in (self.drafts_link, self.builder_link, self.sign_out):
            group.addWidget(link)
        group.addWidget(self.label("GitHub · firmware/catalog.json", "sub"))
        for key, placeholder, val in [
            ("cards", "Каталог · owner/repo", self.settings.get("cards_repo", "")),
            (
                "branch",
                "Ветка каталога",
                self.settings.get("cards_branch", "android-ui-refresh"),
            ),
            ("cards_token", "Токен каталога на этот сеанс", ""),
        ]:
            field = QLineEdit(val)
            field.setPlaceholderText(placeholder)
            if key == "cards_token":
                field.setEchoMode(QLineEdit.Password)
            setattr(self, "inp_" + key, field)
            group.addWidget(field)
        group.addWidget(self.button("Повторить отправку", self.retry_cards))
        group.addWidget(self.label("GitHub · сборки и загрузки", "sub"))
        for key, placeholder, val in [
            ("private", "Private repository", self.private_repo),
            ("public", "Public repository", self.public_repo),
            ("token", "GitHub token", self.github_token),
            ("catalog", "URL catalog.json", self.catalog_url),
        ]:
            edit = QLineEdit(val)
            edit.setPlaceholderText(placeholder)
            if key == "token":
                edit.setEchoMode(QLineEdit.Password)
            setattr(self, "inp_" + key, edit)
            group.addWidget(edit)
        group.addWidget(self.button("Сохранить и обновить", self.save_github_settings))
        l.addStretch()
        l.addWidget(self.label("Wynonaha Flasher   /   ESP32", "sub"))

    def save_github_settings(self):
        self.settings["cards_repo"] = self.inp_cards.text().strip()
        self.settings["cards_branch"] = self.inp_branch.text().strip()
        super().save_github_settings()

    def edit_current_fw(self):
        from app.main import AddFirmwareDialog, FIRMWARE_DIR

        card = self.selected_fw
        if (
            not self.is_dev
            or not card
            or self.personal.path(card)
            or getattr(self, "card_editor", None) is not None
        ):
            return
        editor = AddFirmwareDialog(self, fw_data=dict(card), firmware_dir=FIRMWARE_DIR)
        self.card_editor = editor
        path = Path(FIRMWARE_DIR, "catalog.json")

        def finish(result):
            # Let Android dismiss the editor and keyboard before refreshing Qt widgets.
            QTimer.singleShot(0, lambda: self.finish_card_edit(editor, path, result))

        editor.finished.connect(finish)
        editor.open()

    def finish_card_edit(self, editor, path, accepted):
        saved = False
        try:
            if not accepted or not self.is_dev:
                return
            updated = editor.get_data()
            data = json.loads(path.read_text(encoding="utf-8"))
            cards = data["firmwares"]
            before = list(cards)
            matches = [i for i, card in enumerate(cards) if card["id"] == updated["id"]]
            if len(matches) != 1:
                raise ValueError(
                    "Карточка не найдена в локальном каталоге или ID повторяется."
                )
            cards[matches[0]] = updated
            content = json.dumps(data, ensure_ascii=False, indent=2).encode()
            output = QSaveFile(str(path))
            if (
                not output.open(QIODevice.WriteOnly)
                or output.write(content) != len(content)
                or not output.commit()
            ):
                raise OSError(output.errorString())
            saved = True
            self.selected_fw_id = updated["id"]
            if updated["name"] != editor.fw_data["name"]:
                blocked = self.search_edit.blockSignals(True)
                self.search_edit.clear()
                self.search_edit.blockSignals(blocked)
            self.load_catalog()
            ok, msg = self.sync_cards(before, cards)
            self.status_label.setText(msg if ok else "Сохранено на телефоне. " + msg)
            self.status_label.show()
            if not ok and self.inp_cards_token.text().strip():
                QMessageBox.warning(self, "Каталог", "Сохранено на телефоне. " + msg)
        except Exception as error:
            title = (
                "Сохранено на телефоне" if saved else "Не удалось сохранить карточку"
            )
            QMessageBox.warning(self, title, str(error))
        finally:
            self.card_editor = None
            editor.deleteLater()

    def sync_cards(self, before, after):
        if not self.is_dev:
            return False, "Требуется режим администратора."
        current = {item["id"]: item for item in after}
        if len(current) > len(before):
            return False, "Новая карточка сохранена локально."
        for item in before:
            key = item["id"]
            new = current.get(key)
            if item != new:
                base = self.pending_cards.get(key, [item])[0]
                if new == base:
                    self.pending_cards.pop(key, None)
                else:
                    self.pending_cards[key] = [base, new]
        self.save_settings()
        result = send_cards(self)
        self.save_settings()
        return result

    def retry_cards(self):
        if not self.is_dev:
            return
        ok, message = send_cards(self)
        self.save_settings()
        (QMessageBox.information if ok else QMessageBox.warning)(
            self, "GitHub", message
        )

    def attach_role_pages(self):
        # Keep the settings widget alive across keyboard and role changes.
        self.inp_token.setText(self.github_token)
        if self.role_pages:
            for page, title in self.role_pages:
                self.tabs.addTab(page, title)
            self.role_pages.clear()
        else:
            self.create_admin_tab()
            self.tabs.addTab(QWidget(), "Кастом")
        self.admin_tab_index = 4
        self.custom_tab_index = 5

    def toggle_admin_mode(self):
        from app.main import ADMIN_FLAG_FILE

        if self.busy:
            return
        self.go(0)
        self.is_dev = not self.is_dev
        if self.is_dev:
            self.attach_role_pages()
        else:
            self.inp_cards_token.clear()
            self.inp_token.clear()
            self.stop_custom_monitor()
            for i in (self.admin_tab_index, self.custom_tab_index):
                self.role_pages.append((self.tabs.widget(i), self.tabs.tabText(i)))
            for i in (self.custom_tab_index, self.admin_tab_index):
                self.tabs.removeTab(i)
            self.admin_tab_index = self.custom_tab_index = -1
        self.admin_settings.setVisible(self.is_dev)
        self.apply_language()
        self._update_theme_buttons()
        self.load_catalog()
        self.go(self.admin_tab_index if self.is_dev else 0)
        try:
            if self.is_dev:
                Path(ADMIN_FLAG_FILE).write_text("admin", encoding="utf-8")
            else:
                Path(ADMIN_FLAG_FILE).unlink(missing_ok=True)
        except OSError:
            self.status_label.setText(
                self.text_for("Режим не сохранён", "Mode not saved")
            )

    def apply_language(self):
        tr = self.text_for
        self.heading.setText("Wynonaha")
        self.search_edit.setPlaceholderText(tr("Поиск прошивки", "Search firmware"))
        self.filters.setAccessibleName(tr("Фильтры", "Filters"))
        self.add_bin.setText(tr("+  Добавить BIN", "+  Add BIN"))
        self.personal_note.setText(
            tr(
                "Личные файлы хранятся только на этом устройстве. После удаления приложения копии исчезнут.",
                "Private files stay on this device. Uninstalling the app removes the copies.",
            )
        )
        for b, s in zip(
            self.segments, tr(["Все", "Избранное", "Мои"], ["All", "Favorites", "Mine"])
        ):
            b.setText(s)
        for b, s in zip(
            self.nav,
            tr(
                ["Прошивки", "Монитор", "Настройки"],
                ["Firmware", "Monitor", "Settings"],
            ),
        ):
            b.setText(s)
        self.filter_title.setText(tr("Фильтры", "Filters"))
        self.local_only.setText(tr("Только локальные BIN", "Local BIN files only"))
        for b, s in zip(
            self.field_names,
            tr(["Тип", "Чип", "Плата", "PSRAM"], ["Type", "Chip", "Board", "PSRAM"]),
        ):
            b.setText(s)
        self.reset.setText(tr("Сбросить", "Reset"))
        self.apply.setText(tr("Применить", "Apply"))
        self.back.setText(tr("Каталог", "Catalog"))
        self.btn_flash.setText(tr("Прошить", "Flash"))
        self.btn_erase.setText(tr("Стереть", "Erase"))
        self._log_toggle.setText(tr("Журнал операции", "Operation log"))
        self.monitor_title.setText(tr("Монитор", "Monitor"))
        self.monitor_modes[1].setText(tr("Экран", "Screen"))
        self.monitor_modes[2].setText(tr("Логи", "Logs"))
        self.wifi_note.setText(
            tr(
                "Включите веб-интерфейс платы и подключите телефон к её Wi-Fi или к той же сети. Введите адрес платы.",
                "Enable the board web interface and join its Wi-Fi or the same network. Enter the board address.",
            )
        )
        self.wifi_open.setText(tr("Открыть веб-интерфейс", "Open web interface"))
        self.wifi_address.setAccessibleName(tr("Адрес платы", "Board address"))
        if self.last_frame is None:
            self.display.setText(self.frame_hint())
        self.btn_refresh.setText(tr("Обновить", "Refresh"))
        self.baud.setAccessibleName(tr("Скорость порта", "Baud rate"))
        self.port_combo.setAccessibleName(tr("Порт USB", "USB port"))
        self.follow.setText(tr("Авто", "Follow"))
        self.export_log.setAccessibleName(tr("Сохранить журнал", "Save log"))
        self.copy_log.setText(tr("Копировать", "Copy"))
        self.clear_log.setText(tr("Очистить", "Clear"))
        self.input_field.setPlaceholderText(tr("Команда", "Command"))
        self.btn_send.setAccessibleName(tr("Отправить", "Send"))
        self.settings_title.setText(tr("Настройки", "Settings"))
        self._lbl_theme.setText(tr("Оформление", "Appearance"))
        self._b_dark.setText(tr("Тёмная", "Dark"))
        self._b_light.setText(tr("Светлая", "Light"))
        self._lbl_lang.setText(tr("Язык интерфейса", "Language"))
        self._btn_ru.setChecked(self.lang == "ru")
        self._btn_en.setChecked(self.lang == "en")
        self._btn_ur.setChecked(self.lang == "ur")
        self.input_field.setFixedHeight(60 if self.lang == "ur" else 48)
        if self.is_dev:
            self.drafts_link.setText(tr("Управление каталогом", "Drafts"))
            self.builder_link.setText(tr("Конструктор", "Builder"))
            self.sign_out.setText(tr("Выйти из админ-режима", "Sign out"))
        self.localize_filters()
        if hasattr(self, "detected_chips"):
            self.load_catalog()

        self.guide.setText(
            tr(
                "Подключите ESP32 кабелем USB OTG с передачей данных. Проверьте модель платы и объём памяти перед записью. Сохраните нужные данные заранее.",
                "Connect your ESP32 via a USB OTG data cable. Check the board and memory before flashing. Back up your data first.",
            )
        )
        self.update_flash_button()
        self.heading.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)

    def localize_filters(self):
        choices = {
            "Все": "All",
            "Обычная": "Standard",
            "Без PSRAM": "No PSRAM",
            "Прочее": "Other",
            "Компаньон": "Companion",
            "Медиостанция": "Media station",
        }
        for combo in self.fields:
            for i in range(combo.count()):
                raw = combo.itemData(i) or combo.itemText(i)
                combo.setItemData(i, raw)
                combo.setItemText(i, self.text_for(raw, choices.get(raw, raw)))

    def set_theme(self, name):
        self.apply_theme(name)
        self.save_settings()
        self._update_theme_buttons()
        t = self.T
        dark = name == "dark"
        t.update(
            window_bg="#10121b" if dark else "#fbfcff",
            button_bg="#202536" if dark else "#edf1f8",
            muted="#a5b3c5" if dark else "#526476",
            nav_active_bg="#28395b" if dark else "#e2edff",
            nav_active_fg="#a4ccff" if dark else "#2054a3",
        )
        QApplication.instance().setStyleSheet("""
        QWidget {font-size:15px;color:%(text)s;}
        QMainWindow,QDialog,QTabWidget::pane,QScrollArea,QScrollArea>QWidget>QWidget {background:%(window_bg)s;border:0;}
        QTabWidget::pane {top:0;}
        #bar,#sheet {background:%(nav_bg)s;border-top:1px solid %(border)s;}
        #shade {background:rgba(0,5,15,145);}
        #title {font-size:22px;font-weight:700;}
        #brand {background:%(nav_active_bg)s;border-radius:13px;}
        #count {color:%(nav_active_fg)s;background:%(nav_active_bg)s;border-radius:9px;padding:5px 11px;font-weight:600;}
        #photo {background:#f8fafc;border-radius:12px;padding:6px;}
        #caption {font-size:13px;color:%(muted)s;}
        #segment {font-weight:500;}
        #sub {color:%(muted)s;font-size:14px;}
        #accent {color:%(nav_active_fg)s;font-weight:600;}
        #info {background:%(button_bg)s;padding:14px;border-radius:12px;}
        QPushButton,QLineEdit,QComboBox,QTextEdit,#bar QToolButton {background:%(button_bg)s;border:1px solid transparent;border-radius:10px;padding:0 9px;min-height:46px;}
        QComboBox::drop-down {border:0;}
        QComboBox QAbstractItemView::item {min-height:44px;}
        QLineEdit:focus,QTextEdit:focus {border-color:%(nav_active_fg)s;}
        QTextEdit {padding:6px;min-height:0;}
        QListWidget {border:0;background:transparent;outline:0;}
         #bar QToolButton,#segment,#quiet {background:transparent;font-size:14px;padding:0 5px;}
        #bar QToolButton {font-size:13px;min-height:52px;}
        QPushButton:checked,#bar QToolButton:checked,#segment:checked {color:%(nav_active_fg)s;background:%(nav_active_bg)s;font-weight:600;}
        #primary {background:#235ec9;color:white;font-weight:600;}
        #danger {color:%(error)s;}
        QPushButton:pressed,#primary:pressed,#quiet:pressed,#segment:pressed,#bar QToolButton:pressed {background:%(selection)s;}
        QPushButton:disabled,#primary:disabled,#danger:disabled {background:%(button_bg)s;color:%(muted)s;}
        #console {background:%(monitor_bg)s;color:%(monitor_fg)s;font-family:monospace;font-size:14px;}
        QScrollBar:vertical {width:4px;background:transparent;}
        QScrollBar::handle:vertical {background:%(border)s;border-radius:2px;}
        QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
        """ % dict(t, error="#ff9e97" if dark else "#a32728"))
        logo = QPixmap(str(Path(__file__).with_name("icon.png")))
        ratio = self.brand.devicePixelRatioF()
        mark = QPixmap(round(44 * ratio), round(44 * ratio))
        mark.setDevicePixelRatio(ratio)
        mark.fill(Qt.transparent)
        painter = QPainter(mark)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        clip = QPainterPath()
        clip.addRoundedRect(0, 0, 44, 44, 13, 13)
        painter.setClipPath(clip)
        painter.drawPixmap(QRect(0, 0, 44, 44), logo)
        painter.end()
        self.brand.setPixmap(mark)
        self.brand.setAccessibleName("Wynonaha")
        self.search_icon.setIcon(icon("search", t["muted"]))
        self.filters.setIcon(icon("filter", t["text"]))
        self.btn_send.setIcon(icon("send", "white"))
        self.btn_flash.setIcon(icon("bolt", "white"))
        self.back.setIcon(icon("back", t["text"]))
        self.stars = [icon("star", t["muted"]), icon("star", "#dc9018")]
        if self.selected_fw:
            self.btn_fav.setIcon(self.stars[self.selected_fw_id in self.favorites])
        self.sync_nav()

    def sync_nav(self):
        for i, b, key in zip([0, 2, 3], self.nav, ["layers", "terminal", "settings"]):
            active = min(self.tabs.currentIndex(), 3) == i or (
                i == 0 and self.tabs.currentIndex() == 1
            )
            b.setChecked(active)
            b.setIcon(icon(key, self.T["nav_active_fg" if active else "muted"]))

    def showEvent(self, event):
        super().showEvent(event)
        handle = self.windowHandle()
        if (
            handle
            and hasattr(handle, "safeAreaMarginsChanged")
            and not hasattr(self, "safe_handle")
        ):
            self.safe_handle = handle
            handle.safeAreaMarginsChanged.connect(self.safe_insets)
            self.safe_insets()

    def safe_insets(self, *args):
        self.setContentsMargins(self.safe_handle.safeAreaMargins())

    def fit_controls(self):
        # Keep the command field above the IME and the catalog accessible in landscape.
        compact = self.height() < 470 or QApplication.inputMethod().isVisible()
        self.bar.setVisible(
            self.tabs.currentIndex() != 1 and not QApplication.inputMethod().isVisible()
        )
        if compact != self.pad_compact:
            self.pad_compact = compact
            places = [(1, 0), (0, 1), (1, 1), (2, 1), (1, 2), (2, 2)]
            for i, button in enumerate(self.pad_buttons.values()):
                self.pad.removeWidget(button)
                self.pad.addWidget(button, *((0, i) if compact else places[i]))
        self.monitor_title.setVisible(not compact)
        self.wifi_note.setVisible(not compact)
        for mode in self.monitor_modes:
            mode.setVisible(not QApplication.inputMethod().isVisible())
        self.monitor_status.setVisible(not compact)
        if hasattr(self, "admin_hint") and self.is_dev:
            self.admin_hint.setVisible(not compact)
        writing = compact and self.input_field.hasFocus()
        for b in (self.clear_log, self.copy_log, self.export_log, self.follow):
            b.setVisible(not compact or (self.height() >= 420 and not writing))
        for b in (self.btn_refresh, self.connect_button, self.baud, self.port_combo):
            b.setVisible(not writing)
        if writing:
            self.monitor_status.hide()
        for b in [self.heading, self.brand, self.catalog_caption]:
            b.setVisible(not compact)
        for b in self.segments:
            b.setVisible(not compact or not self.search_edit.hasFocus())

    def go(self, i):
        if self.busy:
            return
        QApplication.inputMethod().hide()
        if i >= 4 and not self.is_dev:
            return
        if self.is_dev and i == self.custom_tab_index and not self.builder_ready:
            placeholder = self.tabs.widget(i)
            self.tabs.removeTab(i)
            placeholder.deleteLater()
            self.create_custom_tab()
            self.custom_monitor_status.hide()
            self.builder_ready = True
        if self.builder_ready:
            if i == self.custom_tab_index and self.is_dev:
                self.preview_timer.start()
            else:
                self.preview_timer.stop()
        if i != 2 and self.pending_usb is not None:
            self.cancel_monitor_permission()
            self.update_flash_button()
        self.tabs.setCurrentIndex(i)
        self.fit_controls()
        self.sync_nav()
        if i == 1:
            self.detail_scroll.verticalScrollBar().setValue(0)

    def handle_back_key(self):
        if self.busy or self.import_job is not None:
            return True
        if QApplication.inputMethod().isVisible():
            QApplication.inputMethod().hide()
        elif self.overlay.isVisible():
            self.cancel_filters()
        elif self.tabs.currentIndex():
            self.go(3 if self.tabs.currentIndex() > 3 else 0)
        elif self.search_edit.text():
            self.search_edit.clear()
        elif self.section_filter.currentIndex():
            self.section(0)
        elif getattr(self, "exit_pending", False):
            self.close()
        else:
            self.exit_pending = True
            self.heading.setText(
                self.text_for("Ещё раз для выхода", "Back again to exit")
            )
            QTimer.singleShot(2000, self.reset_exit)
        return True

    def reset_exit(self):
        self.exit_pending = False
        self.heading.setText("Wynonaha")

    def eventFilter(self, obj, e):
        if (
            hasattr(self, "overlay")
            and self.isVisible()
            and not QApplication.activeModalWidget()
            and not QApplication.activePopupWidget()
        ):
            self.track_edge(e)
        if (
            e.type() == QEvent.KeyPress
            and e.key() in (Qt.Key_Back, Qt.Key_Escape)
            and not e.isAutoRepeat()
            and QApplication.activeModalWidget() is None
            and QApplication.activePopupWidget() is None
        ):
            return self.handle_back_key()
        if obj is getattr(self, "brand", None) and hasattr(self, "admin_hold"):
            if e.type() == QEvent.MouseButtonPress and e.button() == Qt.LeftButton:
                self.admin_hold.start()
            elif e.type() in (
                QEvent.MouseButtonRelease,
                QEvent.Leave,
                QEvent.Hide,
                QEvent.TouchCancel,
            ):
                self.admin_hold.stop()
        return super().eventFilter(obj, e)

    def on_remote_loaded(self, firmwares):
        super().on_remote_loaded(firmwares)
        self.network_note.setVisible(firmwares is None)
        self.network_note.setText(
            self.text_for(
                "Нет связи с каталогом. Показаны сохранённые данные.",
                "Catalog offline. Showing cached data.",
            )
        )

    def load_catalog(self):
        self.catalog_list.scroller.stop()
        super().load_catalog()
        self.localize_filters()
        n = self.catalog_list.count()
        self.catalog_caption.setText(str(n))
        self.empty.setText(
            self.text_for("Ничего не найдено", "No matches")
            if self.search_edit.text()
            else self.text_for("В разделе пока нет прошивок", "No firmware here yet")
        )
        self.empty.setVisible(
            not n
            and (self.section_filter.currentIndex() != 2 or bool(self.personal.items))
        )
        self.filters.setChecked(
            self.local_only.isChecked()
            or any(b.currentIndex() > 0 for b in self.fields)
        )
        if not n and self.tabs.currentIndex() == 1:
            self.go(0)

    def on_firmware_selected(self, current, previous):
        super().on_firmware_selected(current, previous)
        if current is None:
            return
        fw = self.selected_fw
        tr = self.text_for
        self.card_title.setText(fw.get("name", ""))
        self.card_author.setText(
            "   ·   ".join(
                filter(
                    None,
                    [
                        fw.get("chip"),
                        version(fw),
                        fw.get("author"),
                    ],
                )
            )
        )
        file, title, display, reference = catalog_info.board(fw)
        self.photo.setVisible(bool(file))
        self.photo_caption.setVisible(bool(file))
        if file:
            image = board_image(file)
            if image.isNull():
                self.photo.hide()
                self.photo_caption.hide()
            else:
                self.photo.setPixmap(
                    image.scaled(236, 136, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
                kind = (
                    tr("Пример платы", "Reference board")
                    if reference
                    else tr("Плата", "Board")
                )
                self.photo_caption.setText(kind + " · " + title)
        desc, modules = catalog_info.details(fw, self.lang)
        self.card_desc.setText(desc.replace("\t", "   "))
        self.card_desc.setLayoutDirection(
            Qt.LeftToRight if desc.isascii() else self.layoutDirection()
        )
        self.card_modules.setText(
            tr("Модули", "Modules")
            + "   "
            + (modules or tr("Не указаны", "Not specified"))
        )
        self.card_desc.setVisible(bool(self.card_desc.text()))
        self.card_modules.setVisible(bool(self.card_modules.text()))
        self.info.setText(
            "\n\n".join(
                f"{key}    {val}"
                for key, val in [
                    (tr("Плата", "Board"), fw.get("board") or fw.get("chip")),
                    ("Flash", fw.get("flash_size") or fw.get("flash")),
                    (
                        "PSRAM",
                        (
                            self.text_for("Без PSRAM", "No PSRAM")
                            if fw.get("psram") == "Без PSRAM"
                            else fw.get("psram")
                        ),
                    ),
                    (
                        tr("Формат", "Form"),
                        (
                            tr("Обычная", "Standard")
                            if fw.get("form_factor") == "Обычная"
                            else fw.get("form_factor")
                        ),
                    ),
                ]
                if val
            )
        )
        private = bool(self.personal.path(fw))
        project = usb_erase.match(fw, self.personal)
        if project not in (usb_erase.DEMO, usb_erase.STOPWATCH):
            project = None
        self.save_copy.setText(tr("Сохранить в «Мои»", "Save to Mine"))
        self.save_copy.setVisible(bool(project and not private))
        if private or project:
            for button in (
                self.btn_to_draft,
                self.btn_del_selected,
                self.btn_edit_selected,
            ):
                button.hide()
            self.card_modules.hide()
            if private and not fw.get("merged"):
                self.card_desc.setText(
                    tr(
                        "Файл сохранён. Для записи с адреса 0 нужен объединённый образ ESP32 с загрузчиком и таблицей разделов.",
                        "File saved. Flashing at offset 0 requires a merged ESP32 image with a bootloader and partition table.",
                    )
                )
                self.card_desc.show()
        self.btn_del_user.setText(
            tr("Удалить копию", "Remove copy") if private else "Удалить сборку"
        )
        self.btn_del_user.setEnabled(not self.busy)
        self.btn_del_user.setVisible(
            private or (self.is_dev and bool(fw.get("custom")))
        )
        self.btn_fav.setText(
            tr("В избранном", "Saved")
            if self.selected_fw_id in self.favorites
            else tr("В избранное", "Save")
        )
        self.btn_fav.setIcon(self.stars[self.selected_fw_id in self.favorites])
        self.source.setText(self.firmware_source(fw))
        if project == usb_erase.STOPWATCH:
            self.source.setText(
                tr(
                    "Секундомер в «Логах». BOOT — старт или пауза. Удерживайте 1 с для сброса.",
                    "Stopwatch in Logs. Tap BOOT to start or pause. Hold for 1 s to reset.",
                )
            )
        elif project == usb_erase.DEMO:
            self.source.setText(
                tr(
                    "Встроенная диагностика · время работы и свободная память в «Логах».",
                    "Built-in diagnostics · uptime and free RAM in Logs.",
                )
            )
        if project and private:
            self.source.setText(project["name"] + " · " + self.source.text())
        if not self.busy:
            self.status_label.hide()
        if current.toolTip() and self.selected_port:
            self.source.setText(
                self.source.text() + "\n" + current.toolTip().split(" Если")[0]
            )
        self.update_flash_button()

    def update_flash_button(self):
        ready = bool(
            self.selected_port
            and not self.busy
            and not any(d.isRunning() for d in getattr(self, "detectors", []))
        )
        self.btn_flash.setEnabled(self.flash_click_ready())
        self.btn_erase.setEnabled(ready)
        self.btn_refresh.setEnabled(
            not self.busy
            and not any(d.isRunning() for d in getattr(self, "detectors", []))
        )
        self.connect_button.setEnabled(ready)
        self.connect_button.setText(
            self.text_for("Отключить", "Disconnect")
            if getattr(self, "monitor_worker", None)
            else self.text_for("Подключить", "Connect")
        )
        self.btn_send.setEnabled(bool(ready and getattr(self, "monitor_worker", None)))
        if not self.selected_port:
            if self.port_combo.count() and self.port_combo.itemData(0) is None:
                self.port_combo.setItemText(
                    0, self.text_for("Нет порта USB", "No USB port")
                )
            self.chip_label.setText(
                self.text_for(
                    "Подключите ESP32 через USB OTG", "Connect ESP32 via USB OTG"
                )
            )
            self.monitor_status.setText(self.chip_label.text())

        if self.host_usb:
            self.usb_status()

    def monitor_finished(self):
        worker = self.monitor_worker
        if worker is not None and self.sender() is worker:
            self.usb_failed = worker.open_error or 1
            self.monitor_worker = None
            self.monitor_status.setText(
                self.text_for(
                    "Порт недоступен. Проверьте разрешения USB.",
                    "Check USB permissions.",
                )
            )
            self.update_flash_button()

    def switch_monitor(self):
        if self.host_usb:
            if self.pending_usb is not None:
                self.cancel_monitor_permission()
                self.update_flash_button()
            elif self.monitor_worker:
                self.stop_monitor()
                self.update_flash_button()
            else:
                self.connect_usb()
            return
        self.monitor_enabled = not bool(self.monitor_worker)
        if self.monitor_enabled:
            self.ensure_monitor()
        else:
            self.stop_monitor()
        self.update_flash_button()

    def speed_changed(self, speed):
        self.settings["baud"] = speed
        self.save_settings()
        if self.host_usb:
            if self.monitor_worker:
                self.stop_monitor()
                self.connect_usb()
            return
        self.stop_monitor()
        self.ensure_monitor()

    def log_position_changed(self, value):
        if (
            not self.appending_log
            and value < self.monitor_log.verticalScrollBar().maximum() - 3
        ):
            self.follow.setChecked(False)

    def resume_log(self, enabled):
        if enabled:
            QScroller.scroller(self.monitor_log.viewport()).stop()
            bar = self.monitor_log.verticalScrollBar()
            bar.setValue(bar.maximum())

    def append_line(self, text):
        bar = self.monitor_log.verticalScrollBar()
        pos = bar.value()
        self.appending_log = True
        try:
            cursor = self.monitor_log.textCursor()
            cursor.movePosition(cursor.MoveOperation.End)
            cursor.insertText(text + "\n")
            bar.setValue(bar.maximum() if self.follow.isChecked() else pos)
        finally:
            self.appending_log = False

    def ensure_monitor(self):
        if (
            not self.busy
            and self.monitor_enabled
            and self.tabs.currentIndex() != self.custom_tab_index
        ):
            super().ensure_monitor()
        self.update_flash_button()

    def scan_host(self):
        if not self.usb_scan.isRunning():
            self.usb_scan.start()

    def scan_result(self, state):
        try:
            if not state:
                raise ValueError
            devices = sorted(state["devices"], key=lambda d: (not d["driver"], d["id"]))
            self.host_error = (
                ""
                if state["host"]
                else self.text_for("USB Host не поддерживается", "USB Host unavailable")
            )
        except (OSError, ValueError, KeyError):
            # A failed bridge request is not a USB detach event.
            self.host_error = self.text_for("Ошибка поиска USB", "USB scan failed")
            self.monitor_status.setText(self.host_error)
            return
        if devices != self.usb_devices:
            previous = self.port_combo.currentData()
            self.usb_devices = devices
            self.port_combo.blockSignals(True)
            self.port_combo.clear()
            for device in devices:
                self.port_combo.addItem(android_usb.label(device), device["id"])
            if not devices:
                self.port_combo.addItem("USB", None)
            self.port_combo.setCurrentIndex(max(0, self.port_combo.findData(previous)))
            self.port_combo.setEnabled(bool(devices))
            self.port_combo.blockSignals(False)
            if previous != self.port_combo.currentData():
                self.stop_monitor()
                self.usb_failed = 0
        self.update_flash_button()
        d = self.usb_device()
        if self.pending_action:
            device, fw, project = self.pending_action
            if (
                not d
                or d["id"] != device
                or fw != self.selected_fw
                or not self.permission_timer.isActive()
                or self.tabs.currentIndex() != 1
            ):
                self.pending_action = None
                self.update_flash_button()
            elif d["access"]:
                self.pending_action = None
                self.usb_action(project)
                return

    def cancel_monitor_permission(self):
        self.monitor_permission.stop()
        self.pending_usb = None

    def check_monitor_permission(self):
        d = self.usb_device()
        if (
            not d
            or self.pending_usb != d["id"]
            or self.busy
            or self.tabs.currentIndex() != 2
            or not self.permission_timer.isActive()
        ):
            self.cancel_monitor_permission()
            self.update_flash_button()
        elif d["access"]:
            self.cancel_monitor_permission()
            self.connect_usb()
        else:
            self.scan_host()

    def usb_device(self):
        return next(
            (
                d
                for d in self.usb_devices or []
                if d["id"] == self.port_combo.currentData()
            ),
            None,
        )

    def usb_status(self):
        tr = self.text_for
        d = self.usb_device()
        self.baud.setEnabled(not d or (d["vid"], d["pid"]) != (0x303A, 0x1001))
        worker = getattr(self, "monitor_worker", None)
        if not d:
            message = self.host_error or tr(
                "USB не найден. Проверьте OTG и кабель передачи данных.",
                "No USB device. Check OTG and the data cable.",
            )
        elif not d["driver"]:
            message = tr(
                "USB найден. Нет драйвера порта.", "USB detected. No serial driver."
            )
        elif self.pending_usb is not None:
            message = tr(
                "Ожидание разрешения Android на USB…",
                "Waiting for Android USB permission…",
            )
        elif not d["access"]:
            message = tr(
                "Нажмите «Подключить» и разрешите доступ к USB.",
                "Tap Connect and allow USB access.",
            )
        elif self.usb_failed == 2:
            message = tr(
                "Android не открыл USB-устройство.",
                "Android could not open the USB device.",
            )
        elif self.usb_failed == 3:
            message = tr(
                "Порт не открылся. Закройте другие USB-приложения.",
                "Port unavailable. Close other USB apps.",
            )
        elif self.usb_failed:
            message = tr(
                "Не удалось открыть порт. Переподключите устройство.",
                "Cannot open port. Reconnect device.",
            )
        elif worker:
            message = (
                tr("Подключено", "Connected")
                if worker.connected
                else tr("Подключение…", "Connecting…")
            )
        else:
            message = tr("USB доступен", "USB available")
        self.monitor_status.setText(message)
        erase = usb_erase.supported(d)
        self.btn_erase.setEnabled(erase and not self.busy and not self.pending_action)
        self.btn_flash.setEnabled(self.flash_click_ready())
        self.chip_label.setText(
            android_usb.label(d)
            + " · "
            + (
                tr("Совместимость проверяется при запуске", "Compatibility checked on start")
                if erase
                else tr(
                    "Запись и стирание недоступны", "Writing and erasing unavailable"
                )
            )
            if d
            else message
        )
        if self.pending_usb is not None:
            self.connect_button.setText(tr("Отмена", "Cancel"))
            self.btn_refresh.setEnabled(False)
        self.connect_button.setEnabled(bool(d and d["driver"] and not self.busy))
        self.btn_send.setEnabled(bool(worker and worker.connected))

    def connect_usb(self):
        d = self.usb_device()
        if not d or not d["driver"] or self.busy or self.monitor_worker:
            return
        self.usb_failed = 0
        if not d["access"]:
            try:
                android_usb.request_access(d["id"])
                self.pending_usb = d["id"]
                self.permission_timer.start(30000)
                self.monitor_permission.start()
                self.update_flash_button()
            except OSError:
                self.monitor_status.setText(
                    self.text_for("Нет доступа к USB", "USB access denied")
                )
            return
        self.pending_usb = None
        worker = android_usb.Monitor(d["id"], int(self.baud.currentText()))
        worker.set_viewing(self.monitor_modes[1].isChecked())
        self.monitor_worker = worker
        worker.new_line.connect(self.append_line)
        worker.opened.connect(self.update_flash_button)
        worker.finished.connect(self.monitor_finished)
        worker.start()
        self.update_flash_button()

    def refresh_ports(self):
        if self.host_usb:
            # Refresh only enumerates devices. It never writes to the serial port.
            if self.pending_usb is None and not self.pending_action and not self.busy:
                self.scan_host()
            return
        if self.busy or any(d.isRunning() for d in self.detectors):
            return
        try:
            super().refresh_ports()
        except (OSError, PermissionError) as error:
            self.port_combo.blockSignals(False)
            self.selected_port = None
            self.update_flash_button()
            self.monitor_status.setText(str(error))
            self.chip_label.setText(
                self.text_for("Нет доступа к USB", "USB access denied")
            )

    def auto_scan_ports(self):
        if self.host_usb:
            self.scan_host()
            return
        if not self.busy and not any(d.isRunning() for d in self.detectors):
            try:
                super().auto_scan_ports()
            except OSError:
                self.refresh_ports()

    def on_port_combo_changed(self, idx):
        if self.host_usb:
            self.cancel_monitor_permission()
            self.usb_failed = 0
            self.stop_monitor()
            self.update_flash_button()
            return
        self.detected_chips.pop(self.port_combo.itemData(idx), None)
        self.chip_label.setText(self.port_combo.currentText())
        super().on_port_combo_changed(idx)
        self.update_flash_button()

    def closeEvent(self, event):
        if (
            self.busy
            or self.import_job is not None
            or any(d.isRunning() for d in self.detectors)
            or (self.net_loader and self.net_loader.isRunning())
        ):
            event.ignore()
            return
        self.cancel_monitor_permission()
        self._auto_scan_timer.stop()
        self.usb_scan.wait()
        super().closeEvent(event)

    def on_erase_done(self, success):
        super().on_erase_done(success)
        self.status_label.setText(
            self.text_for("Память стёрта", "Memory erased")
            if success
            else self.text_for("Ошибка стирания", "Erase failed")
        )

    def on_flash_progress(self, text, pct):
        if text.startswith("Скачивание"):
            text = self.text_for(text, "Downloading…")
        elif text.startswith("Стирание"):
            text = self.text_for(text, "Erase in progress…")
        elif text.startswith("Запись"):
            text = text.replace("Запись", self.text_for("Запись", "Writing"))
        super().on_flash_progress(text, pct)

    def on_flash_done(self, success):
        super().on_flash_done(success)
        self.status_label.setText(
            self.text_for("Готово!", "Done")
            if success
            else self.text_for(
                "Ошибка прошивки. Откройте журнал операции.", "Flash failed. See log."
            )
        )
        if not success:
            self._log_toggle.setChecked(True)
            QTimer.singleShot(0, self.scroll_log)

    def scroll_log(self):
        self.detail_scroll.ensureWidgetVisible(self.flash_log)

    def operation(self, action):
        if self.busy or any(d.isRunning() for d in self.detectors):
            return
        self.busy = True
        self.cancel_monitor_permission()
        self._auto_scan_timer.stop()
        self.usb_scan.wait()
        self.update_flash_button()
        self.bar.setEnabled(False)
        self.back.setEnabled(False)
        for b in [
            self.btn_edit_selected,
            self.btn_del_selected,
            self.btn_del_user,
            self.btn_to_draft,
        ]:
            b.setEnabled(False)
        self.save_copy.setEnabled(False)
        self.btn_fav.setEnabled(False)
        old = getattr(self, "flash_worker", None)
        try:
            action()
        finally:
            worker = getattr(self, "flash_worker", None)
            if worker is old:
                self.unlock()
            else:
                self.tabs.setCurrentIndex(1)
                self.bar.hide()
                self.status_label.show()
                self.status_label.setText(self.text_for("Подготовка…", "Preparing…"))

    def unlock(self):
        self.busy = False
        self.bar.setEnabled(True)
        self.back.setEnabled(True)
        for b in [
            self.btn_edit_selected,
            self.btn_del_selected,
            self.btn_del_user,
            self.btn_to_draft,
        ]:
            b.setEnabled(True)
        self.save_copy.setEnabled(True)
        self.btn_fav.setEnabled(True)
        self.btn_flash.setStyleSheet("")
        self.btn_flash.setText(self.text_for("Прошить", "Flash"))
        self.btn_erase.setText(self.text_for("Стереть", "Erase"))
        self._auto_scan_timer.start()
        self.update_flash_button()

    def flash_click_ready(self):
        # The button is an invitation to start the preflight, not a promise
        # that the selected file can be written to the connected board.
        return bool(
            self.selected_fw
            and not self.busy
            and not self.import_job
            and not self.pending_action
        )

    def flash_unavailable(self, message):
        self.status_label.setText(message)
        self.status_label.show()
        self.flash_log.append(message)
        QMessageBox.warning(
            self, self.text_for("Прошивка недоступна", "Cannot flash"), message
        )

    def do_flash(self):
        if not self.flash_click_ready():
            return
        tr = self.text_for
        if any(d.isRunning() for d in getattr(self, "detectors", [])):
            self.flash_unavailable(tr(
                "Дождитесь окончания определения устройства.",
                "Wait for device detection to finish.",
            ))
            return
        if self.host_usb:
            device = self.usb_device()
            if not device:
                self.flash_unavailable(tr(
                    "Подключите ESP32 через USB OTG.",
                    "Connect ESP32 via USB OTG.",
                ))
                return
            if not usb_erase.supported(device):
                self.flash_unavailable(tr(
                    "Этот USB-интерфейс пока не поддерживает запись в Android-версии.",
                    "This USB interface does not support writing in the Android build yet.",
                ))
                return
            project = usb_erase.match(self.selected_fw, self.personal)
            if project is None:
                self.flash_unavailable(tr(
                    "Этот BIN пока не поддерживается USB-загрузчиком Android. "
                    "Память платы не изменена.",
                    "This BIN is not yet supported by the Android USB writer. "
                    "Board memory has not been changed.",
                ))
                return
            self.usb_action(project)
            return
        if not self.selected_port:
            self.flash_unavailable(tr(
                "Подключите ESP32 через USB OTG.",
                "Connect ESP32 via USB OTG.",
            ))
            return
        if not self.available:
            self.flash_unavailable(tr(
                "Нет доступного образа для записи. Проверьте файл и источник прошивки.",
                "No supported image is available. Check the firmware file and source.",
            ))
            return
        self.operation(super().do_flash)

    def do_erase(self):
        if not self.host_usb:
            self.operation(super().do_erase)
            return
        self.usb_action(None)

    def usb_action(self, project):
        self.pending_action = None
        fw = self.selected_fw
        d = self.usb_device()
        if self.busy or self.import_job or not usb_erase.supported(d):
            return
        if not d["access"]:
            self.cancel_monitor_permission()
            try:
                android_usb.request_access(d["id"])
                self.pending_action = (d["id"], fw, project)
                self.permission_timer.start(30000)
                self.update_flash_button()
                text = self.text_for("Разрешите доступ к USB.", "Allow USB access.")
            except OSError:
                text = self.text_for("Нет доступа к USB", "USB access denied")
            self.status_label.setText(text)
            self.status_label.show()
            return
        if (
            self.confirm_board_action(project) != QMessageBox.Yes
            or self.usb_device() != d
            or self.selected_fw != fw
        ):
            return
        local = self.personal.path(fw) if project else None
        if project is not None and local is None:
            from app import catalog_info
            from app.main import FIRMWARE_DIR
            candidate = Path(FIRMWARE_DIR, catalog_info.local_name(fw))
            if candidate.is_file():
                local = candidate
            else:
                self.status_label.setText(
                    self.text_for(
                        "Файл прошивки не найден на устройстве. Добавьте BIN в «Мои» или скачайте его из каталога.",
                        "Firmware file not found on device. Add the BIN to Mine or download it from the catalog.",
                    )
                )
                self.status_label.show()
                return
        self.operation(lambda: self.start_usb_erase(d["id"], project, local))

    def start_usb_erase(self, device, project, local):
        self.pending_usb = None
        self.stop_monitor()
        self.flash_log.clear()
        self.flash_worker = usb_erase.S3Erase(device, project, local)
        self.flash_worker.stage.connect(self.erase_stage)
        self.flash_worker.finished.connect(self.finish_usb_erase)
        self.flash_worker.start()

    def erase_stage(self, stage):
        self.status_label.setText(
            stage if stage.startswith("Wynonaha") else self.text_for("Стирание…", stage)
        )

    def finish_usb_erase(self):
        job = self.flash_worker
        self.on_erase_done(job.success)
        if job.success and job.project:
            self.status_label.setText(
                self.text_for(
                    "Запись проверена. Нажмите RESET и откройте «Логи».",
                    "Write verified. Press RESET and open Logs.",
                )
            )
        if not job.success:
            messages = {
                usb_erase.INVALID: "Файл не прошёл проверку. Память не стёрта.",
                usb_erase.WRITE_FAILED: "Запись не подтверждена. Проверьте питание и повторите в BOOT.",
                usb_erase.BOOT: "Зажмите BOOT, нажмите RESET, отпустите BOOT и переподключите USB.",
                usb_erase.REFUSED: "Нужна ESP32-S3 без защиты в режиме загрузчика. Стирание отменено.",
                usb_erase.UNKNOWN: "Стирание не подтверждено. Проверьте USB и питание платы.",
            }
            self.status_label.setText(self.text_for(messages[job.error], job.error))
        self.flash_log.append(self.status_label.text())
        self.unlock()

    def test_draft(self):
        if self.is_dev:
            self.operation(super().test_draft)

    def confirm_board_action(self, fw):
        tr = self.text_for
        title = (
            tr("Стереть память и прошить?", "Erase memory and flash?")
            if fw
            else tr("Стереть все данные на плате?", "Erase all board data?")
        )
        target = f"{fw.get('name')} · {fw.get('chip')}\n" if fw else ""
        message = (
            target
            + (
                tr(
                    "Удерживая BOOT, нажмите RESET и отпустите BOOT. Сохраните резервную копию заранее.",
                    "Hold BOOT, tap RESET and release BOOT. Back up your data first.",
                )
                + "\n"
                if self.host_usb
                else ""
            )
            + self.chip_label.text()
            + "\n"
            + tr("Все данные на плате будут удалены.", "All board data will be erased.")
        )
        if self.lang != "ur":
            return QMessageBox.question(
                self, title, message, QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
        dialog = QMessageBox(
            QMessageBox.Warning, title, message, QMessageBox.Yes | QMessageBox.No, self
        )
        dialog.setDefaultButton(QMessageBox.No)
        dialog.button(QMessageBox.Yes).setText(UR["Yes"])
        dialog.button(QMessageBox.No).setText(UR["No"])
        return dialog.exec()

    def track_edge(self, event):
        """Fallback when the platform delivers pointers instead of a Back key."""
        kind = event.type()
        if kind in (QEvent.TouchBegin, QEvent.TouchUpdate, QEvent.TouchEnd):
            if len(event.points()) != 1:
                self.back_origin = None
                return
            point = event.points()[0].globalPosition()
        elif kind in (
            QEvent.MouseButtonPress,
            QEvent.MouseMove,
            QEvent.MouseButtonRelease,
        ):
            if event.source() != Qt.MouseEventNotSynthesized:
                return
            point = event.globalPosition()
        elif kind == QEvent.TouchCancel:
            self.back_origin = None
            return
        else:
            return
        pos = self.mapFromGlobal(point.toPoint())
        if kind in (QEvent.TouchBegin, QEvent.MouseButtonPress):
            self.back_origin = None
            if (
                self.tabs.currentIndex()
                or self.overlay.isVisible()
                or self.section_filter.currentIndex()
            ) and min(pos.x(), self.width() - pos.x()) <= 36:
                self.back_origin = pos
            return
        if self.back_origin is None:
            return
        delta = pos - self.back_origin
        dx = delta.x() if self.back_origin.x() < self.width() / 2 else -delta.x()
        if abs(delta.y()) > max(16, dx * 0.55) or dx < -12:
            self.back_origin = None
        elif kind in (QEvent.TouchEnd, QEvent.MouseButtonRelease):
            self.back_origin = None
            if dx >= max(60, min(100, self.width() // 5)):
                QTimer.singleShot(0, self.handle_back_key)

    def import_personal(self):
        if self.busy or self.import_job is not None:
            return
        tr = self.text_for
        url, _ = QFileDialog.getOpenFileUrl(
            self, tr("Выберите BIN", "Choose BIN"), QUrl(), "BIN (*.bin *.BIN)"
        )
        if not url.isValid() or url.isEmpty():
            return
        path = (
            url.toLocalFile() if url.isLocalFile() else url.toString(QUrl.FullyEncoded)
        )
        filename = QFileInfo(path).fileName() or url.fileName()
        if filename and "." in filename and not filename.lower().endswith(".bin"):
            QMessageBox.warning(
                self, "BIN", tr("Выберите файл .bin", "Choose a .bin file")
            )
            return
        hint = filename[:-4] if filename.lower().endswith(".bin") else "ESP32"
        name, ok = QInputDialog.getText(
            self,
            tr("Личная прошивка", "Personal firmware"),
            tr("Название", "Name"),
            QLineEdit.Normal,
            hint[:80],
        )
        if not ok or not name.strip():
            return
        self.begin_copy(url, name.strip()[:80])

    def copy_project(self):
        if (
            self.busy
            or self.import_job
            or self.selected_fw not in [card for card, _ in usb_erase.projects()]
        ):
            return
        try:
            _, data = usb_erase.verified(self.selected_fw)
            folder = tempfile.TemporaryDirectory()
            path = Path(folder.name) / "project.bin"
            path.write_bytes(data)
            self.begin_copy(
                QUrl.fromLocalFile(str(path)), self.selected_fw["name"], folder
            )
        except (OSError, ValueError, zlib.error):
            QMessageBox.warning(
                self,
                "BIN",
                self.text_for("Не удалось сохранить копию.", "Could not save copy."),
            )

    def begin_copy(self, url, name, folder=None):
        tr = self.text_for
        self.copy_folder = folder
        self.save_copy.setEnabled(False)
        job = personal.ImportJob(self.personal.root, url, name)
        self.import_job = job
        self.add_bin.setEnabled(False)
        self.add_bin.setText(tr("Сохранение…", "Saving…"))
        job.finished.connect(self.import_finished)
        job.start()

    def import_finished(self):
        job = self.import_job
        self.import_job = None
        if self.copy_folder:
            self.copy_folder.cleanup()
            self.copy_folder = None
            self.go(0)
        self.save_copy.setEnabled(True)
        self.add_bin.setEnabled(True)
        self.add_bin.setText(self.text_for("+  Добавить BIN", "+  Add BIN"))
        job.deleteLater()
        if job.error is not None or not job.record:
            message = (
                self.text_for(
                    "Выберите непустой BIN до 64 МиБ.",
                    "Choose a nonempty BIN up to 64 MiB.",
                )
                if job.error == "size"
                else self.text_for(
                    "Не удалось скопировать файл. Проверьте доступ и свободное место.",
                    "Copy failed. Check access and free space.",
                )
            )
            QMessageBox.warning(self, "BIN", message)
            return
        if job.duplicate:
            self.personal = personal.Library(self.personal.root)
            self.selected_fw_id = "personal-" + job.record["sha256"]
        else:
            self.selected_fw_id = self.personal.add(job.record)
        self.reset_filters()
        self.search_edit.blockSignals(True)
        self.search_edit.clear()
        self.search_edit.blockSignals(False)
        self.section(2)
        if job.duplicate:
            QMessageBox.information(
                self,
                "BIN",
                self.text_for(
                    "Этот файл уже есть в разделе «Мои».", "Already saved in Mine."
                ),
            )

    def delete_user_fw(self):
        fw = self.selected_fw
        if not fw or self.busy:
            return
        if not self.personal.path(fw):
            if self.is_dev:
                super().delete_user_fw()
            return
        tr = self.text_for
        reply = QMessageBox.question(
            self,
            tr("Удалить копию", "Remove copy"),
            tr(
                "Удалить копию из приложения? Исходный файл останется.",
                "Remove the app copy? The original file will remain.",
            )
            + "\n"
            + str(fw["name"]),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        try:
            self.personal.remove(fw)
        except OSError:
            QMessageBox.warning(
                self, "BIN", tr("Не удалось удалить копию.", "Could not remove copy.")
            )
            return
        if fw["id"] in self.favorites:
            self.favorites.remove(fw["id"])
        self.selected_fw_id = None
        self.selected_fw = None
        self.save_settings()
        self.go(0)
        self.load_catalog()
