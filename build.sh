#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
python3 -m pip install -r requirements.txt
python3 -m PyInstaller --noconfirm --clean --windowed --name MiniFarmManager --icon icons/app.ico --add-data "icons:icons" main.py
echo "Compilation terminée : dist/MiniFarmManager/"
