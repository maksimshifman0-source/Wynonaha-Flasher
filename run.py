import sys
import os

if "--esptool-worker" in sys.argv:
    i = sys.argv.index("--esptool-worker")
    sys.argv = [sys.argv[0]] + sys.argv[i + 1:]
    try:
        from esptool.cmdline import main
    except Exception:
        import esptool
        main = esptool.main
    try:
        main()
        sys.exit(0)
    except SystemExit as e:
        sys.exit(e.code if isinstance(e.code, int) else 0)
    except Exception as e:
        print(f"esptool error: {e}")
        sys.exit(1)

import multiprocessing
if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.path.append(os.path.join(os.path.dirname(__file__), "app"))
    from app.main import MainWindow
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())
