#!/usr/bin/env python3
"""GUI-установщик Wynonaha Flasher — логотип как фон на всех страницах."""
import os, sys, shutil, subprocess, threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

APP = "Wynonaha Flasher"
SRC = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser("~")
W, H = 560, 430
IGNORE = shutil.ignore_patterns("venv", ".git", "__pycache__", "*.pyc", "dist*")

DARK = "#121212"
PANEL = "#1a1a1a"
FG = "#f0f0f0"
SUB = "#9a9a9a"


def find_logo():
    for c in ("assets/logo.png", "logo.png", "assets/icon.png"):
        p = os.path.join(SRC, c)
        if os.path.isfile(p):
            return p
    return None


class Installer(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"Установка {APP}")
        self.geometry(f"{W}x{H}")
        self.resizable(False, False)
        self.dest = os.path.join(HOME, "WynonahaFlasher")

        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TButton", background="#3a3a3a", foreground="white", padding=7)
        style.map("TButton", background=[("active", "#505050")])
        style.configure("TProgressbar", troughcolor="#222222", background="#2b5c2b")

        self.canvas = tk.Canvas(self, width=W, height=H, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self._bg = self.make_bg()

        self.page_welcome()

    # --- фон: логотип в режиме cover, затемнённый
    def make_bg(self):
        path = find_logo()
        if not path:
            return None
        try:
            from PIL import Image, ImageTk, ImageEnhance
            im = Image.open(path).convert("RGB")
            ratio = max(W / im.width, H / im.height)
            im = im.resize((int(im.width * ratio) + 1, int(im.height * ratio) + 1))
            left = (im.width - W) // 2
            top = (im.height - H) // 2
            im = im.crop((left, top, left + W, top + H))
            im = ImageEnhance.Brightness(im).enhance(0.45)
            return ImageTk.PhotoImage(im)
        except Exception:
            return None

    def draw_bg(self):
        self.canvas.delete("all")
        if self._bg:
            self.canvas.create_image(0, 0, image=self._bg, anchor="nw")
        else:
            self.canvas.configure(bg=DARK)

    # --- 1. Приветствие: только логотип и подпись снизу по центру
    def page_welcome(self):
        self.draw_bg()
        self.canvas.create_text(W / 2, 335, justify="center", anchor="center",
                                width=520, fill=SUB, font=("Sans", 9), text=(
            "Приложение будет установлено, создано окружение, "
            "поставлены зависимости и добавлены ярлыки "
            "в меню приложений и на рабочий стол."))
        btn = ttk.Button(self.canvas, text="Далее →", command=self.page_dest)
        self.canvas.create_window(W / 2, 390, window=btn)

    # --- 2. Папка установки
    def page_dest(self):
        self.draw_bg()
        self.canvas.create_text(W / 2, 70, text="Куда установить?",
                                font=("Sans", 15, "bold"), fill=FG)
        row = tk.Frame(self.canvas, bg=DARK)
        self.dest_var = tk.StringVar(value=self.dest)
        e = tk.Entry(row, textvariable=self.dest_var, width=40, bg=PANEL, fg=FG,
                     insertbackground=FG, relief="flat")
        e.pack(side="left", ipady=5, fill="x", expand=True)
        ttk.Button(row, text="Обзор…", command=self.browse).pack(side="left", padx=(8, 0))
        self.canvas.create_window(W / 2, 140, window=row)
        self.canvas.create_window(90, 395,
            window=ttk.Button(self.canvas, text="← Назад", command=self.page_welcome))
        self.canvas.create_window(W - 95, 395,
            window=ttk.Button(self.canvas, text="Установить →", command=self.page_install))

    def browse(self):
        d = filedialog.askdirectory(initialdir=HOME, title="Папка установки")
        if d:
            self.dest_var.set(os.path.join(d, "WynonahaFlasher"))

    # --- 3. Процесс
    def page_install(self):
        self.dest = self.dest_var.get()
        if self.dest != SRC and os.path.exists(self.dest) and os.listdir(self.dest):
            if not messagebox.askyesno("Папка не пуста", f"Папка {self.dest} уже существует.\nПродолжить установку туда?"):
                return
        self.draw_bg()
        self.canvas.create_text(W / 2, 60, text="Установка…",
                                font=("Sans", 15, "bold"), fill=FG)
        self.progress = ttk.Progressbar(self.canvas, mode="indeterminate", length=500)
        self.canvas.create_window(W / 2, 105, window=self.progress)
        self.log = tk.Text(self.canvas, width=66, height=16, bg="#0e0e0e", fg="#d4d4d4",
                           font=("Monospace", 9), relief="flat")
        self.canvas.create_window(W / 2, 265, window=self.log)
        self.log.configure(state="disabled")
        self.progress.start(12)
        threading.Thread(target=self.do_install, daemon=True).start()

    def say(self, msg):
        def _():
            self.log.configure(state="normal")
            self.log.insert("end", msg + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
        self.after(0, _)

    def run(self, cmd):
        self.say("$ " + " ".join(cmd))
        p = subprocess.run(cmd, cwd=self.dest, capture_output=True, text=True)
        out = (p.stdout or "") + (p.stderr or "")
        if out.strip():
            self.say(out.strip())
        if p.returncode != 0:
            raise RuntimeError(f"Команда завершилась с ошибкой {p.returncode}")

    def do_install(self):
        try:
            if self.dest != SRC:
                self.say("Копирую файлы…")
                if os.path.exists(self.dest):
                    shutil.rmtree(self.dest)
                shutil.copytree(SRC, self.dest, ignore=IGNORE)
            if not os.path.isfile(os.path.join(self.dest, "venv/bin/python")):
                self.run([sys.executable, "-m", "venv", "venv"])
            pip = os.path.join(self.dest, "venv/bin/pip")
            self.run([pip, "install", "--quiet", "--upgrade", "pip"])
            self.run([pip, "install", "--quiet", "-r", "requirements.txt"])
            self.create_shortcuts()
            self.after(0, self.page_done)
        except Exception as e:
            self.after(0, lambda: messagebox.showerror("Ошибка установки", str(e)))

    def create_shortcuts(self):
        icon = ""
        for c in (os.path.join(self.dest, "assets/icon.png"),
                  os.path.join(self.dest, "assets/logo.png"),
                  os.path.join(self.dest, "emotions_grid.png")):
            if os.path.isfile(c):
                icon = c
                break
        apps = os.path.join(HOME, ".local/share/applications")
        desk = os.path.join(HOME, "Desktop")
        os.makedirs(apps, exist_ok=True)
        os.makedirs(desk, exist_ok=True)
        entry = (f"[Desktop Entry]\nType=Application\nName={APP}\n"
                 f"Comment=Прошивка ESP32\n"
                 f"Exec={self.dest}/venv/bin/python {self.dest}/run.py\n"
                 f"Path={self.dest}\nIcon={icon}\nTerminal=false\n"
                 f"Categories=Development;Utility;\nStartupWMClass=WynonahaFlasher\n")
        p1 = os.path.join(apps, "wynonaha-flasher.desktop")
        with open(p1, "w") as f:
            f.write(entry)
        shutil.copy(p1, os.path.join(desk, "wynonaha-flasher.desktop"))
        os.chmod(os.path.join(desk, "wynonaha-flasher.desktop"), 0o755)

    # --- 4. Готово
    def page_done(self):
        self.draw_bg()
        self.canvas.create_text(W / 2, 90, text="Установка завершена!",
                                font=("Sans", 16, "bold"), fill=FG)
        self.canvas.create_text(W / 2, 135, justify="center", fill=FG, text=(
            f"Установлено в {self.dest}\n"
            "Ярлыки: меню приложений и рабочий стол."))
        row = tk.Frame(self.canvas, bg=DARK)
        ttk.Button(row, text="Запустить приложение", command=self.launch).pack(side="left", padx=5)
        ttk.Button(row, text="Готово", command=self.destroy).pack(side="left", padx=5)
        self.canvas.create_window(W / 2, 300, window=row)

    def launch(self):
        subprocess.Popen([f"{self.dest}/venv/bin/python", f"{self.dest}/run.py"], cwd=self.dest)
        self.destroy()


if __name__ == "__main__":
    try:
        import tkinter
    except Exception:
        print("Не хватает tkinter. На Ubuntu/Debian: sudo apt install python3-tk")
        sys.exit(1)
    Installer().mainloop()
