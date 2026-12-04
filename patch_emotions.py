import os, re, sys, shutil

PROJ = os.path.expanduser("~/Desktop/wynonaha-for-windows")
MAIN = os.path.join(PROJ, "app", "main.py")

src = open(MAIN, encoding="utf-8").read()
backup = MAIN + ".bak_emopatch"
if not os.path.exists(backup):
    shutil.copy2(MAIN, backup)
    print(f"бэкап: {backup}")

changed = []

NEW_EMOTIONS = ('CUSTOM_EMOTIONS = ["Нейтрально", "Радость", "Радость 2", "Смех", "Грусть", '
 '"Плач", "Плач 2", "Злость", "Злость 2", "Злость 3", "Сон", "Дремота", "Удивление", '
 '"Влюблённость", "Влюблённость 2", "Подмигивание", "Смущение", "Скука", "Головокружение", '
 '"Пение", "Улыбка", "Сакура", "Пчёлка", "Полиция", "Дождь", "UwU"]')

src2, n = re.subn(r'CUSTOM_EMOTIONS = \[.*?\]', NEW_EMOTIONS, src, count=1, flags=re.S)
if n:
    changed.append("CUSTOM_EMOTIONS -> 26 эмоций")
src = src2

NEW_MAP = """    FW_EMOTION_MAP = {
        "Нейтрально": "idle",
        "Радость": "happy",
        "Радость 2": "happy_2",
        "Смех": "laugh",
        "Грусть": "sad",
        "Плач": "cry",
        "Плач 2": "cry2",
        "Сон": "sleep",
        "Дремота": "sleepy",
        "Удивление": "surprise",
        "Пение": "sing",
        "Злость": "angry",
        "Злость 2": "angry2",
        "Злость 3": "angry3",
        "Влюблённость": "love",
        "Влюблённость 2": "love2",
        "Улыбка": "smile",
        "Сакура": "sakura",
        "Пчёлка": "bee",
        "Полиция": "police",
        "Дождь": "rain",
        "UwU": "UwU",
    }"""

if '"Пчёлка"' in src:
    print("[!] карта FW_EMOTION_MAP уже пропатчена — пропускаю")
else:
    src2, n = re.subn(r'    FW_EMOTION_MAP = \{.*?\n    \}', NEW_MAP, src, count=1, flags=re.S)
    if n:
        changed.append("FW_EMOTION_MAP -> 22 состояния")
        src = src2
    else:
        sys.exit("не нашёл блок FW_EMOTION_MAP — правь вручную")

MOVIE_METHOD = """    def _start_preview_movie(self, emo):
        \"\"\"Крутит анимированный GIF эмоции из assets/emotions, если он есть.\"\"\"
        from PySide6.QtGui import QMovie
        from PySide6.QtCore import QSize
        path = os.path.normpath(os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "..", "assets", "emotions", f"{emo}.gif"))
        movie = getattr(self, "preview_movie", None)
        if movie is not None and getattr(movie, "_wpath", None) == path:
            return True  # нужная гифка уже крутится
        if not os.path.exists(path):
            self.preview_movie = None
            return False
        movie = QMovie(path)
        movie.setCacheMode(QMovie.CacheAll)
        mw = self.preview_label.width() or 260
        mh = self.preview_label.height() or 260
        movie.setScaledSize(QSize(min(mw, mh), min(mw, mh)))
        self.preview_label.setMovie(movie)
        movie.start()
        self.preview_movie = movie
        self.preview_movie._wpath = path
        return True

"""

if "_start_preview_movie" in src:
    print("[!] QMovie-метод уже вставлен — пропускаю")
else:
    src2, n = re.subn(r'    def update_preview\(self\):', MOVIE_METHOD + '    def update_preview(self):', src, count=1)
    if n:
        changed.append("_start_preview_movie добавлен")
        src = src2

OLD_BLOCK = """        pm2 = (self.draw_screen_preview(w, h, mono, emo)
               if kind == "Компаньон (базовая)"
               else self.draw_kind_screen_preview(w, h, mono, kind))
        self.preview_label.setText("")
        self.preview_label.setPixmap(pm2)"""
NEW_BLOCK = """        if kind == "Компаньон (базовая)" and self._start_preview_movie(emo):
            pass
        else:
            if getattr(self, "preview_movie", None) is not None:
                self.preview_movie.stop()
                self.preview_movie = None
            self.preview_label.setMovie(None)
            pm2 = (self.draw_screen_preview(w, h, mono, emo)
                   if kind == "Компаньон (базовая)"
                   else self.draw_kind_screen_preview(w, h, mono, kind))
            self.preview_label.setText("")
            self.preview_label.setPixmap(pm2)"""

if 'self._start_preview_movie(emo)' in src:
    print("[!] ветка QMovie в update_preview уже есть — пропускаю")
else:
    if OLD_BLOCK in src:
        src = src.replace(OLD_BLOCK, NEW_BLOCK, 1)
        changed.append("update_preview -> гифка/фоллбэк")
    else:
        sys.exit("не нашёл блок отрисовки в update_preview — правь вручную")

GUARD = """    def preview_animate(self):
        if getattr(self, "preview_movie", None) is not None:
            return
"""
if re.search(r'def preview_animate\(self\):\n        if getattr\(self, "preview_movie"', src):
    print("[!] guard в preview_animate уже стоит — пропускаю")
else:
    src2, n = re.subn(r'    def preview_animate\(self\):\n', GUARD, src, count=1)
    if n:
        changed.append("guard в preview_animate")
        src = src2

open(MAIN, "w", encoding="utf-8").write(src)
print("патч применён:")
for c in changed:
    print("  +", c)
print("запусти приложение и проверь превью в «Кастоме»")
