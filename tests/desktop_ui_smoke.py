"""Headless Qt smoke test: switch both themes, persist settings, reopen."""
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication
from app import main

app = QApplication([])
with tempfile.TemporaryDirectory() as tmp:
    settings = Path(tmp) / "config" / "settings.json"
    legacy = Path(tmp) / "legacy.json"
    legacy.write_text(json.dumps({"theme": "dark", "catalog_url": ""}), encoding="utf-8")
    with patch.object(main, "SETTINGS_FILE", str(settings)), patch.object(main, "_legacy_settings", str(legacy)), patch.object(main, "BASE_DIR", tmp), patch.object(main.serial.tools.list_ports, "comports", return_value=[]):
        w = main.MainWindow()
        w.show()
        w.tabs.setCurrentIndex(w.tabs.count() - 1)
        tab = w.tabs.currentIndex()
        for theme, button, color in [
            ("light", w._theme_light, "#f0f0f0"),
            ("dark", w._theme_dark, "#252525"),
            ("light", w._theme_light, "#f0f0f0"),
        ]:
            button.click()
            app.processEvents()
            assert w.theme_name == theme, theme
            assert app.palette().color(QPalette.Window).name() == color
            assert w.tabs.currentIndex() == tab
            assert w._theme_light.isChecked() == (theme == "light")
            assert w._theme_dark.isChecked() == (theme == "dark")
            assert main.THEMES[theme]["card_bg"] in w._card_widget.styleSheet()
            assert main.THEMES[theme]["monitor_bg"] in w.monitor_log.styleSheet()
            assert json.loads(settings.read_text(encoding="utf-8"))["theme"] == theme
        w._auto_scan_timer.stop()
        w.close()
        w2 = main.MainWindow()
        assert w2.theme_name == "light"
        assert w2._theme_light.isChecked()
        assert app.palette().color(QPalette.Window).name() == "#f0f0f0"
        w2._auto_scan_timer.stop()
        w2.close()

print("Theme switching and persistence passed")
