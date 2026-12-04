#!/bin/bash
set -e
SRC="$(cd "$(dirname "$0")" && pwd)/dist/wynonaha-flasher"
[ -d "$SRC" ] || { echo "Сначала запусти ./build_linux.sh"; exit 1; }

DEST="$HOME/.local/share/wynonaha-flasher"
rm -rf "$DEST"
mkdir -p "$DEST"
cp -r "$SRC"/. "$DEST/"

# Админ-флаг и прошивки — из корня проекта рядом с бинарником
if [ -f "admin_mode.txt" ]; then
    cp admin_mode.txt "$DEST/"
    echo "Админ-режим включён"
else
    echo "ВНИМАНИЕ: admin_mode.txt не найден — будет пользовательский режим"
fi
if [ -d "firmware" ]; then
    cp -r firmware "$DEST/"
    echo "Каталог прошивок скопирован: $(ls firmware | wc -l) файлов"
else
    echo "ВНИМАНИЕ: папки firmware нет — каталог будет пустым"
fi

ICONS_DIR="$HOME/.local/share/icons/hicolor/256x256/apps"
mkdir -p "$ICONS_DIR" "$HOME/.local/share/applications"

ICON_SRC=""
[ -f "$DEST/_internal/assets/icon.png" ] && ICON_SRC="$DEST/_internal/assets/icon.png"
[ -z "$ICON_SRC" ] && [ -f "$DEST/assets/icon.png" ] && ICON_SRC="$DEST/assets/icon.png"
[ -n "$ICON_SRC" ] && cp "$ICON_SRC" "$ICONS_DIR/wynonaha-flasher.png"

cat > "$HOME/.local/share/applications/wynonaha-flasher.desktop" <<EOF2
[Desktop Entry]
Type=Application
Name=Wynonaha Flasher
Comment=Прошивка ESP32
Exec=$DEST/wynonaha-flasher
Icon=wynonaha-flasher
Terminal=false
Categories=Development;Utility;
StartupWMClass=WynonahaFlasher
EOF2

update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
echo "Установлено в $DEST — ищи Wynonaha Flasher в меню."
