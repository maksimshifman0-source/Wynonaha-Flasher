"""Bundle only this build's USB status and stopwatch examples with the Android preview."""

from pathlib import Path
import base64
import hashlib
import zlib

root = Path(__file__).resolve().parent
for env, module, marker in [
    ("esp32-s3-devkitc-1", "status_image", b"Wynonaha USB Status"),
    ("stopwatch", "stopwatch_image", b"Wynonaha Stopwatch"),
]:
    output = root / ".pio/build" / env
    boot = (output / "bootloader.bin").read_bytes()
    table = (output / "partitions.bin").read_bytes()
    app = (output / "firmware.bin").read_bytes()
    assert marker in app
    assert all(part[0] == 233 and part[12:14] == b"\x09\x00" for part in (boot, app))
    assert len(boot) <= 0x8000 and len(table) <= 0x1000 and len(app) <= 0x180000
    assert table[64:72] == bytes.fromhex("aa50000000000100")
    image = (boot.ljust(0x8000, b"\xff") + table).ljust(0x10000, b"\xff") + app
    image += b"\xff" * (-len(image) % 4)
    data = base64.b64encode(zlib.compress(image, 9))
    (root.parents[1] / f"app/{module}.py").write_text(
        f"DATA = {data!r}\nSIZE = {len(image)}\nSHA256 = {hashlib.sha256(image).hexdigest()!r}\nMD5 = {hashlib.md5(image).digest()!r}\n"
    )
