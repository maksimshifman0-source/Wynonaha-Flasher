"""Regression test: an active Flash button does not bypass the USB preflight."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

# Test the actual Phone methods without Qt/device I/O. The full UI tests also
# check the button and actual writer dispatch via the simulated USB bridge.
source = Path(__file__).resolve().parents[1] / "app" / "mobile.py"
tree = ast.parse(source.read_text(encoding="utf-8"))
phone = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Phone")
methods = [n for n in phone.body if isinstance(n, ast.FunctionDef) and n.name in
           ("flash_click_ready", "do_flash")]
assert len(methods) == 2
test_class = ast.ClassDef(name="PhonePreflight", bases=[], keywords=[], body=methods, decorator_list=[])
namespace = {"usb_erase": SimpleNamespace(supported=Mock(), match=Mock())}
exec(compile(ast.fix_missing_locations(ast.Module(body=[test_class], type_ignores=[])), str(source), "exec"), namespace)
PhonePreflight = namespace["PhonePreflight"]
usb_erase = namespace["usb_erase"]


class FlashButtonTests(unittest.TestCase):
    def setUp(self):
        self.phone = PhonePreflight()
        p = self.phone
        p.selected_fw = {"id": "test", "chip": "ESP32-S3"}
        p.busy = False
        p.import_job = None
        p.pending_action = None
        p.detectors = []
        p.host_usb = True
        p.personal = object()
        p.usb_device = Mock(return_value={"id": 42})
        p.text_for = lambda ru, en: en
        p.flash_unavailable = Mock()
        p.usb_action = Mock()
        usb_erase.supported.reset_mock()
        usb_erase.match.reset_mock()
        usb_erase.supported.return_value = True
        usb_erase.match.return_value = None

    def test_selected_entry_enables_preflight(self):
        self.assertTrue(self.phone.flash_click_ready())
        self.phone.do_flash()
        self.phone.flash_unavailable.assert_called_once()
        self.phone.usb_action.assert_not_called()

    def test_missing_device_explained(self):
        self.phone.usb_device.return_value = None
        self.assertTrue(self.phone.flash_click_ready())
        self.phone.do_flash()
        self.phone.flash_unavailable.assert_called_once()
        usb_erase.match.assert_not_called()
        self.phone.usb_action.assert_not_called()

    def test_unsupported_transport_explained(self):
        usb_erase.supported.return_value = False
        self.phone.do_flash()
        self.phone.flash_unavailable.assert_called_once()
        usb_erase.match.assert_not_called()
        self.phone.usb_action.assert_not_called()

    def test_approved_image_keeps_original_writer(self):
        project = object()
        usb_erase.match.return_value = project
        self.phone.do_flash()
        self.phone.usb_action.assert_called_once_with(project)
        self.phone.flash_unavailable.assert_not_called()

    def test_busy_or_pending_or_empty_never_dispatch(self):
        for attr, value in (("busy", True), ("import_job", object()),
                            ("pending_action", object()), ("selected_fw", None)):
            previous = getattr(self.phone, attr)
            setattr(self.phone, attr, value)
            self.assertFalse(self.phone.flash_click_ready())
            self.phone.do_flash()
            setattr(self.phone, attr, previous)
        self.phone.usb_action.assert_not_called()
        self.phone.flash_unavailable.assert_not_called()

    def test_desktop_preview_missing_port(self):
        self.phone.host_usb = False
        self.phone.selected_port = None
        self.phone.do_flash()
        self.phone.flash_unavailable.assert_called_once()
        self.phone.usb_action.assert_not_called()


if __name__ == "__main__":
    unittest.main()
