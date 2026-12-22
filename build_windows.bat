@echo off
setlocal
py -m pip install --upgrade pip pyinstaller
py -m PyInstaller --noconfirm --clean --onefile --windowed --name "BRQ-Lag-Switch" app.py
if errorlevel 1 exit /b 1
echo Built: dist\BRQ-Lag-Switch.exe
