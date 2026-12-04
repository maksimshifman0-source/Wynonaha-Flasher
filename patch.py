path = "app/main.py"
src = open(path, encoding="utf-8").read()

new_class = '''class ChipDetector(QThread):
    result_ready = Signal(str, str, bool)
    def __init__(self, port, description):
        super().__init__()
        self.port = port
        self.description = description
    def run(self):
        known_chips = ["CH340", "CH343", "CP210", "USB-SERIAL", "USB Enhanced", "USB JTAG", "USB Serial", "USB UART"]
        if not any(c in self.description for c in known_chips):
            self.result_ready.emit(self.port, "", False)
            return
        try:
            result = subprocess.run(
                [sys.executable, "-m", "esptool", "--port", self.port, "flash-id"],
                capture_output=True, text=True, timeout=25
            )
            out = (result.stdout or "") + (result.stderr or "")
            chip = ""
            flash = ""
            for line in out.splitlines():
                if "Chip type:" in line:
                    chip = line.split("Chip type:")[-1].strip()
                elif "Chip is " in line:
                    chip = line.split("Chip is")[-1].strip()
                elif "Detected flash size:" in line:
                    flash = line.split("Detected flash size:")[-1].strip()
            if chip:
                chip = chip.split("(")[0].strip()
                text = chip + (" | Flash: " + flash if flash else "")
                self.result_ready.emit(self.port, text, True)
            else:
                print("Нет ответа от чипа на порту", self.port)
                self.result_ready.emit(self.port, "", False)
        except Exception as e:
            print("Ошибка детекта", self.port, ":", e)
            self.result_ready.emit(self.port, "", False)

'''

start = src.index("class ChipDetector")
end = src.index("class FlashWorker")
src = src[:start] + new_class + src[end:]
open(path, "w", encoding="utf-8").write(src)
print("OK, патч применён")
