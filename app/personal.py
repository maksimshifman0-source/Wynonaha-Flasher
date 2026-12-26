"""Device-only BIN imports. No shared catalog entries, remote URLs or Git paths."""

import hashlib
import json
import os
from pathlib import Path
import tempfile
from PySide6.QtCore import QFile, QIODevice, QThread, QUrl

CHIPS = {
    0: "ESP32",
    2: "ESP32-S2",
    5: "ESP32-C3",
    9: "ESP32-S3",
    12: "ESP32-C2",
    13: "ESP32-C6",
    16: "ESP32-H2",
    18: "ESP32-P4",
    23: "ESP32-C5",
}
MAX_SIZE = 64 * 1024 * 1024


def data_root():
    # The Android activity supplies Context.getNoBackupFilesDir(). Desktop
    # phone preview has its own user directory, never the project checkout.
    root = os.getenv("WYNONAHA_LOCAL_DIR")
    if not root and os.getenv("ANDROID_PRIVATE"):
        root = Path(os.environ["ANDROID_PRIVATE"]).parent / "no_backup"
    return (Path(root) if root else Path.home() / ".wynonaha") / "personal"


def inspect_image(header):
    """Distinguish a combined zero-offset image from an app-only BIN."""
    for offset in (0, 0x1000):
        boot = header[offset : offset + 24]
        if len(boot) < 24 or boot[0] != 0xE9 or not 1 <= boot[1] <= 16:
            continue
        chip = CHIPS.get(int.from_bytes(boot[12:14], "little"))
        if not chip:
            continue
        # The existing writer erases and writes at 0. Only enable it for
        # standard merged images containing a matching application partition.
        table = header[0x8000:0x9000]
        for i in range(0, len(table) - 31, 32):
            if table[i : i + 3] != b"\xaa\x50\x00":
                continue
            start = int.from_bytes(table[i + 4 : i + 8], "little")
            app = header[start : start + 24]
            if (
                start >= 0x10000
                and len(app) == 24
                and app[0] == 0xE9
                and app[12:14] == boot[12:14]
            ):
                return chip, True
        return chip, False
    return "", False


class Library:
    def __init__(self, root):
        self.root = Path(root)
        self.items = {}
        if self.root.is_dir():
            for metadata in sorted(
                self.root.glob("*.json"),
                key=lambda path: path.stat().st_mtime,
                reverse=True,
            ):
                try:
                    record = json.loads(metadata.read_text(encoding="utf-8"))
                    if (
                        metadata.stem != record["sha256"]
                        or not metadata.with_suffix(".bin").is_file()
                    ):
                        continue
                    self.add(record)
                except (KeyError, ValueError, TypeError, OSError):
                    continue

    def add(self, record):
        digest = record["sha256"]
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("Invalid digest")
        key = "personal-" + digest
        self.items[key] = {
            "id": key,
            "name": record["name"],
            "chip": record["chip"] or "BIN",
            "bin": digest + ".bin",
            "sha256": digest,
            "size": record["size"],
            "merged": record["merged"],
            "custom": True,
            "status": "published",
            "type": "BIN",
        }
        return key

    def path(self, fw):
        local = self.items.get(fw.get("id"))
        return self.root / local["bin"] if local else None

    def remove(self, fw):
        path = self.path(fw)
        if path is None:
            return
        path.unlink(missing_ok=True)
        path.with_suffix(".json").unlink(missing_ok=True)
        del self.items[fw["id"]]


class ImportJob(QThread):
    """Read both regular files and Android content URIs via Qt's file engine."""

    def __init__(self, root, url, name):
        super().__init__()
        self.root = Path(root)
        self.url = url
        self.name = name
        self.error = None
        self.record = None
        self.duplicate = False

    def run(self):
        try:
            self.copy()
        except (OSError, ValueError, RuntimeError) as exc:
            self.error = str(exc)

    def copy(self):
        if self.url.scheme() not in ("file", "content"):
            raise ValueError("Cannot open this file")
        path = (
            self.url.toLocalFile()
            if self.url.isLocalFile()
            else self.url.toString(QUrl.FullyEncoded)
        )
        src = QFile(path)
        if not src.open(QIODevice.ReadOnly):
            raise OSError(src.errorString())
        try:
            self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=self.root) as tmp:
                temp = Path(tmp) / "source.bin"
                checksum = hashlib.sha256()
                size = 0
                with temp.open("wb") as stream:
                    while True:
                        block = bytes(src.read(256 * 1024))
                        if src.error() != QFile.NoError:
                            raise OSError(src.errorString())
                        if not block:
                            break
                        size += len(block)
                        if size > MAX_SIZE:
                            raise ValueError("size")
                        checksum.update(block)
                        stream.write(block)
                if not size:
                    raise ValueError("size")
                digest = checksum.hexdigest()
                with temp.open("rb") as stream:
                    chip, merged = inspect_image(stream.read(1024 * 1024))
                self.record = dict(
                    name=self.name, sha256=digest, chip=chip, merged=merged, size=size
                )
                target = self.root / (digest + ".bin")
                metadata = target.with_suffix(".json")
                if target.is_file() and metadata.is_file():
                    self.duplicate = True
                    return
                pending = temp.with_suffix(".json")
                pending.write_text(
                    json.dumps(self.record, ensure_ascii=False), encoding="utf-8"
                )
                temp.replace(target)
                try:
                    pending.replace(metadata)
                except OSError:
                    target.unlink(missing_ok=True)
                    raise
        finally:
            src.close()
