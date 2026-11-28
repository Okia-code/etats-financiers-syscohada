#!/usr/bin/env bash
# Construit l'exécutable macOS / Linux (dossier dist/EtatsFinanciersSYSCOHADA)
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --windowed --name EtatsFinanciersSYSCOHADA --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets --exclude-module PySide6.QtPdf main.py
echo "Exécutable : dist/EtatsFinanciersSYSCOHADA/"
