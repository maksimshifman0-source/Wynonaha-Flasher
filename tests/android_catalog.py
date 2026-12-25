"""Offline regression tests for Android file selection and rejected downloads."""

import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import catalog_info, main
from app.catalog_data import CATALOG_JSON


class AndroidCatalog(unittest.TestCase):
    def test_reference(self):
        items = json.loads(CATALOG_JSON)["firmwares"]
        refs = json.loads(
            (Path(__file__).resolve().parents[1] / "ref/firmware.json").read_text()
        )["firmwares"]
        projects = [fw for fw in items if catalog_info.image_source(fw)]
        self.assertEqual(
            {fw["name"] for fw in projects}, {"C3 multiplayer gamebox", "Fish feeder"}
        )
        for fw in projects:
            part = next(r for r in refs if r["name"] == fw["name"])["parts"][0]
            self.assertEqual(part["offset"], 0)
            self.assertEqual(
                catalog_info.image_source(fw),
                ("https://danutz-diy.com" + part["downloadUrl"], part["sizeBytes"]),
            )
            self.assertIsNone(catalog_info.image_source(dict(fw, chip="ESP32-S3")))
            self.assertIsNone(
                catalog_info.image_source(dict(fw, bin="https://invalid.example/"))
            )
        for fw in items + main.DANUTZ_FIRMWARES:
            file, *_ = catalog_info.board(fw)
            self.assertTrue(file and (catalog_info.MEDIA / file).is_file(), fw["id"])

    def test_corrupt_response_never_erases(self):
        with tempfile.TemporaryDirectory() as tmp:
            url, size = catalog_info.C3_IMAGES["danutz-38466"]
            path = Path(tmp) / "test.bin"
            for body in (b"<html>not available", b"\x00" * size):
                response = io.BytesIO(body)
                response.geturl = lambda: url
                worker = main.FlashWorker("", str(path), "ESP32-C3", bin_url=url)
                worker.expected_c3_size = size
                results = []
                worker.finished.connect(results.append)
                with patch.object(
                    main.urllib.request, "urlopen", return_value=response
                ), patch.object(worker, "run_esptool") as command:
                    worker.run()
                    command.assert_not_called()
                self.assertEqual(results, [False])
                self.assertFalse(path.exists())

    def test_check_both_image_digests(self):
        # Minimal in-memory format fixture, never sent to any device.
        data = bytearray(0x10100)
        for start in [0, 0x10000]:
            data[start : start + 2] = bytes([0xE9, 1])
            data[start + 12] = 5
            data[start + 23] = 1
            data[start + 47] = 0xEF
            data[start + 48 : start + 80] = hashlib.sha256(
                data[start : start + 48]
            ).digest()
        catalog_info.validate_c3(data, len(data))
        for idx in [12, 47, 49, 0x10000 + 12, 0x10000 + 48]:
            bad = data.copy()
            bad[idx] ^= 1
            with self.assertRaises(ValueError):
                catalog_info.validate_c3(bad, len(data))


if __name__ == "__main__":
    unittest.main()
