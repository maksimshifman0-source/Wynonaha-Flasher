src = open("app/main.py", encoding="utf-8").read()
if "setApplicationName" not in src:
    anchor = "app = QApplication"
    assert anchor in src, "Не нашёл создание QApplication"
    i = src.index(anchor)
    j = src.index("\n", i) + 1
    src = src[:j] + '    app.setApplicationName("WynonahaFlasher")\n' + src[j:]
    open("app/main.py", "w", encoding="utf-8").write(src)
    print("setApplicationName добавлен")
else:
    print("Уже есть")
