"""Run with python tests/android_ui.py [screenshot directory]. No serial I/O."""

import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

os.environ["WYNONAHA_PHONE_PREVIEW"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import Qt, QPoint
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from app import main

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
    assert not w.btn_flash.isEnabled() and not w.btn_erase.isEnabled()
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
    w.resize(320, 568)
    w.toggle_admin_mode()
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
    assert not w.is_dev and w.tabs.count() == 4 and not w.btn_edit_selected.isVisible()
    w.close()
    w = main.MainWindow()
    assert len(w.favorites) == 1 and w.theme_name == "dark" and not w.is_dev
    w.close()
print("Android UI checks passed")
