path = "app/main.py"
src = open(path, encoding="utf-8").read()

new_class = '''class FlashWorker(QThread):
    progress = Signal(str, int)
    finished = Signal(bool)
    def __init__(self, port, bin_path, chip_type):
        super().__init__()
        self.port = port
        self.bin_path = bin_path
        self.chip_type = chip_type
    def run(self):
        self.progress.emit("Стирание...", 5)
        try:
            if "S3" in (self.chip_type or ""):
                chip_val = "esp32s3"
            elif "C3" in (self.chip_type or ""):
                chip_val = "esp32c3"
            else:
                chip_val = "esp32s3"
            subprocess.run(
                [sys.executable, "-m", "esptool", "--chip", chip_val, "--port", self.port, "erase-flash"],
                capture_output=True, text=True, timeout=120
            )
            self.progress.emit("Запись (0%)...", 10)
            proc = subprocess.Popen(
                [sys.executable, "-m", "esptool", "--chip", chip_val, "--port", self.port,
                 "--baud", "460800", "write-flash", "0x0", self.bin_path],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1
            )
            for line in proc.stdout:
                if "%" in line and "(" in line:
                    try:
                        pct = int(line.split("(")[-1].split("%")[0].strip())
                        self.progress.emit(f"Запись ({pct}%)...", 10 + int((pct / 100) * 85))
                    except: pass
            proc.wait()
            if proc.returncode == 0:
                self.progress.emit("Готово!", 100)
                self.finished.emit(True)
            else:
                self.progress.emit("Ошибка", 0)
                self.finished.emit(False)
        except Exception as e:
            self.progress.emit(f"Ошибка: {e}", 0)
            self.finished.emit(False)

'''

start = src.index("class FlashWorker")
end = src.index("# --- 3. МОНИТОР ---")
src = src[:start] + new_class + src[end:]
open(path, "w", encoding="utf-8").write(src)
print("OK, патч применён")
