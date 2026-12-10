#!/bin/bash
rm -f "$HOME/.local/share/applications/wynonaha-flasher.desktop" "$HOME/Desktop/wynonaha-flasher.desktop"
rm -rf venv
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
echo "Удалено (код остался в папке проекта)."
