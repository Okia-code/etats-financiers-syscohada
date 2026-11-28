@echo off
REM Construit l'executable Windows (dossier dist\EtatsFinanciersSYSCOHADA)
REM Prerequis : Python 3.10+ installe (https://www.python.org), coche "Add to PATH"
cd /d "%~dp0"
python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --windowed --name EtatsFinanciersSYSCOHADA --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets --exclude-module PySide6.QtPdf main.py
echo.
echo Executable : dist\EtatsFinanciersSYSCOHADA\EtatsFinanciersSYSCOHADA.exe
pause
