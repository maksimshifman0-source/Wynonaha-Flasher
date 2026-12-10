"""Проверка и установка обновлений через GitHub Releases."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QApplication, QMessageBox, QProgressDialog

REPO = "maksimshifman0-source/Wynonaha-Flasher"
APP_VERSION = "0.3"  # обновлять вручную при выпуске релиза


def _ver_tuple(s):
    parts = re.findall(r"\d+", str(s))
    return tuple(int(p) for p in parts) or (0,)


def _pick_asset(assets):
    if sys.platform == "win32":
        # сначала установщик, затем портативный exe
        for a in assets:
            if a.get("name", "").lower().endswith("-setup-windows.exe"):
                return a
        for a in assets:
            if a.get("name", "").lower().endswith(".exe"):
                return a
        return None
    for a in assets:
        if a.get("name", "").lower().endswith("-linux"):
            return a
    return None


class UpdateChecker(QObject):
    update_found = Signal(dict)

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        try:
            req = urllib.request.Request(
                f"https://api.github.com/repos/{REPO}/releases/latest",
                headers={"User-Agent": "WynonahaFlasher-Updater"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                release = json.load(resp)
        except Exception:
            return  # нет сети, лимит API и т.д. — молча выходим
        tag = str(release.get("tag_name", ""))
        if _ver_tuple(tag) <= _ver_tuple(APP_VERSION):
            return
        asset = _pick_asset(release.get("assets", []))
        if asset is None:
            return
        self.update_found.emit({
            "tag": tag,
            "name": asset.get("name", "update"),
            "url": asset.get("browser_download_url", ""),
            "size": asset.get("size", 0),
        })


class Downloader(QObject):
    progress = Signal(int)
    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(self, url, dest):
        super().__init__()
        self.url, self.dest = url, dest

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        try:
            req = urllib.request.Request(
                self.url, headers={"User-Agent": "WynonahaFlasher-Updater"})
            with urllib.request.urlopen(req, timeout=30) as resp, \
                    open(self.dest, "wb") as f:
                total = int(resp.headers.get("Content-Length", 0))
                got = 0
                while True:
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
                    if total:
                        self.progress.emit(int(got * 100 / total))
            self.finished_ok.emit(self.dest)
        except Exception as e:
            self.failed.emit(str(e))


def _offer_update(window, info):
    ans = QMessageBox.question(
        window,
        "Обновление",
        f"Доступна версия {info['tag']} (установлена {APP_VERSION}).\n"
        f"Файл: {info['name']}\n\nСкачать и обновить?",
        QMessageBox.Yes | QMessageBox.No,
    )
    if ans != QMessageBox.Yes:
        return

    if sys.platform == "win32":
        dest = os.path.join(tempfile.gettempdir(), info["name"])
        install = lambda path: os.startfile(path)  # noqa: E731
        after = ("Установщик запущен. Закройте приложение и следуйте "
                 "шагам установки — она обновит программу поверх старой.")
    else:
        base = (os.path.dirname(sys.executable)
                if getattr(sys, "frozen", False)
                else os.path.expanduser("~/Downloads"))
        dest = os.path.join(base, info["name"])
        install = _install_linux_binary
        after = "Бинарник обновлён. Приложение перезапускается."

    prog = QProgressDialog("Скачивание обновления…", "Отмена", 0, 100, window)
    prog.setWindowTitle("Обновление")
    prog.setMinimumDuration(0)
    prog.setWindowModality(1)

    dl = Downloader(info["url"], dest)
    window._downloader = dl  # держим ссылку, чтобы сборщик не убил

    def on_ok(path):
        prog.close()
        try:
            install(path)
            QMessageBox.information(window, "Обновление", after)
        except Exception as e:
            QMessageBox.warning(window, "Обновление",
                                f"Не удалось установить: {e}")
        if sys.platform != "win32":
            QApplication.quit()

    def on_fail(err):
        prog.close()
        QMessageBox.warning(window, "Обновление",
                            f"Ошибка скачивания: {err}")

    dl.progress.connect(prog.setValue)
    dl.finished_ok.connect(on_ok)
    dl.failed.connect(on_fail)
    prog.canceled.connect(lambda: None)  # упрощённо: докачаем, файл не критичен
    dl.start()


def _install_linux_binary(path):
    if getattr(sys, "frozen", False):
        exe = sys.executable
        os.replace(exe, exe + ".old")
        shutil.move(path, exe)
        os.chmod(exe, 0o755)
        subprocess.Popen([exe])
    else:
        os.chmod(path, 0o755)
        subprocess.Popen([path])


def schedule_update_check(window, delay_ms=4000):
    checker = UpdateChecker()
    window._update_checker = checker  # не даём объекту умереть
    checker.update_found.connect(lambda info: _offer_update(window, info))
    QTimer.singleShot(delay_ms, checker.start)
