"""Non-destructive overlays for old and newly installed Android catalogs."""

import hashlib
from pathlib import Path
from urllib.parse import urlparse

# The part sizes and offsets are from ref/firmware.json. These projects have one
# merged ESP32-C3 image at offset zero. Never infer a target from a display name.
C3_IMAGES = {
    "danutz-38466": ("https://danutz-diy.com/api/firmware-files/49/0", 1062688),
    "danutz-51468": ("https://danutz-diy.com/api/firmware-files/80/0", 4194304),
}


def image_source(fw):
    match = C3_IMAGES.get(fw.get("id"))
    if (
        match
        and fw.get("bin") == match[0]
        and fw.get("chip") == "ESP32-C3"
        and not fw.get("stub")
        and not fw.get("custom")
    ):
        return match
    return None


def local_name(fw):
    if image_source(fw):
        return str(fw.get("id", "download")) + ".bin"
    return (fw.get("bin") or (str(fw.get("id", "download")) + ".bin")).removeprefix(
        "firmware/"
    )


def validate_c3(data, size):
    # Check the bootloader and app headers, segment bounds, ESP checksum and
    # appended digest. An HTML response or a different chip must never reach erase.
    if len(data) != size:
        raise ValueError("ESP32-C3 · BIN size mismatch")
    for start in (0, 0x10000):
        if (
            len(data) < start + 24
            or data[start] != 0xE9
            or not 1 <= data[start + 1] <= 16
            or data[start + 12 : start + 14] != b"\x05\x00"
        ):
            raise ValueError("Invalid ESP32-C3 image")
        pos = start + 24
        checksum = 0xEF
        for _ in range(data[start + 1]):
            length = int.from_bytes(data[pos + 4 : pos + 8], "little")
            pos += 8
            if pos + length > len(data):
                raise ValueError("Incomplete ESP32-C3 segment")
            for value in data[pos : pos + length]:
                checksum ^= value
            pos += length
        end = (pos + 16) & ~15
        if end > len(data) or data[end - 1] != checksum:
            raise ValueError("Invalid ESP32-C3 checksum")
        if (
            data[start + 23] != 1
            or hashlib.sha256(data[start:end]).digest() != data[end : end + 32]
        ):
            raise ValueError("Invalid ESP32-C3 digest")


def remote_host(fw):
    value = fw.get("bin") or ""
    return urlparse(value).hostname if value.startswith("https://") else None


# Reference boards illustrate a chip family, not a promise of compatibility.
FAMILY = {
    "ESP32": ("esp32.png", "Espressif DevKitM-1"),
    "ESP32-C3": ("esp32-c3.png", "Espressif C3-DevKitM-1"),
    "ESP32-C5": ("esp32-c5.png", "Espressif C5-DevKitC-1"),
    "ESP32-S3": ("esp32-s3.png", "Espressif S3-DevKitC-1"),
    "ESP32-P4": ("esp32-p4.png", "Espressif P4-Function-EV-Board"),
}
MODELS = {
    "arduino nesso n1": ("nesso.png", "Arduino Nesso N1", "AMOLED 1.14″"),
    "m5stack core2": ("core2.webp", "M5Stack Core2", "IPS 2″ · 320×240"),
    "m5stack cplus1 1": ("stick.webp", "M5StickC Plus", "TFT 1.14″ · 135×240"),
    "lilygo t display s3 touch": (
        "touch.png",
        "LILYGO T-Display S3 Touch",
        "1.9″ · 170×320",
    ),
    "lilygo t display s3": ("tdisplay.jpg", "LILYGO T-Display S3", "1.9″ · 170×320"),
    "lilygo t embed": ("embed.png", "LILYGO T-Embed", "IPS 1.9″ · 170×320"),
    "esp32 s3 devkitc 1": ("esp32-s3.png", "Espressif S3-DevKitC-1", ""),
}
MEDIA = Path(__file__).parent / "boards"


def board(fw):
    name = fw.get("name", "").casefold()
    for key, (photo, title, display) in MODELS.items():
        if name.endswith(" " + key):
            return photo, title, display, False
    if "m5stack core4mb" in name or "m5stack core16mb" in name:
        return "basic.webp", "M5Stack Basic", "", True
    chip = fw.get("chip", "").split(" (")[0]
    photo, title = FAMILY.get(chip, ("", chip))
    return photo, title, "", True


def details(fw, lang):
    """Use only the author's metadata and documented board characteristics."""
    info = {
        "danutz-38466": (
            "Карманная игровая консоль с локальной многопользовательской игрой.",
            "Handheld console with local multiplayer.",
            "مقامی ملٹی پلیئر کے لیے دستی گیم کنسول۔",
            "OLED I²C · 3 buttons · ESP-NOW",
        ),
        "danutz-51468": (
            "Управление автоматической кормушкой для рыб. Тип привода автор не указал.",
            "Automatic fish feeder. The author does not specify the actuator.",
            "مچھلیوں کو خودکار خوراک دینے کا نظام۔ موٹر کی قسم درج نہیں۔",
            "",
        ),
        "danutz-22306": (
            "Голосовой помощник. Маркировка файла S3 расходится с чипом C3 в каталоге.",
            "Voice assistant. The S3 filename conflicts with the C3 catalog entry.",
            "صوتی معاون۔ فائل کا S3 نام فہرست کے C3 سے مختلف ہے۔",
            "",
        ),
        "danutz-54505": (
            "Карманное устройство с экранным меню.",
            "Handheld device with an on-screen menu.",
            "اسکرین مینو والا دستی آلہ۔",
            "OLED SSD1306 · 128×64",
        ),
    }.get(fw.get("id"))
    desc = fw.get("description") or fw.get("summary") or ""
    modules = fw.get("modules")
    if isinstance(modules, list):
        modules = " · ".join(map(str, modules))
    if info:
        text = info[{"en": 1, "ur": 2}.get(lang, 0)]
        if fw.get("id") == "danutz-38466" and "Part\tPin" in desc:
            # Keep the original table readable in a narrow RTL layout.
            table = desc.split("Part\tPin", 1)[1]
            desc = "\n".join(
                "\u200e" + line.strip().replace("\t", " · ")
                for line in table.splitlines()
                if line.strip()
            )
        if desc and desc.strip().lower() != "test":
            text += "\n" + desc
        desc = text
        modules = modules or info[3]
        if fw.get("id") == "danutz-38466":
            modules = modules.replace(
                "3 buttons", {"ru": "3 кнопки", "ur": "۳ بٹن"}.get(lang, "3 buttons")
            )
    if not modules:
        modules = board(fw)[2]
    if not modules and "oled" in fw.get("name", "").lower():
        modules = "OLED"
    if not modules:
        for display in ("ILI9341", "ST7789"):
            if display in fw.get("name", "").upper():
                modules = display
    return desc, modules or ""
