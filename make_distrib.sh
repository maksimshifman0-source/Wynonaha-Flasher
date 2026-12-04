#!/bin/bash
set -e
cd "$(dirname "$0")"
[ -d dist/wynonaha-flasher ] || { echo "Сначала ./build_linux.sh"; exit 1; }

OUT="Wynonaha-Flasher-User"
rm -rf "$OUT" && mkdir -p "$OUT"

# Сборка
cp -r dist/wynonaha-flasher "$OUT/app"

# Установщик
cat > "$OUT/install.sh" << 'EOF2'
#!/bin/bash
set -e
cd "$(dirname "$0")"
DEST="$HOME/.local/share/wynonaha-flasher-user"
rm -rf "$DEST"
mkdir -p "$DEST"
cp -r app/. "$DEST/"
chmod +x "$DEST/wynonaha-flasher"

ICONS_DIR="$HOME/.local/share/icons/hicolor/256x256/apps"
mkdir -p "$ICONS_DIR" "$HOME/.local/share/applications"
cp app/_internal/assets/icon.png "$ICONS_DIR/wynonaha-flasher-user.png" 2>/dev/null || true

cat > "$HOME/.local/share/applications/wynonaha-flasher-user.desktop" <<EOF3
[Desktop Entry]
Type=Application
Name=Wynonaha Flasher
Comment=Прошивка ESP32
Exec=$DEST/wynonaha-flasher
Icon=wynonaha-flasher-user
Terminal=false
Categories=Development;Utility;
EOF3

update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
gtk-update-icon-cache -f -t ~/.local/share/icons/hicolor 2>/dev/null || true
echo "Готово! Wynonaha Flasher в меню приложений."
EOF2
chmod +x "$OUT/install.sh"

# README
cat > "$OUT/README.txt" << 'EOF2'
Wynonaha Flasher — установка
1. Нажми «Установить» (двойной клик по иконке).
   Если система спросит — выбери «Выполнить / Доверять».
2. Если клик не сработал: открой папку в терминале и запусти ./install.sh
3. Программа появится в меню приложений.
EOF2

# Иконка-установщик на видном месте
cat > "$OUT/Установить.desktop" << EOF2
[Desktop Entry]
Type=Application
Name=Установить
Comment=Установить Wynonaha Flasher
Exec=$PWD/install.sh
Path=$PWD
Terminal=true
Icon=applications-system
Categories=Utility;
EOF2
chmod +x "$OUT/Установить.desktop"
gio set "$OUT/Установить.desktop" metadata::trusted true 2>/dev/null || true

# Архив для раздачи
ARCH="wynonaha-flasher-user-$(date +%Y-%m-%d).tar.gz"
tar -czf "$ARCH" "$OUT"
ls -lh "$ARCH"
echo "Папка: $PWD/$OUT, архив: $PWD/$ARCH"
