"""Private library and back navigation, with file picker responses supplied by Qt tests."""

import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

os.environ["WYNONAHA_PHONE_PREVIEW"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QPoint, Qt, QUrl
from PySide6.QtGui import QInputDevice
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMessageBox
from app import main

app = QApplication([])
touch = QTest.createTouchDevice(QInputDevice.DeviceType.TouchScreen)


def swipe(w, x, dx, dy=0):
    QTest.touchEvent(w, touch).press(0, QPoint(x, 240), w).commit()
    for i in range(1, 5):
        QTest.touchEvent(w, touch).move(
            0, QPoint(x + dx * i // 4, 240 + dy * i // 4), w
        ).commit()
        QTest.qWait(20)
    QTest.touchEvent(w, touch).release(0, QPoint(x + dx, 240 + dy), w).commit()
    QTest.qWait(60)


def pick(w, path):
    with patch.object(
        QFileDialog, "getOpenFileUrl", return_value=(QUrl.fromLocalFile(str(path)), "")
    ), patch.object(QInputDialog, "getText", return_value=("My first project", True)):
        w.add_bin.click()
        for _ in range(200):
            QTest.qWait(10)
            if w.import_job is None:
                break
        assert w.import_job is None


def grab(w, screen):
    app.processEvents()
    if len(sys.argv) > 1:
        directory = Path(sys.argv[1])
        directory.mkdir(parents=True, exist_ok=True)
        assert w.grab().save(str(directory / (screen + ".png")))


with tempfile.TemporaryDirectory() as temp, patch.dict(
    os.environ, {"WYNONAHA_LOCAL_DIR": temp + "/private"}
), patch.object(main, "SETTINGS_FILE", temp + "/settings.json"), patch.object(
    main, "ADMIN_FLAG_FILE", temp + "/admin"
), patch.object(
    main.serial.tools.list_ports, "comports", return_value=[]
), patch.object(
    main.urllib.request, "urlopen", side_effect=AssertionError("network during import")
):
    w = main.MainWindow()
    w.show()
    QTest.qWait(100)
    assert not w.is_dev and not w.add_bin.isVisible()
    w.go(1)
    swipe(w, 9, 10, 110)
    assert w.tabs.currentIndex() == 1
    swipe(w, 9, 125)
    assert w.tabs.currentIndex() == 0
    w.go(3)
    swipe(w, w.width() - 6, -110)
    assert w.tabs.currentIndex() == 0
    w.open_filters()
    QTest.qWait(260)
    swipe(w, 10, 130)
    assert not w.overlay.isVisible()
    assert not getattr(w, "exit_pending", False)
    w.segments[2].click()
    assert w.add_bin.isVisible()
    grab(w, "mine-empty")
    original = Path(temp) / "my firmware.bin"
    original.write_bytes(b"personal copy check")
    with patch.object(QMessageBox, "warning") as warn:
        pick(w, original)
        warn.assert_not_called()
    assert w.catalog_list.count() == 1 and w.selected_fw["name"] == "My first project"
    copy = w.personal.path(w.selected_fw)
    assert copy.is_relative_to(Path(temp) / "private")
    assert copy.read_bytes() == original.read_bytes()
    with patch.object(QMessageBox, "information") as note:
        pick(w, original)
        note.assert_called_once()
    assert w.catalog_list.count() == 1
    grab(w, "mine-list")
    w.go(1)
    assert not w.available and not w.btn_flash.isEnabled()
    assert w.btn_del_user.isVisible() and not w.btn_to_draft.isVisible()
    grab(w, "mine-detail")
    swipe(w, w.width() - 10, -110)
    assert w.tabs.currentIndex() == 0 and w.section_filter.currentIndex() == 2
    w.segments[0].click()
    assert w.catalog_list.count() == 122
    w.close()
    w.deleteLater()
    QTest.qWait(40)
    w = main.MainWindow()
    w.show()
    w.segments[2].click()
    assert w.catalog_list.count() == 1
    assert w.personal.path(w.selected_fw) == copy
    w.toggle_admin_mode()
    w.go(0)
    w.section(2)
    w.go(1)
    assert not w.btn_edit_selected.isVisible() and not w.btn_to_draft.isVisible()
    with patch.object(
        QFileDialog, "getSaveFileName", return_value=(temp + "/export.json", "")
    ), patch.object(QMessageBox, "information"):
        w.export_catalog()
    assert w.selected_fw["id"] not in Path(temp + "/export.json").read_text()
    w.toggle_admin_mode()
    w.section(2)
    w.go(1)
    with patch.object(QMessageBox, "question", return_value=QMessageBox.No):
        w.btn_del_user.click()
    assert copy.exists()
    with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
        w.btn_del_user.click()
    assert (
        not copy.exists()
        and w.catalog_list.count() == 0
        and original.read_bytes() == b"personal copy check"
    )
    w.close()
print(
    "Personal library, duplicate, persistence, isolation, removal, swipe and vertical drag checks passed"
)
