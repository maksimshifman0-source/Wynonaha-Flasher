#!/bin/bash
set -e
cd "$(dirname "$0")"
echo "=== Wynonaha Flasher: полная настройка проекта ==="
if [ ! -d .venv ]; then
    echo "[1/4] Создаю виртуальное окружение..."
    python3 -m venv .venv
else
    echo "[1/4] Виртуальное окружение уже есть"
fi
echo "[2/4] Устанавливаю библиотеки..."
.venv/bin/pip install --upgrade pip -q
.venv/bin/pip install -r requirements.txt -q
echo "[3/4] Собираю приложение..."
./build_linux.sh
echo "[4/4] Устанавливаю в систему..."
./install.sh
echo ""
echo "=== Готово! Wynonaha Flasher в меню приложений ==="
