"""Offline GitHub Contents API checks, with no external writes."""

import base64
import json
from unittest.mock import patch
from PySide6.QtWidgets import QApplication, QMessageBox
from app import catalog_sync as api
from app.mobile import Phone
from types import SimpleNamespace
from PySide6.QtWidgets import QLineEdit

app = QApplication([])
old = dict(id="demo", name="Demo", author="A", description="one")
new = dict(old, description="two")


def remote(card):
    payload = dict(version="1", firmwares=[card, dict(id="other")])
    return {"content": base64.b64encode(json.dumps(payload).encode()), "sha": "rev1"}


win = SimpleNamespace(
    is_dev=True,
    pending_cards={},
    save_settings=lambda: None,
    inp_cards=QLineEdit("test/catalog"),
    inp_branch=QLineEdit("preview"),
    inp_cards_token=QLineEdit(""),
)
assert not Phone.sync_cards(win, [old], [new])[0]
assert win.pending_cards["demo"] == [old, new]
win.inp_cards_token.setText("fake")


def serve(path, token, body=None):
    if body:
        serve.content = body["content"]
        return {"commit": {"sha": "b" * 40}}
    if path.endswith("b" * 40):
        return {"content": serve.content}
    return remote(dict(old, author="B"))


with patch.object(api, "request", side_effect=serve) as request, patch.object(
    QMessageBox, "question", return_value=QMessageBox.Yes
):
    from PySide6.QtWidgets import QWidget

    widget = QWidget()
    for k, v in vars(win).items():
        setattr(widget, k, v)
    assert api.send(widget)[0] and not win.pending_cards
    get, put, verify = request.call_args_list
    assert verify.args[0].endswith("ref=" + "b" * 40)
    assert get.args[0].endswith("firmware/catalog.json?ref=preview")
    body = put.args[2]
    assert body["sha"] == "rev1" and body["branch"] == "preview"
    assert json.loads(base64.b64decode(body["content"]))["firmwares"] == [
        dict(new, author="B"),
        dict(id="other"),
    ]
for card, update in [
    (dict(old, description="other"), new),
    (dict(old, author="B"), None),
    (old, dict(new, bin="test.bin")),
]:
    with patch.object(api, "request", return_value=remote(card)) as request:
        try:
            api.sync("test/catalog", "preview", "fake", {"demo": [old, update]})
        except api.SyncError:
            pass
        else:
            raise AssertionError()
        assert request.call_count == 1
with patch.object(
    api,
    "request",
    side_effect=[remote(old), {"commit": {"sha": "a" * 40}}, remote(old)],
):
    job = api.Upload(("test/catalog", "preview", "fake", {"demo": [old, new]}))
    job.run()
    assert not job.result[0] and "другую версию" in job.result[1]
print(
    "Catalog sync, retry, read-back mismatch, conflict and file isolation checks passed"
)
