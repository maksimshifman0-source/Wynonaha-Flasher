"""Run with python tests/android_ui.py [screenshot directory]. No serial I/O."""

import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

os.environ["WYNONAHA_PHONE_PREVIEW"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import Qt, QPoint, QTimer
from PySide6.QtGui import QInputDevice
from PySide6.QtWidgets import QApplication, QInputDialog
from PySide6.QtTest import QTest
from app import main
from app.urdu import UR

app = QApplication([])


def capture(name):
    app.processEvents()
    if len(sys.argv) > 1:
        directory = Path(sys.argv[1])
        directory.mkdir(parents=True, exist_ok=True)
        assert w.grab().save(str(directory / f"{w.theme_name}-{name}.png"))


with tempfile.TemporaryDirectory() as tmp, patch.object(
    main, "SETTINGS_FILE", tmp + "/settings.json"
), patch.object(main, "ADMIN_FLAG_FILE", tmp + "/flag"), patch.object(
    main.serial.tools.list_ports, "comports", return_value=[]
):
    w = main.MainWindow()
    w.show()
    QTest.qWait(50)
    assert w.tabs.count() == 4 and w.tabs.currentIndex() == 0 and not w.is_dev
    assert w.btn_flash.isEnabled() == bool(w.selected_fw)
    assert not w.btn_erase.isEnabled()
    with patch.object(main.QMessageBox, "warning") as notice, patch.object(main, "FlashWorker") as worker:
        w.catalog_list.setCurrentRow(0)
        assert w.btn_flash.isEnabled()
        w.btn_flash.click()
        notice.assert_called_once()
        worker.assert_not_called()
        assert not w.busy
    catalog = w.catalog_list
    assert catalog.count() == 122
    for width, height in [(640, 320), (320, 568), (360, 640), (430, 900), (390, 820)]:
        w.resize(width, height)
        for i in [0, 1, 2, 3, 0]:
            w.go(i)
            app.processEvents()
            assert w.width() == width and w.height() == height
    with patch.object(
        main.QMessageBox, "question", return_value=main.QMessageBox.No
    ) as ask, patch.object(main, "FlashWorker") as worker:
        w.selected_port = "UI-test"
        w.do_erase()
        ask.assert_called_once()
        worker.assert_not_called()
        assert not w.busy and w._auto_scan_timer.isActive()
        w.operation(lambda: w.do_erase())
        assert ask.call_count == 1 and not w.busy
        w.refresh_ports()
    w.on_remote_loaded(None)
    assert w.network_note.isVisible() and catalog.count() == 122
    w.network_note.hide()
    # Exercise touch delivery, including a stop during momentum.
    viewport = catalog.viewport()
    device = QTest.createTouchDevice(QInputDevice.DeviceType.TouchScreen)

    def touch():
        return QTest.touchEvent(viewport, device)

    touch().press(0, QPoint(80, 202), viewport).commit()
    for y in range(190, 64, -15):
        touch().move(0, QPoint(80, y), viewport).commit()
        QTest.qWait(25)
    touch().release(0, QPoint(80, 64), viewport).commit()
    QTest.qWait(30)
    assert w.tabs.currentIndex() == 0 and catalog.verticalScrollBar().value() > 0
    touch().press(0, QPoint(75, 42), viewport).commit()
    touch().release(0, QPoint(75, 42), viewport).commit()
    assert w.tabs.currentIndex() == 0
    # A new stroke owns the list immediately, including a mid-drag reversal.
    bar = catalog.verticalScrollBar()
    bar.setValue(520)
    touch().press(0, QPoint(80, 175), viewport).commit()
    for y in (95, 55, 85, 125, 165, 185):
        touch().move(0, QPoint(80, y), viewport).commit()
        QTest.qWait(15)
        assert bar.value() == 520 + 175 - y, (y, bar.value())
    touch().release(0, QPoint(80, 185), viewport).commit()
    QTest.qWait(35)
    assert bar.value() < 510 and w.tabs.currentIndex() == 0
    touch().press(0, QPoint(80, 150), viewport).commit()
    stopped = bar.value()
    QTest.qWait(65)
    assert bar.value() == stopped
    touch().move(0, QPoint(80, 100), viewport).commit()
    assert bar.value() == stopped + 50
    touch().release(0, QPoint(80, 100), viewport).commit()
    catalog.scroller.stop()
    catalog.scrollToTop()
    QTest.qWait(60)
    touch().press(0, QPoint(80, 42), viewport).commit()
    touch().release(0, QPoint(80, 42), viewport).commit()
    assert w.tabs.currentIndex() == 1
    w.back.click()
    w.filters.click()
    w.local_only.setChecked(True)
    w.apply.click()
    assert catalog.count() == 40
    assert all(catalog.item(i).data(Qt.UserRole + 2) for i in range(catalog.count()))
    w.filters.click()
    w.reset.click()
    w.apply.click()
    w.search_edit.setText("not-a-match")
    assert catalog.count() == 0 and w.empty.isVisible()
    w.search_edit.setText("bruce")
    assert 0 < catalog.count() < 122
    w.search_edit.clear()
    w.filters.click()
    QTest.qWait(240)
    w.chip_filter.setCurrentText("ESP32-C5")
    w.apply.click()
    assert catalog.count() > 0 and all(
        catalog.item(i).data(Qt.UserRole)["chip"] == "ESP32-C5"
        for i in range(catalog.count())
    )
    w.filters.click()
    w.reset.click()
    w.apply.click()
    assert catalog.count() == 122
    QTest.mouseClick(catalog.viewport(), Qt.LeftButton, pos=QPoint(80, 30))
    assert w.tabs.currentIndex() == 1
    w.btn_fav.click()
    assert len(w.favorites) == 1
    QTest.keyClick(w, Qt.Key_Back)
    assert w.tabs.currentIndex() == 0
    w.segments[1].click()
    assert catalog.count() == 1
    w.segments[0].click()
    assert catalog.count() == 122
    for theme in ["light", "dark"]:
        w.nav[2].click()
        getattr(w, "_b_" + theme).click()
        assert json.loads(Path(main.SETTINGS_FILE).read_text())["theme"] == theme
        capture("settings")
        w.nav[1].click()
        capture("monitor")
        w.append_line("one")
        w.copy_log.click()
        assert app.clipboard().text().strip() == "one"
        w.clear_log.click()
        assert not w.monitor_log.toPlainText()
        w.nav[0].click()
        catalog.setCurrentRow(0)
        catalog.scrollToTop()
        capture("catalog")
        w.filters.click()
        QTest.qWait(240)
        capture("filters")
        QTest.keyClick(w, Qt.Key_Back)
        assert not w.overlay.isVisible()
        w.go(1)
        capture("detail")
        w.back.click()
    w.go(3)
    w._btn_ur.click()

    def check_order(*controls):
        app.processEvents()
        positions = [control.x() for control in controls]
        assert all(a < b for a, b in zip(positions, positions[1:])), positions

    assert w.lang == "ur" and w.isLeftToRight()
    assert w.settings_title.text() == UR["Settings"]
    check_order(*w.nav)
    check_order(w._b_light, w._b_dark)
    check_order(w._btn_ru, w._btn_en, w._btn_ur)
    assert json.loads(Path(main.SETTINGS_FILE).read_text())["lang"] == "ur"
    capture("urdu-settings")
    w.go(0)
    assert catalog.count() == 122
    check_order(w.brand, w.heading, w.catalog_caption)
    check_order(*w.segments)
    capture("urdu-catalog")
    w.go(2)
    check_order(*w.monitor_modes)
    check_order(w.port_combo, w.baud)
    w.monitor_modes[1].click()
    w.pad.setGeometry(w.display.rect())
    check_order(w.pad_buttons["LEFT"], w.pad_buttons["OK"], w.pad_buttons["RIGHT"])
    capture("urdu-monitor")
    w.go(3)
    w._btn_en.click()
    w.go(0)
    assert catalog.count() == 122 and not w.isRightToLeft()
    w.go(3)
    w._btn_ru.click()
    w.go(0)
    w.resize(320, 568)
    settings_widget = w._settings_tab
    with patch.object(main.QMessageBox, "warning") as notice:
        w.request_admin()
        w.login_dialog.setTextValue("invalid-test-value")
        w.login_dialog.accept()
        app.processEvents()
        notice.assert_called_once()
        assert not w.is_dev

    def fill_dialog():
        d = app.activeModalWidget()
        if isinstance(d, QInputDialog):
            d.setTextValue("test-only-value")
            d.accept()

    with patch.object(
        main, "ADMIN_PASSWORD_HASH", hashlib.sha256(b"test-only-value").hexdigest()
    ):
        QTimer.singleShot(1100, fill_dialog)
        QTest.mousePress(w.brand, Qt.LeftButton)
        QTest.qWait(1300)
        QTest.mouseRelease(w.brand, Qt.LeftButton)
        assert w.is_dev and w.tabs.currentIndex() == w.admin_tab_index
        assert not w.builder_ready and w._settings_tab is settings_widget
        w.go(3)
        w.inp_cards_token.setText("test-token")
        w.sign_out.click()
        assert not w.inp_cards_token.text() and w._settings_tab is settings_widget
        assert not w.is_dev
    with patch.object(
        w, "ADMIN_SECRET_HASH", hashlib.sha256(b"legacy-test").hexdigest()
    ):
        w.search_edit.setText("legacy-test")
        app.processEvents()
        assert w.is_dev and not w.search_edit.text()

    assert w.is_dev and w.tabs.count() == 6
    w.go(w.admin_tab_index)
    app.processEvents()
    assert w.draft_list.isVisible()
    dialog = main.AddFirmwareDialog(w, w.selected_fw, firmware_dir=tmp)
    dialog.show()
    app.processEvents()
    assert dialog.width() <= 320 and dialog.height() <= 568
    assert dialog.form.verticalScrollBar().maximum() > 0
    dialog.reject()
    w.go(w.custom_tab_index)
    app.processEvents()
    assert w.custom_tree.isVisible()
    assert all(
        not a.horizontalScrollBar().maximum()
        for a in w.tabs.currentWidget().findChildren(main.QScrollArea)
    )
    w.toggle_admin_mode()
    for _ in range(3):
        w.toggle_admin_mode()
        assert w.is_dev and w.tabs.currentWidget() == w.draft_list.parentWidget()
        w.go(w.custom_tab_index)
        assert w.preview_timer.isActive()
        w.toggle_admin_mode()
        assert not w.preview_timer.isActive()
    assert not w.is_dev and w.tabs.count() == 4 and not w.btn_edit_selected.isVisible()
    w.close()
    w = main.MainWindow()
    assert len(w.favorites) == 1 and w.theme_name == "dark" and not w.is_dev
    w.set_language("ur")
    w.close()
    app.setLayoutDirection(Qt.RightToLeft)
    w = main.MainWindow()
    w.show()
    w.go(3)
    assert w.lang == "ur" and w.isLeftToRight()
    check_order(*w.nav)
    check_order(w._btn_ru, w._btn_en, w._btn_ur)
    w.close()
print("Android UI checks passed")
