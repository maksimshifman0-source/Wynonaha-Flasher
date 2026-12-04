#!/bin/bash
set -e
SRC="$(cd "$(dirname "$0")" && pwd)/dist/wynonaha-flasher"
[ -d "$SRC" ] || { echo "Сначала запусти ./build_linux.sh"; exit 1; }

DEST="$HOME/.local/share/wynonaha-flasher-user"
rm -rf "$DEST"
mkdir -p "$DEST/firmware"
cp -r "$SRC"/. "$DEST/"
# Без admin_mode.txt и без прошивок — чистая пользовательская версия

ICONS_DIR="$HOME/.local/share/icons/hicolor/256x256/apps"
mkdir -p "$ICONS_DIR" "$HOME/.local/share/applications"
ICON_SRC=""
[ -f "$DEST/_internal/assets/icon.png" ] && ICON_SRC="$DEST/_internal/assets/icon.png"
[ -z "$ICON_SRC" ] && [ -f "$DEST/assets/icon.png" ] && ICON_SRC="$DEST/assets/icon.png"
[ -n "$ICON_SRC" ] && cp "$ICON_SRC" "$ICONS_DIR/wynonaha-flasher-user.png"

cat > "$HOME/.local/share/applications/wynonaha-flasher-user.desktop" <<EOF2
[Desktop Entry]
Type=Application
Name=Wynonaha Flasher (User)
Comment=Прошивка ESP32
Exec=$DEST/wynonaha-flasher
Icon=wynonaha-flasher-user
Terminal=false
Categories=Development;Utility;
StartupWMClass=WynonahaFlasherUser
EOF2

update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
echo "Пользовательская версия установлена в $DEST"
