path = "app/main.py"
src = open(path, encoding="utf-8").read()

anchor = "    def create_flash_tab(self):"
close_code = '''    def closeEvent(self, event):
        # Останавливаем монитор
        if self.monitor_worker is not None:
            try:
                self.monitor_worker.running = False
                self.monitor_worker.wait(3000)
            except Exception:
                pass
        # Останавливаем прошивку, если идёт
        fw = getattr(self, "flash_worker", None)
        if fw is not None and fw.isRunning():
            try:
                fw.wait(3000)
            except Exception:
                pass
        # Останавливаем детекторы портов
        for d in self.detectors:
            try:
                d.wait(2000)
            except Exception:
                pass
        super().closeEvent(event)

'''
idx = src.index(anchor)
src = src[:idx] + close_code + src[idx:]
open(path, "w", encoding="utf-8").write(src)
print("OK, патч применён")
