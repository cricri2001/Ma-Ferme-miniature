@echo off
cd /d "%~dp0"
py -m pip install -r requirements.txt
if errorlevel 1 pause & exit /b 1
py -m PyInstaller --noconfirm --clean --windowed --name MiniFarmManager --icon icons/app.ico --add-data "icons:icons" main.py
if errorlevel 1 pause & exit /b 1
echo Compilation terminee : dist\MiniFarmManager\
pause
