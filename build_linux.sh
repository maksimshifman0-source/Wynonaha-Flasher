#!/bin/bash
set -e
cd "$(dirname "$0")"
.venv/bin/pyinstaller --additional-hooks-dir hooks --noconfirm --windowed --name wynonaha-flasher \
  --add-data "firmware:firmware" --add-data "assets:assets" run.py
echo "Сборка готова: dist/wynonaha-flasher/"
