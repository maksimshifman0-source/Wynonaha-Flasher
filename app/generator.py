import os
import json
import hashlib
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFileDialog, QComboBox, QTextEdit, QMessageBox,
    QScrollArea, QWidget
)
from PySide6.QtGui import QPixmap
from PySide6.QtCore import Qt

class AddFirmwareDialog(QDialog):
    def __init__(self, parent=None, fw_data=None, firmware_dir="firmware"):
        super().__init__(parent)
        self.setWindowTitle("Редактировать прошивку" if fw_data else "Добавить прошивку")
        self.firmware_dir = firmware_dir
        mobile = hasattr(parent, "build_phone")
        self.mobile_edit = mobile and bool(fw_data)
        if mobile:
            self.resize(parent.size())
        else:
            self.resize(600, 850)
        self.fw_data = fw_data
        
        outer = QVBoxLayout(self)
        layout = outer
        if mobile:
            self.form = QScrollArea()
            self.form.setWidgetResizable(True)
            self.form.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            content = QWidget()
            layout = QVBoxLayout(content)
            self.form.setWidget(content)
            outer.addWidget(self.form)
            layout.addWidget(QLabel(self.windowTitle()))

        layout.addWidget(QLabel("Название прошивки:"))
        self.name_edit = QLineEdit()
        layout.addWidget(self.name_edit)

        layout.addWidget(QLabel("Версия:"))
        self.version_edit = QLineEdit()
        layout.addWidget(self.version_edit)

        layout.addWidget(QLabel("Автор:"))
        self.author_edit = QLineEdit()
        self.author_edit.setText("wynonaha")
        layout.addWidget(self.author_edit)

        layout.addWidget(QLabel("Чип:"))
        self.chip_combo = QComboBox()
        self.chip_combo.addItems(["ESP32-S3", "ESP32-C3"])
        if mobile:
            self.chip_combo.addItems(["ESP32", "ESP32 (CYD)", "ESP32-P4", "ESP32-C5"])
        layout.addWidget(self.chip_combo)

        layout.addWidget(QLabel("Форм-фактор:"))
        self.form_combo = QComboBox()
        self.form_combo.addItems(["Обычная", "SuperMini"])
        layout.addWidget(self.form_combo)

        layout.addWidget(QLabel("Размер флеша:"))
        self.flash_combo = QComboBox()
        self.flash_combo.addItems(["8MB", "16MB", "4MB"])
        layout.addWidget(self.flash_combo)

        layout.addWidget(QLabel("PSRAM:"))
        self.psram_combo = QComboBox()
        self.psram_combo.addItems(["Без PSRAM", "2MB", "8MB"])
        layout.addWidget(self.psram_combo)

        layout.addWidget(QLabel("Описание:"))
        self.desc_edit = QTextEdit()
        self.desc_edit.setMaximumHeight(100)
        layout.addWidget(self.desc_edit)

        layout.addWidget(QLabel("Схема (картинки):"))
        self.btn_img = QPushButton("Добавить картинки")
        self.btn_img.clicked.connect(self.select_image)
        layout.addWidget(self.btn_img)

        self.preview_scroll = QScrollArea()
        self.preview_scroll.setWidgetResizable(True)
        self.preview_scroll.setFixedHeight(140)
        self.preview_scroll.setStyleSheet("background-color: #2a2a2a; border: 1px solid #444;")
        
        self.preview_widget = QWidget()
        self.preview_layout = QHBoxLayout(self.preview_widget)
        self.preview_layout.setContentsMargins(5, 5, 5, 5)
        self.preview_layout.setAlignment(Qt.AlignLeft)
        
        self.preview_scroll.setWidget(self.preview_widget)
        layout.addWidget(self.preview_scroll)

        layout.addWidget(QLabel("Файл прошивки (.bin):"))
        self.bin_label = QLabel("Не выбран")
        if mobile:
            self.bin_label.setWordWrap(True)
            self.bin_label.setMinimumWidth(0)
        btn_bin = QPushButton("Выбрать .bin")
        btn_bin.clicked.connect(self.select_bin)
        layout.addWidget(btn_bin)
        layout.addWidget(self.bin_label)

        btn_ok = QPushButton("Сохранить")
        btn_ok.setStyleSheet("background-color: #2b5c2b; color: white; font-weight: bold; padding: 10px;")
        btn_ok.clicked.connect(self.accept)
        outer.addWidget(btn_ok)

        self.bin_path = None
        self.img_paths = []
        self.current_bin_name = ""
        self.current_img_names = []

        if fw_data:
            self.name_edit.setText(fw_data.get("name", ""))
            self.version_edit.setText(fw_data.get("version", ""))
            self.author_edit.setText(fw_data.get("author", "" if self.mobile_edit else "wynonaha"))
            if self.mobile_edit:
                for key, combo in (("chip", self.chip_combo), ("form_factor", self.form_combo),
                                   ("flash_size", self.flash_combo), ("psram", self.psram_combo)):
                    value = fw_data.get(key) or ""
                    if combo.findText(value) < 0:
                        combo.addItem(value)
                    combo.setCurrentText(value)
            else:
                self.chip_combo.setCurrentText(fw_data.get("chip", "ESP32-S3"))
                self.form_combo.setCurrentText(fw_data.get("form_factor", "Обычная"))
                self.flash_combo.setCurrentText(fw_data.get("flash_size", "8MB"))
                self.psram_combo.setCurrentText(fw_data.get("psram", "Без PSRAM"))
            if self.mobile_edit:
                self.desc_edit.setPlainText(fw_data.get("description", ""))
            else:
                self.desc_edit.setText(fw_data.get("description", ""))
            
            self.current_img_names = fw_data.get("wiring_images", [])
            if self.mobile_edit:
                self.current_img_names = list(self.current_img_names or [])
                
            self.current_bin_name = fw_data.get("bin", "")
            if self.current_bin_name:
                self.bin_label.setText(f"Текущий: {self.current_bin_name}")
                
        self.update_previews()

    def update_previews(self):
        for i in reversed(range(self.preview_layout.count())): 
            widget_to_remove = self.preview_layout.itemAt(i).widget()
            if widget_to_remove:
                widget_to_remove.setParent(None)
                
        for img_name in self.current_img_names:
            img_path = os.path.join(self.firmware_dir, img_name)
            if os.path.exists(img_path):
                self.add_preview_widget(img_path, is_new=False, img_name=img_name)
                
        for img_path in self.img_paths:
            if os.path.exists(img_path):
                self.add_preview_widget(img_path, is_new=True, img_name=os.path.basename(img_path))

    def add_preview_widget(self, img_path, is_new, img_name):
        container = QWidget()
        c_layout = QVBoxLayout(container)
        c_layout.setContentsMargins(0, 0, 0, 0)
        
        lbl = QLabel()
        pixmap = QPixmap(img_path)
        lbl.setPixmap(pixmap.scaled(80, 80, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        lbl.setFixedSize(80, 80)
        lbl.setStyleSheet("border: 1px solid #555;")
        c_layout.addWidget(lbl)
        
        del_btn = QPushButton("x Удалить")
        del_btn.setStyleSheet("background-color: #c0392b; color: white; font-size: 10px; padding: 2px;")
        del_btn.clicked.connect(lambda: self.remove_image(img_path, is_new, img_name))
        c_layout.addWidget(del_btn)
            
        self.preview_layout.addWidget(container)

    def remove_image(self, img_path, is_new, img_name):
        if is_new:
            if img_path in self.img_paths:
                self.img_paths.remove(img_path)
        else:
            if img_name in self.current_img_names:
                self.current_img_names.remove(img_name)
        
        self.update_previews()

    def select_bin(self):
        path, _ = QFileDialog.getOpenFileName(self, "Выбрать .bin", "", "BIN files (*.bin)")
        if path:
            self.bin_path = path
            self.bin_label.setText(os.path.basename(path))

    def select_image(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Добавить картинки", "", "Images (*.png *.jpg *.jpeg)")
        if paths:
            self.img_paths.extend(paths)
            self.update_previews()

    def accept(self):
        if not self.name_edit.text() or (not self.mobile_edit and not self.version_edit.text()):
            QMessageBox.warning(self, "Ошибка", "Заполни имя и версию")
            return
        if not self.mobile_edit and not self.bin_path and not self.current_bin_name:
            QMessageBox.warning(self, "Ошибка", "Выбери .bin файл")
            return
        for source in filter(None, [self.bin_path, *self.img_paths]):
            dest = os.path.join(self.firmware_dir, os.path.basename(source))
            if os.path.exists(dest) and not os.path.samefile(source, dest):
                if QMessageBox.question(self, "Замена файла", f"Заменить {os.path.basename(dest)}?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                    return
        super().accept()

    def get_data(self):
        os.makedirs(self.firmware_dir, exist_ok=True)
        
        if self.bin_path:
            bin_name = os.path.basename(self.bin_path)
            target_bin = os.path.join(self.firmware_dir, bin_name)
            if not os.path.exists(target_bin) or not os.path.samefile(self.bin_path, target_bin):
                with open(self.bin_path, "rb") as src, open(target_bin, "wb") as dst:
                    dst.write(src.read())
        else:
            bin_name = self.current_bin_name
            
        final_img_names = list(self.current_img_names)
        
        if self.img_paths:
            for img_path in self.img_paths:
                img_name = os.path.basename(img_path)
                target_img = os.path.join(self.firmware_dir, img_name)
                if not os.path.exists(target_img) or not os.path.samefile(img_path, target_img):
                    with open(img_path, "rb") as src, open(target_img, "wb") as dst:
                        dst.write(src.read())
                final_img_names.append(img_name)

        target_bin_path = os.path.join(self.firmware_dir, bin_name.removeprefix("firmware/"))
        sha256 = ""
        if not (self.mobile_edit and not self.bin_path) and os.path.isfile(target_bin_path):
            with open(target_bin_path, "rb") as binary:
                sha256 = hashlib.sha256(binary.read()).hexdigest()

        fw_id = self.fw_data.get("id") if self.fw_data else self.name_edit.text().lower().replace(" ", "-") + "-" + self.version_edit.text()
        
        card = {
            **(self.fw_data or {}),
            "id": fw_id,
            "name": self.name_edit.text(),
            "version": self.version_edit.text(),
            "chip": self.chip_combo.currentText(),
            "form_factor": self.form_combo.currentText(),
            "flash_size": self.flash_combo.currentText(),
            "psram": self.psram_combo.currentText(),
            "author": self.author_edit.text(),
            "description": self.desc_edit.toPlainText(),
            "bin": bin_name,
            "wiring_images": final_img_names,
            "sha256": sha256,
            "status": self.fw_data.get("status", "draft") if self.fw_data else "draft"
        }
        if self.mobile_edit:
            for field in ("version", "author", "chip", "form_factor", "flash_size", "psram", "description", "bin"):
                if not card[field] and field not in self.fw_data:
                    del card[field]
        if self.mobile_edit and not self.bin_path:
            if "sha256" in self.fw_data:
                card["sha256"] = self.fw_data["sha256"]
            else:
                card.pop("sha256", None)
        return card