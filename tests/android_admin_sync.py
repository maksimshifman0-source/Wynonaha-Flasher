"""Edit a temporary catalog through Qt and test the Contents API against loopback."""

import base64
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import tempfile
import threading
from unittest.mock import patch

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox
from app import main, catalog_sync

app = QApplication([])
fixture = os.getenv("CATALOG_API_FIXTURE")
content = Path("firmware/catalog.json").read_bytes()
if fixture:
    content = base64.b64decode(json.loads(Path(fixture).read_text())["content"])
original = json.loads(content)
catalog = original["firmwares"]
events = []


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def answer(self, obj, code=200):
        self.send_response(code)
        self.end_headers()
        self.wfile.write(json.dumps(obj).encode())

    def do_GET(self):
        events.append(self.path)
        self.answer(
            {
                "content": base64.b64encode(self.server.content).decode(),
                "sha": "revision",
            }
        )

    def do_PUT(self):
        events.append("PUT")
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert self.headers["Authorization"] == "Bearer test-only"
        assert body["branch"] == "android-ui-refresh" and body["sha"] == "revision"
        if self.server.deny:
            self.answer({}, 403)
            return
        self.server.content = base64.b64decode(body["content"])
        self.answer({"commit": {"sha": "a" * 40}})


server = HTTPServer(("127.0.0.1", 0), Handler)
server.content = content
server.deny = True
threading.Thread(target=server.serve_forever, daemon=True).start()


def local(host, **kwargs):
    assert host == "api.github.com"
    return http.client.HTTPConnection(*server.server_address, timeout=5)


with tempfile.TemporaryDirectory() as tmp, patch.object(
    main, "FIRMWARE_DIR", tmp
), patch.object(main, "ADMIN_FLAG_FILE", tmp + "/flag"), patch.object(
    main, "SETTINGS_FILE", tmp + "/settings"
), patch.object(
    main.serial.tools.list_ports, "comports", return_value=[]
), patch.object(
    catalog_sync.http.client, "HTTPSConnection", local
), patch.object(
    QMessageBox, "question", return_value=QMessageBox.Yes
), patch.object(
    QMessageBox, "warning"
) as warn, patch.object(
    QMessageBox, "information"
) as note:
    Path(tmp, "catalog.json").write_bytes(content)
    win = main.MainWindow()
    win.show()
    win.toggle_admin_mode()
    win.inp_cards.setText("test/catalog")
    win.inp_cards_token.setText("test-only")
    win.go(0)
    win.search_edit.setText(catalog[0]["name"])
    win.catalog_list.setCurrentRow(0)
    win.go(1)
    assert win.selected_fw["id"] == catalog[0]["id"]

    binary = Path(tmp, catalog[0]["bin"].removeprefix("firmware/"))
    binary.parent.mkdir(parents=True, exist_ok=True)
    binary.write_bytes(b"test")

    def edit():
        win.btn_edit_selected.click()
        editor = win.card_editor
        editor.desc_edit.setPlainText("Test edit")
        editor.accept()

        QTest.qWait(100)
        assert win.card_editor is None

    with patch("app.generator.open", create=True) as opened:
        edit()
        opened.assert_not_called()
    assert "403" in warn.call_args.args[-1] and win.pending_cards
    assert "test-only" not in Path(tmp, "settings").read_text()
    server.deny = False
    win.retry_cards()
    assert not win.pending_cards and "aaaaaaaa" in note.call_args.args[-1]
    assert len(events) == 5 and events[-1].endswith("ref=" + "a" * 40)
    catalog[0]["description"] = "Test edit"
    assert json.loads(server.content) == original
    win.inp_cards_token.clear()
    win.btn_edit_selected.click()
    win.card_editor.name_edit.setText("Renamed")
    win.card_editor.accept()
    QTest.qWait(100)
    catalog[0]["name"] = "Renamed"
    assert json.loads(Path(tmp, "catalog.json").read_bytes()) == original
    assert win.pending_cards and len(events) == 5
    assert win.selected_fw["name"] == "Renamed"
    with patch("app.mobile.QSaveFile") as output:
        output.return_value.open.return_value = False
        output.return_value.errorString.return_value = "Disk full"
        win.btn_edit_selected.click()
        win.card_editor.name_edit.setText("Must not persist")
        win.card_editor.accept()
        QTest.qWait(100)
        assert "Disk full" in warn.call_args.args[-1]
        assert json.loads(Path(tmp, "catalog.json").read_bytes()) == original
    win.close()
server.shutdown()
server.server_close()
print("Android edit, denied PUT, retry and exact GitHub commit check passed")
