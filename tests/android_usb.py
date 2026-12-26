"""Simulate the Android activity protocol on a private local socket."""

import json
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
from PySide6.QtWidgets import QApplication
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
        assert cmd == b"M" and device == 42
        assert struct.unpack(">i", usb.read_exact(s, 4))[0] == 115200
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
    os.environ, WYNONAHA_USB=name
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
    devices[0]["access"] = True
    w.auto_scan_ports()
    until(lambda: "board connected" in w.monitor_log.toPlainText())
    assert asked == [42] and not w.btn_erase.isEnabled()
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
    assert w.view_controls.isEnabled()
    assert w.zoom_button.text() == "OK"
    w.zoom_button.click()
    assert w.pending_zoom == 1
    w.view_controls.layout().itemAt(4).widget().click()
    assert w.pending_zoom == 2 and w.zoom == 1
    save("zoom-choice")
    w.zoom_button.click()
    assert w.zoom == 2 and w.pending_zoom is None
    w.zoom_button.click()
    w.handle_back_key()
    assert w.pending_zoom is None and w.tabs.currentIndex() == 2
    w.view_controls.layout().itemAt(4).widget().click()
    assert w.cx > 0.5 and messages == [b"test\n"]
    w.monitor_modes[2].click()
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
    assert not w.follow.isChecked() and bar.value()==45
    w.follow.click()
    assert bar.value()==bar.maximum()
    devices.clear()
    w.auto_scan_ports()
    until(lambda: not w.monitor_worker and not w.connect_button.isEnabled())
    w.close()
print("USB selection, permission, monitor, TX/RX and unplug passed")
