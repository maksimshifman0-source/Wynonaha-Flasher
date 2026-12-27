"""Simulate the Android activity protocol on a private local socket."""

import json
import zlib, base64, hashlib
from types import SimpleNamespace
import os
from pathlib import Path
import socket
import struct
import sys
import threading
from unittest.mock import patch
import tempfile

os.environ["WYNONAHA_PHONE_PREVIEW"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
from app import usb_erase
from PySide6.QtCore import QUrl
from PySide6.QtTest import QTest
from app import android_usb as usb, main

name = "test-wynonaha-" + str(os.getpid())
server = socket.socket(socket.AF_UNIX)
server.bind("\0" + name)
server.listen()
devices = []
asked = []
messages = []
urls = []
chunks = [b"board ", b"connected\r\n"]


open_errors = []


def handle(s):
    with s:
        cmd = s.recv(1)
        if cmd == b"W":
            (n,) = struct.unpack(">H", usb.read_exact(s, 2))
            urls.append(usb.read_exact(s, n))
            s.sendall(b"\1")
            return
        if cmd == b"L":
            s.sendall(json.dumps(dict(host=True, devices=devices)).encode())
            return
        (device,) = struct.unpack(">i", usb.read_exact(s, 4))
        if cmd == b"P":
            asked.append(device)
            s.sendall(b"\1")
            return
        assert cmd == (b"M" if w.busy else b"V") and device == 42
        assert struct.unpack(">i", usb.read_exact(s, 4))[0] == 115200
        if open_errors:
            s.sendall(bytes([open_errors.pop(0)]))
            return
        s.sendall(b"\1")

        while True:
            try:
                (n,) = struct.unpack(">I", usb.read_exact(s, 4))
                if n:
                    messages.append(usb.read_exact(s, n))
                data = chunks.pop(0) if chunks else b""
                threading.Event().wait(0.02)
                s.sendall(struct.pack(">I", len(data)) + data)
            except OSError:
                return


def serve():
    while True:
        s, _ = server.accept()
        threading.Thread(target=handle, args=(s,), daemon=True).start()


threading.Thread(target=serve, daemon=True).start()


def until(check):
    for _ in range(150):
        QTest.qWait(20)
        if check():
            return
    raise AssertionError(w.monitor_status.text())


def save(key):
    if len(sys.argv) > 1:
        assert w.grab().save(str(Path(sys.argv[1]) / f"{key}.png"))


app = QApplication([])
with tempfile.TemporaryDirectory() as tmp, patch.dict(
    os.environ, WYNONAHA_USB=name, WYNONAHA_LOCAL_DIR=tmp
), patch.object(main, "SETTINGS_FILE", tmp + "/settings"), patch.object(
    main, "ADMIN_FLAG_FILE", tmp + "/flag"
), patch.object(
    main.serial.tools.list_ports, "comports", side_effect=AssertionError
):
    w = main.MainWindow()
    w.resize(390, 820)
    w.show()
    until(lambda: w.usb_devices == [])
    save("logo")
    w.go(2)
    assert not w.connect_button.isEnabled()
    devices.append(
        dict(id=42, vid=0x10C4, pid=0xEA60, driver="Cp21xxSerialDriver", access=False)
    )
    w.btn_refresh.click()
    until(lambda: w.connect_button.isEnabled())
    assert "CP210x" in w.port_combo.currentText()
    save("usb")
    w.connect_button.click()
    assert asked == [42]
    assert not w.btn_refresh.isEnabled() and w.connect_button.text() == "Отмена"
    w.connect_button.click()
    assert w.pending_usb is None and not w.monitor_permission.isActive()
    w._auto_scan_timer.stop()
    w.connect_button.click()
    devices[0]["access"] = True
    until(lambda: "board connected" in w.monitor_log.toPlainText())
    assert asked == [42, 42] and not w.btn_erase.isEnabled()
    w._auto_scan_timer.start()
    w.input_field.setPlainText("test")
    w.btn_send.click()
    until(lambda: messages == [b"test\n"])
    w.monitor_modes[0].click()
    assert w.wifi_address.isVisible() and not w.monitor_log.isVisible()
    for bad in ("file:///tmp/test", "http://name:password@192.168.4.1", "example.com"):
        w.wifi_address.setText(bad)
        w.wifi_open.click()
        assert w.wifi_error.text() and not urls
    w.wifi_address.setText("192.168.4.1")
    w.wifi_open.click()
    assert urls == [b"http://192.168.4.1/"]
    save("wifi")
    w.monitor_modes[1].click()
    assert w.display.isVisible() and not w.wifi_address.isVisible()
    chunks.append(b"board status text\n")
    until(lambda: "Логи" in w.display.text())
    assert not w.view_controls.isEnabled()
    save("screen")
    for fmt in ("PNG", "JPEG"):
        path = Path(tmp) / ("sample." + fmt)
        assert w.brand.pixmap().save(str(path), fmt)
        data = path.read_bytes()
        last = w.last_frame
        chunks.extend([b"noise" + data[:1], data[1:12], data[12:-1], data[-1:]])
        until(lambda: w.last_frame is not None and w.last_frame is not last)
        assert w.last_frame.size() == w.brand.pixmap().size()
    assert w.monitor_worker.frame_count == 2
    assert not w.view_controls.isEnabled()
    pixels = bytes([1, 128] + [0] * 1021 + [128])
    frame = b"@BS1:" + pixels.hex().encode() + b"0101\n"
    chunks.append(frame[:-5] + b"0000\n")
    QTest.qWait(120)
    assert not w.view_controls.isEnabled()
    chunks.extend([frame[:3], frame[3:400], frame[400:]])
    until(lambda: w.view_controls.isEnabled())
    assert w.last_frame.width() == 128 and w.last_frame.height() == 64
    for x, y in [(0, 0), (1, 7), (127, 63)]:
        assert w.last_frame.pixelColor(x, y).red() == 255
    assert w.last_frame.pixelColor(0, 1).red() == 0
    save("board-status")
    for key in ("RIGHT", "DOWN", "OK", "BACK", "LEFT", "UP"):
        w.pad_buttons[key].click()
    until(lambda: len(messages) == 7)
    assert messages[1:] == [
        b"BS1:" + key + b"\n"
        for key in (b"RIGHT", b"DOWN", b"OK", b"BACK", b"LEFT", b"UP")
    ]
    w.monitor_worker.board_seen -= 3
    until(lambda: not w.view_controls.isEnabled())
    w.monitor_modes[2].click()
    w.monitor_modes[1].click()
    until(lambda: w.mirror_button.isEnabled() and w.mirror_button.isVisible())
    w.mirror_button.click()
    until(lambda: messages[-1] == b"display start\n")
    chunks.extend(
        [
            b"log\xaa\x00\xaa",
            bytes([8, 99, 1, 64, 0, 172, 1, 170, 6, 0, 0, 0, 1]),
            bytes([170, 13, 2, 0, 1, 0, 2, 0, 5, 0, 5, 248, 0]),
        ]
    )
    until(
        lambda: w.last_frame is not None and w.last_frame.pixelColor(1, 2).red() == 255
    )
    assert w.last_frame.width() == 320 and w.last_frame.height() == 172
    assert w.view_controls.isVisible() and w.view_controls.isEnabled()
    save("mirror-controls")
    sent = list(messages)
    for key in ("LEFT", "LEFT", "UP", "UP"):
        w.pad_buttons[key].click()
    assert w.zoom == 2 and (w.focus_x, w.focus_y) == (0, 0)
    assert w.display.pixmap().toImage().pixelColor(6, 7).red() > 150
    for key in ("RIGHT", "DOWN", "OK", "BACK"):
        w.pad_buttons[key].click()
    assert w.zoom == 1 and (w.focus_x, w.focus_y) == (2, 2)
    assert sent == messages
    original_worker = w.monitor_worker
    w.btn_refresh.click()
    until(lambda: not w.usb_scan.isRunning())
    w.scan_result(None)
    QTest.qWait(250)
    assert w.monitor_worker is original_worker and original_worker.connected
    assert messages == sent
    w.monitor_modes[2].click()
    until(lambda: messages[-1] == b"display stop\n")
    chunks.append(b"returned\n")
    until(lambda: "returned" in w.monitor_log.toPlainText())
    bar = w.monitor_log.verticalScrollBar()
    for i in range(90):
        w.append_line(str(i))
    QTest.qWait(50)
    assert w.follow.isChecked() and bar.value() == bar.maximum() > 0
    bar.setValue(45)
    w.append_line("new")
    QTest.qWait(50)
    assert not w.follow.isChecked() and bar.value() == 45
    w.follow.click()
    assert bar.value() == bar.maximum()
    path = Path(tmp) / "monitor.txt"
    with patch.object(
        QFileDialog, "getSaveFileUrl", return_value=(QUrl.fromLocalFile(str(path)), "")
    ):
        w.export_log.click()
    assert path.read_text() == w.monitor_log.toPlainText()
    devices.clear()
    w.auto_scan_ports()
    until(lambda: not w.monitor_worker and not w.connect_button.isEnabled())
    devices.append(
        dict(id=42, vid=0x303A, pid=0x1001, access=True, driver="CdcAcmSerialDriver")
    )
    w.auto_scan_ports()
    until(w.btn_erase.isEnabled)
    assert not w.baud.isEnabled()
    for code, detail in [(2, "Android"), (3, "USB-приложения")]:
        open_errors.append(code)
        w.connect_button.click()
        until(lambda: detail in w.monitor_status.text())
    w.connect_button.click()
    until(lambda: w.monitor_worker and w.monitor_worker.connected)
    w.connect_button.click()
    until(lambda: not w.monitor_worker)
    with patch.object(QMessageBox, "question", return_value=QMessageBox.No):
        w.btn_erase.click()
    assert not w.busy
    # A catalog entry can open preflight even when it cannot be written.
    previous = w.selected_fw
    w.selected_fw = {"id": "test-incompatible", "name": "Test image", "chip": "ESP32-S3"}
    w.update_flash_button()
    assert w.btn_flash.isEnabled()
    with patch.object(QMessageBox, "warning") as notice, patch.object(usb_erase, "S3Erase") as writer:
        w.btn_flash.click()
        notice.assert_called_once()
        writer.assert_not_called()
        assert not w.busy
    w.selected_fw = previous
    w.update_flash_button()
    calls = []
    written = bytearray()

    def rom(s, data):
        op = data[2]
        calls.append(op)
        if op == 16:
            written.clear()
        if op == 17:
            block = (
                data[1:-1].replace(b"\xdb\xdc", b"\xc0").replace(b"\xdb\xdd", b"\xdb")
            )
            written.extend(block[24:])
        status = bytes(2 if op in (16, 17, 19, 208) else 4)
        result = struct.pack("<IB7xI4x", flags, crypt, chip) if op == 20 else b""
        if op == 19:
            result = digest
        if op == 208 and disconnect:
            raise OSError()
        reply = struct.pack("<BBHI", 1, op, len(result + status), 0) + result + status
        return b"\xc0" + reply + b"\xc0" + (b"\xc0OHAI\xc0" if op == 6 else b"")

    for chip, flags, crypt, disconnect in [
        (5, 0, 0, False),
        (9, 1, 0, False),
        (9, 0, 1, False),
        (9, 0, 0, True),
        (9, 0, 0, False),
    ]:
        calls.clear()
        with patch.object(
            QMessageBox, "question", return_value=QMessageBox.Yes
        ), patch.object(usb_erase, "exchange", side_effect=rom):
            w.btn_erase.click()
            until(lambda: not w.busy)
        if chip != 9 or flags or crypt:
            assert calls == [8, 20] and not w.flash_worker.success
        else:
            assert calls[-2:] == [6, 208] and w.flash_worker.success != disconnect, (
                calls,
                w.flash_worker.error,
                disconnect,
            )
    test_data = b"demo" * 100
    demo = SimpleNamespace(
        DATA=base64.b64encode(zlib.compress(test_data)),
        SIZE=len(test_data),
        SHA256=hashlib.sha256(test_data).hexdigest(),
        MD5=hashlib.md5(test_data).digest(),
    )
    with patch.object(usb_erase, "status_image", demo), patch.object(
        QMessageBox, "question", return_value=QMessageBox.Yes
    ), patch.object(usb_erase, "exchange", side_effect=rom):
        w.go(0)
        w.search_edit.setText("Wynonaha USB Status")
        w.load_catalog()
        w.catalog_list.setCurrentRow(0)
        w.go(1)
        until(w.btn_flash.isEnabled)
        assert w.selected_fw == usb_erase.DEMO
        for digest in (bytes(16), demo.MD5):
            calls.clear()
            w.btn_flash.click()
            until(lambda: not w.busy)
            assert calls[-4:] == [208, 16, 17, 19], calls
            assert w.flash_worker.success == (digest == demo.MD5)
        assert zlib.decompress(written) == test_data
        raw = bytearray(0x10100)
        for start in (0, 0x10000):
            raw[start : start + 2] = bytes([233, 1])
            raw[start + 12] = 9
        raw[0x8000:0x8008] = bytes.fromhex("aa50000000000100")
        watch = SimpleNamespace(
            DATA=base64.b64encode(zlib.compress(raw)),
            SIZE=len(raw),
            SHA256=hashlib.sha256(raw).hexdigest(),
            MD5=hashlib.md5(raw).digest(),
        )
        digest = watch.MD5
        with patch.object(usb_erase, "stopwatch_image", watch):
            w.go(0)
            w.search_edit.setText("Stopwatch")
            w.load_catalog()
            w.catalog_list.setCurrentRow(0)
            w.go(1)
            until(w.btn_flash.isEnabled)
            assert w.selected_fw == usb_erase.STOPWATCH
            save("stopwatch")
            devices[0]["access"] = False
            w.auto_scan_ports()
            until(lambda: not w.usb_device()["access"])
            calls.clear()
            w.btn_flash.click()
            assert w.pending_action and not calls
            devices[0]["access"] = True
            w.auto_scan_ports()
            until(lambda: w.pending_action is None and not w.busy)
            assert w.flash_worker.success and zlib.decompress(written) == raw
            w.save_copy.click()
            until(lambda: w.import_job is None)
            assert w.section_filter.currentIndex() == 2
            w.go(1)
            until(w.btn_flash.isEnabled)
            path = w.personal.path(w.selected_fw)
            assert path and path.read_bytes() == raw
            calls.clear()
            w.btn_flash.click()
            until(lambda: not w.busy)
            assert (
                w.flash_worker.local == path
                and w.flash_worker.success
                and zlib.decompress(written) == raw
            )
            path.write_bytes(raw[:-1] + b"x")
            calls.clear()
            w.btn_flash.click()
            until(lambda: not w.busy)
            assert (
                not calls
                and not w.flash_worker.success
                and w.flash_worker.error == usb_erase.INVALID
            )
    w.close()
print("USB selection, permission, monitor, TX/RX and unplug passed")
