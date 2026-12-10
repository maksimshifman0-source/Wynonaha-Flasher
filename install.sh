#!/bin/bash
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

echo "=== Wynonaha Flasher — установка ==="

# 1. Python
if ! command -v python3 >/dev/null; then
    echo "Ошибка: не найден python3. Установи Python 3.10+ и запусти снова."
    exit 1
fi

# 2. Виртуальное окружение + зависимости
if [ ! -f venv/bin/python ]; then
    echo "Создаю окружение..."
    python3 -m venv venv
fi
echo "Ставлю зависимости..."
./venv/bin/pip install --quiet --upgrade pip
./venv/bin/pip install --quiet -r requirements.txt

# 3. Иконка
ICON=""
for cand in "$DIR/assets/icon.png" "$DIR/emotions_grid.png"; do
    [ -f "$cand" ] && ICON="$cand" && break
done

# 4. Ярлыки: меню + рабочий стол
APPS_DIR="$HOME/.local/share/applications"
DESKTOP="$HOME/Desktop"
mkdir -p "$APPS_DIR" "$DESKTOP"

cat > "$APPS_DIR/wynonaha-flasher.desktop" << EOF2
[Desktop Entry]
Type=Application
Name=Wynonaha Flasher
Comment=Прошивка ESP32
Exec=$DIR/venv/bin/python $DIR/run.py
Path=$DIR
Icon=${ICON:+$ICON}
Terminal=false
Categories=Development;Utility;
StartupWMClass=WynonahaFlasher
EOF2

cp "$APPS_DIR/wynonaha-flasher.desktop" "$DESKTOP/"
chmod +x "$DESKTOP/wynonaha-flasher.desktop"
update-desktop-database "$APPS_DIR" 2>/dev/null || true

echo ""
echo "=== Готово! ==="
echo "Ярлыки: меню приложений и рабочий стол ($DESKTOP)"
echo "Удалить всё: ./uninstall.sh"
